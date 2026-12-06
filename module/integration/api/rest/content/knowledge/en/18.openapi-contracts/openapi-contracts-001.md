# The Role of OpenAPI and How It Differs from the REST Style Itself

## 1. Two Different Questions: How Does an API Work by Principle, and How Is It Described?

When building a REST API with Java/Spring, we often need a document so frontend, mobile, partner, and QA teams know which endpoints exist, what data to send, how to authenticate, and which HTTP status codes to expect. The **OpenAPI Specification (OAS)** addresses this need by describing HTTP API contracts in a machine-readable format, commonly YAML or JSON.

However, **OpenAPI is not REST itself**:

- **REST (Representational State Transfer)** is an *architectural style* with constraints on how components interact and represent resources.
- **OpenAPI** is an *interface description specification for HTTP APIs*: paths, methods, parameters, request bodies, responses, schemas, security schemes, examples, and metadata.
- **Implementation/runtime** is the actual behavior of the server, gateway, database, cache, and client; it may conform to or diverge from both the REST design and the OpenAPI document.

These three layers complement one another rather than replacing one another. **An API with a complete OpenAPI document can still violate HTTP semantics and REST constraints. A REST API can exist without publishing an OpenAPI document.**

> **Lesson objective:** clearly distinguish REST from OpenAPI, read/write an OpenAPI contract for a resource, connect the specification to HTTP and Java/Spring, recognize what OAS does not guarantee, and organize contract testing and safe contract evolution.

## 2. REST Is an Architectural Style, Not the Name of a Document Format

REST is described through architectural constraints. For HTTP APIs, the constraints to understand are:

| REST Constraint | Description | What to Verify in a Real System |
|---|---|---|
| **Client–server** | Separate client UI/needs from server-side data management and business logic | Clients do not depend on internal DBs or entities |
| **Stateless** | Each request contains the context needed for the server to understand and process it; the server does not rely on per-session conversation state stored on one node | Retries/node failovers do not rely on local process sessions |
| **Cacheable** | Responses explicitly express cacheability or non-cacheability | Cache-Control, validators, and invalidation match the data type |
| **Uniform interface** | A unified interface based on resources, representations, self-descriptive messages, and hypermedia | URIs, methods/statuses, media types, and links/actions are used properly |
| **Layered system** | Clients can traverse gateways, proxies, and CDNs without knowing all underlying layers | Authentication/caching/routing preserve semantics |
| **Code-on-demand (optional)** | Servers may send executable code to extend client behavior in some systems | Not a mandatory requirement of a REST API |

Uniform interface consists of these key aspects:

1. **Identification of resources:** URIs identify resources, for example `/api/orders/ord-42`.
2. **Manipulation through representations:** clients exchange representations (JSON, XML, bytes...) instead of directly accessing storage structures.
3. **Self-descriptive messages:** HTTP methods, statuses, headers, media types, and representations enable message interpretation.
4. **Hypermedia as the engine of application state (HATEOAS):** responses can provide links/actions so clients discover next steps based on the current state.

In practice, many APIs are called "REST APIs" even though they are primarily *resource-oriented HTTP+JSON* and do not fully implement hypermedia. You should describe the level of conformance accurately rather than assuming that simply having GET/POST and clean URLs automatically satisfies the entire REST style.

### 2.1. A Resource Is Not Synonymous with a Database Row

An order can be the resource `/api/orders/ord-42`. Its representation may aggregate multiple tables, permissions, snapshot data, and business state:

~~~json
{"id":"ord-42","status":"CONFIRMED",
 "links":{"self":"/api/orders/ord-42",
          "items":"/api/orders/ord-42/items"}}
~~~

The links in the example aid navigation; they **do not automatically grant permission** to access `/items`. An API that merely includes custom-designed links does not automatically satisfy full HATEOAS if clients must still hard-code every workflow. Hypermedia capability depends on media types and link/action semantics that clients can understand.

### 2.2. REST Does Not Require JSON or OpenAPI

A representation can be JSON, an image, a PDF, or another media type. HTTP already defines method/status semantics; REST does not require an OpenAPI file. OAS helps describe and test the contract.

## 3. What Can OpenAPI Describe?

OpenAPI is a structured specification for HTTP APIs. An OpenAPI document typically includes:

| Component | Answers the Question | Example |
|---|---|---|
| **openapi, info** | Which OAS version is used and what API is described? | openapi: 3.1.0; title; version |
| **servers** | What is the default server URL? | https://api.example.test |
| **paths + operations** | Which URI templates and methods are supported? | GET /orders/{orderId}, POST /orders |
| **parameters** | What path/query/header/cookie inputs are needed? | orderId, cursor, If-None-Match |
| **requestBody/content** | Which media type and schema does the input body use? | application/json + CreateOrderRequest |
| **responses/content/headers** | Which statuses, body shapes, and headers are returned? | 201 + Location, 400 Problem Details |
| **components/schemas** | Reusable data types and constraints? | Order, OrderItem, ApiProblem |
| **securitySchemes + security** | Which authentication mechanisms does the API declare? | HTTP bearer, OAuth2 scopes |
| **tags, description, examples** | Usage explanations for humans/SDKs? | tags: Orders, sample requests |
| **links/callbacks/webhooks** | Additional operation relationships or interactions? | Linking a response to another operation |

This specification supports **interactive documentation generation, code/SDK generation, schema validation, mock servers, contract testing, and API change reviews**. However, OAS does not execute endpoints, enforce tenant authorization, guarantee transactions, produce correct pagination, or prevent N+1 queries.

### 3.1. Scope of a Schema

A schema can specify:

~~~yaml
type: object
required: [sku, quantity]
properties:
  sku:
    type: string
    minLength: 1
  quantity:
    type: integer
    minimum: 1
additionalProperties: false
~~~

It describes the data structure and certain local constraints. It **cannot by itself prove** that the SKU belongs to the right tenant, the item is in stock, the caller has permission to place an order, or the request has been processed idempotently. Those invariants require business logic and runtime testing.

For OAS 3.1, the Schema Object is based on JSON Schema with higher compatibility than OAS 3.0; certain syntax differs by version (for example, representing null). When choosing 3.0 or 3.1, evaluate what your **tooling ecosystem** actually supports and use one version consistently across the project.

## 4. An API with Good OpenAPI Can Still Violate REST

Suppose an OpenAPI file describes the endpoint:

~~~http
GET /api/orders/ord-42/cancel HTTP/1.1
~~~

If this GET **cancels an order**, it violates the **safe** property of GET in HTTP semantics: crawlers, browsers, caches, or prefetch mechanisms could inadvertently trigger a write operation. Even a valid OpenAPI schema does not make that behavior right.

Another case:

~~~http
POST /api/orders/ord-42/action HTTP/1.1
Content-Type: application/json

{"action":"getOrder"}
~~~

You cannot conclude every action endpoint is "anti-REST" solely from the path name, but an interface that forces clients to send CRUD function names in the body, uses POST for everything, and returns 200 even for errors easily loses HTTP semantics and uniform interface properties. A contract can accurately record what is happening, yet **accurate description does not equate to appropriate architectural design**.

Similar issues include **stateful sessions** pinned to a single node's RAM, **public caching** for private data, missing hypermedia links, and broken tenant authorization checks. OpenAPI can document the interface or some related headers/statuses, but it cannot prove that REST constraints and data policies are upheld at runtime.

Conversely, a server can operate according to REST constraints without having published an OpenAPI document. In that case, the main gap is **a contract for humans and tooling**, not inherently a lack of REST.

## 5. From REST Resources to Concrete HTTP Contracts

To write a useful OpenAPI spec, design the HTTP semantics first. For example, with an order resource:

| Purpose | Request | Expected Result |
|---|---|---|
| Create an order | POST /api/orders | 201 Created, Location, Order body |
| View an order | GET /api/orders/{orderId} | 200 JSON; 404 if absent/hidden by policy |
| View a collection | GET /api/orders?limit=20&cursor=... | 200, clear pagination and filters |
| Replace entire representation if supported | PUT /api/orders/{orderId} | 200/204; do not skip update conditions |
| Partial update if supported | PATCH /api/orders/{orderId} | 200/204; semantics depend on patch media type |
| Cancel an order per business rules | Explicitly modeled business operation | Use POST to a transition/operation resource when appropriate; do not use GET to trigger cancellation |

Statuses such as **409 Conflict**, **412 Precondition Failed**, and **422 Unprocessable Content** must be used with agreed-upon semantics. Not every API needs all of PUT/PATCH/DELETE: only publish operations that are genuinely supported and have clear business semantics.

### 5.1. Resource Creation Response Example

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <test-token>
Idempotency-Key: order-intent-a72

{"customerId":"cus-17","items":[{"sku":"BOOK-01","quantity":2}]}

HTTP/1.1 201 Created
Location: /api/orders/ord-42
Content-Type: application/json
Cache-Control: no-store

{"id":"ord-42","status":"PENDING_PAYMENT","totalAmount":350000}
~~~

This is **an illustrative contract**: `Idempotency-Key` must be enforced by the application through durable deduplication and a clear key scope. Merely declaring the header in OpenAPI **does not prevent** two orders from being created when a client retries after a timeout.

### 5.2. Conditional Read Example

When `GET /api/orders/ord-42` sends **If-None-Match: "ord-42-view-v3"** and the current representation has a matching validator, the server can return **304 Not Modified** with no response body. This is only valid when the caller still has read permission; OAS does not enforce that check itself. For sensitive data, a `no-store` policy may be more appropriate than storing for revalidation.

## 6. Self-Contained OpenAPI 3.1 Example

Below is an illustrative OAS document for **two operations**: creating an order and reading an order. It is not an entire system, but it shows the essential parts of an HTTP contract:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
  description: Contract for creating and reading an order
servers:
  - url: https://api.example.test
security:
  - bearerAuth: []
paths:
  /api/orders:
    post:
      operationId: createOrder
      summary: Create one order
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: Stable per logical creation intent
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Created or saved result of the same intent
          headers:
            Location:
              required: true
              schema:
                type: string
                format: uri-reference
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          description: Missing or invalid authentication
        '403':
          description: Not permitted to create an order
        '409':
          description: Conflicting resource state or key/payload reuse
  /api/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Read an order visible to the caller
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
        - in: header
          name: If-None-Match
          required: false
          schema:
            type: string
      responses:
        '200':
          description: Current representation of the order
          headers:
            ETag:
              schema:
                type: string
            Cache-Control:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '304':
          description: Matching validator, no response body
          headers:
            ETag:
              schema:
                type: string
        '401':
          description: Missing or invalid authentication
        '403':
          description: Insufficient permission
        '404':
          description: Order absent or deliberately hidden
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  responses:
    BadRequest:
      description: Malformed or invalid request
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/ApiProblem'
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
        items:
          type: array
          minItems: 1
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku:
                type: string
                minLength: 1
              quantity:
                type: integer
                minimum: 1
    Order:
      type: object
      required: [id, status, totalAmount]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [PENDING_PAYMENT, CONFIRMED, CANCELLED]
        totalAmount:
          type: integer
          minimum: 0
    ApiProblem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
~~~

**Intentional limitations:** this example does not fully describe pagination, all error codes, rate limits, business complexity, or `Idempotency-Key` retention policies. With OpenAPI 3.1, some JSON Schema rules differ from 3.0; avoid copying schemas between the two versions and treating them as completely equivalent.

### 6.1. Reading the Declarations Correctly

- **openapi: 3.1.0** is the version of the *document format*, whereas `info.version: 1.0.0` is the version published by the API; the two values do not mean the same thing.
- **paths** contains URI *templates*; `orderId` is declared with `in: path` and `required: true`.
- **requestBody** describes the JSON and schema being sent; **responses** describes the statuses, media types, and headers the server promises to support.
- **$ref** enables component reuse, not a network call or automatic resource lookup.
- **securitySchemes** describes bearer tokens; **bearerFormat: JWT** is a format hint, not verification of signature, issuer, audience, or scopes.
- **304** intentionally has no `content`/body. Adding `application/json` to 304 just to generate an SDK creates a wrong contract.

**Note:** RFC 9457 defines Problem Details with media type `application/problem+json`. The `type/title/status/detail/instance` fields have standard meanings; extensions such as `code` or `invalid-params` must have their **schemas defined by the API itself**, rather than assuming they are built-in standard fields.

## 7. Design-First and Code-First: Two Ways to Maintain a Contract

### 7.1. Design-First (Contract-First)

The team agrees on OpenAPI before implementation:

~~~text
Business requirements
     -> Resource/URI/HTTP semantics
     -> OpenAPI review with consumers
     -> Mock / SDK / test cases
     -> Java/Spring implementation
     -> Contract test / deployment
~~~

**Benefits:** frontend and backend can work in parallel, and error statuses, pagination parameters, authorization, and client-breaking changes are discussed early. **Risks:** the spec can become an idealized document that runtime does not satisfy if testing and maintenance ownership are lacking.

### 7.2. Code-First

The team writes controllers/DTOs/annotations first, then generates the OpenAPI description using a tool compatible with Spring:

~~~text
Resource design -> Spring controller/DTO
               -> OpenAPI generation
               -> Review generated contract
               -> Tests + publish
~~~

**Benefits:** reduces repetitive work on simple endpoints, and documentation stays close to types/annotations. **Risks:** auto-generated specs may omit 401/403, ETag conditions, idempotency rules, 304/202 responses, tenant permissions, or semantics that cannot be expressed via DTOs.

In both models, **OpenAPI must have an owner, a review process, CI checks, and versioning**. Do not treat "Swagger is generated" as having finished REST design.

### 7.3. How Far Do Generators Go?

Generators can produce paths, DTOs, SDKs, documentation, mocks, or schema validators when configured. They **do not determine the right resources, check permissions, guarantee retry/idempotency, handle 304, or enforce business invariants**. Those responsibilities belong to design, the server, and testing.

## 8. Java/Spring: Mapping Endpoints to Contracts and Preserving Semantics

An illustrative controller:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import java.net.URI;
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record ItemInput(@NotBlank String sku, @Min(1) int quantity) {}
record CreateOrderInput(
        @NotBlank String customerId,
        @NotEmpty List<@Valid ItemInput> items) {}
record OrderView(String id, String status, long totalAmount) {}

interface OrdersUseCase {
    // Check scopes, owner/tenant, invariants, and idempotency.
    OrderView create(
            Authentication caller, String key, CreateOrderInput input);
    OrderView readVisible(Authentication caller, String id);
}

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final OrdersUseCase orders;

    OrdersController(OrdersUseCase orders) {
        this.orders = orders;
    }

    @PostMapping(consumes = "application/json",
                 produces = "application/json")
    ResponseEntity<OrderView> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderInput input,
            Authentication caller) {

        OrderView result = orders.create(caller, key, input);
        return ResponseEntity
                .created(URI.create("/api/orders/" + result.id()))
                .cacheControl(CacheControl.noStore())
                .body(result);
    }

    @GetMapping(path = "/{orderId}", produces = "application/json")
    ResponseEntity<OrderView> get(
            @PathVariable String orderId, Authentication caller) {

        OrderView view = orders.readVisible(caller, orderId);
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(view);
    }
}
~~~

**This is a minimal example**, without an `OrdersUseCase` implementation, security configuration, exception handler, idempotency result storage, or ETag. The controller above **does not implement 304**, so if used as-is, the OpenAPI spec in section 6 would **diverge from runtime** on the 304 response. You must either implement conditional GET properly or remove 304 from the published contract. This is the core lesson on the difference between **spec** and **actual behavior**.

Details to verify during implementation:

- **POST returns 201 + Location** after successful order creation; duplicate create commands need a durable record when clients retry with the same `Idempotency-Key`.
- **@Valid** handles part of DTO constraints, not tenant checks, inventory, order state, or uniqueness.
- **GET must be safe**, never mutating order state just because a client reads or a crawler accesses it.
- **404 and 403** must follow the hiding/authorization policy; do not leak other tenants' data via ID lookup.
- **Cache-Control** for sensitive orders needs an explicit policy. For instance, choosing `no-store`; if you want 304 to be useful for a private cache, you must carefully evaluate an allowed caching/revalidation policy.
- **ResponseEntity** only helps produce the right status/headers/body if business code returns the right result; it does not prove REST constraints on its own.

### 8.1. Does Adding More Annotations Make an API More Correct?

Descriptive annotations like `Operation`, `ApiResponse`, `Parameter`, or `Schema` **only assist documentation generation**; they do not enforce business rules or security. If the documentation promises 409 but runtime returns 500, the API still violates the contract.

Similarly, an exception handler using `ProblemDetail` can standardize errors:

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrderErrorAdvice {
    @ExceptionHandler(OrderNotFoundException.class)
    ProblemDetail notFound() {
        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setType(URI.create(
                "https://api.example.test/problems/order-not-found"));
        problem.setTitle("Order not found");
        return problem;
    }
}
~~~

`OrderNotFoundException` is an application exception you need to define; Spring can serialize `ProblemDetail` to `application/problem+json` with appropriate configuration. **Never copy stack traces or sensitive `rejectedValue` data** into `detail`. If you need to distinguish 400/409/422, define and test each case rather than catching every exception into a single generic error.

## 9. Security Lives in Runtime, Not "Inside the YAML File"

In section 6 we have:

~~~yaml
security:
  - bearerAuth: []
~~~

This declaration states that operations use the `bearerAuth` scheme as described; it **does not create a Spring Security filter**, verify JWT signatures, check issuer/audience, validate token expiry, or enforce scopes or order ownership. Achieving security requires independent implementation and testing:

1. **Authentication:** validate tokens/credentials and reject invalid requests (typically 401, with an appropriate challenge).
2. **Authorization:** verify roles/scopes and **per-resource ownership/tenant**; insufficient permission may yield 403 or a policy-driven masking 404.
3. **Validation:** reject wrong-typed payloads, negative quantities, oversized bodies, and malformed headers; do not assume the OpenAPI schema runs automatically on every request.
4. **Data minimization:** only serialize fields the caller is permitted to view; do not return internal or personal data just because a DTO has those properties.
5. **Operational protection:** rate limits/quotas, masked logging, cache policies, timeouts, and dependency checks.

Especially in multi-tenant APIs, do not simply read `tenantId` from a query string or body and treat it as truth. Derive tenant context from the verified identity and enforce scoping in queries or the domain layer. **Hard-to-guess IDs are no substitute for authorization.**

An OpenAPI file can describe 401/403 and OAuth2 scopes, but it still does not guarantee that **every runtime code branch** enforces the policy. You must test unauthorized access across GET, POST, error responses, download links, and ID-based operations.

## 10. Contract Testing: From YAML to Actual Behavior

An **OpenAPI linter/validator** only tells you whether the document is structurally valid, `$ref` targets exist, and path parameters are declared properly. It does not prove that the real server returns 201 with the right `Location`, keeps GET safe, or blocks cross-tenant reads.

Matrix to verify:

| Test | Condition | Expectation |
|---|---|---|
| Create | Valid POST JSON, proper permissions | 201, Location, body matches schema |
| Validation | `quantity = 0` or missing `items` | 400/422 **matching the chosen contract**, order not persisted |
| Missing token | Protected GET/POST | 401; no sensitive body leaked |
| Insufficient permission | GET another tenant's order | 403/404 per policy, no data leaked |
| Not found | GET nonexistent ID | 404, error response matches contract |
| Idempotency | Resend POST with same key/payload after lost response | No second order created |
| Conditional GET if published | Matching `If-None-Match` | 304, no body, permissions still checked |
| Malformed JSON | Syntactically invalid body | 400, no stack trace exposed |
| Unsupported media type | Wrong `Content-Type` | 415 if specified by the API |
| Body too large | Exceeds size limit | 413, no memory exhaustion |

Controller test example with MockMvc (fragment requires a service test fixture and a Spring Security test principal):

~~~java
mockMvc.perform(post("/api/orders")
        .with(jwt())
        .header("Idempotency-Key", "intent-test-1")
        .contentType("application/json")
        .content("""
            {"customerId":"cus-17",
             "items":[{"sku":"BOOK-01","quantity":2}]}
            """))
    .andExpect(status().isCreated())
    .andExpect(header().string(
            "Location", startsWith("/api/orders/")))
    .andExpect(jsonPath("$.id").exists());
~~~

`post`, `jwt`, `status`, `header`, `jsonPath`, and `startsWith` are static imports from MockMvc/Spring Security Test/Hamcrest; `MockMvc` and a mocked use case must be configured. Testing a 201 response above is **not enough** to prove correct order persistence: integration tests must verify the database, idempotency keys, tenant isolation, side effects, and error paths.

### 10.1. Minimal CI Workflow

1. **Validate/lint OAS:** YAML/JSON syntax, schemas, `operationId`, required parameters, `$ref`, naming conventions.
2. **Review contract changes:** compare new and old versions, identify breaking changes for consumers.
3. **Contract tests:** call the server or test environment, verify status, headers, media types, and JSON bodies.
4. **Security & negative tests:** missing/expired tokens, tenant permissions, invalid payloads, rate/size limits.
5. **Versioned publishing:** release the specification tied to a traceable API version and build.

If using code-first, CI should also compare the **build-generated OpenAPI** against the approved contract to detect drift. If using design-first, tests must prove the implementation matches the agreed spec. **A mock server matching YAML does not mean the production server matches YAML.**

## 11. OpenAPI Evolution and Client Compatibility

| Change | Risk to Old Clients |
|---|---|
| Removing/renaming a path or method | Clients calling the old endpoint fail |
| Adding a required request field | Old requests are no longer valid |
| Changing a response field from string to integer | Deserialization or business logic failure |
| Changing status 201 to 200 without notice | Clients relying on status/Location are impacted |
| Removing a published enum value | Old clients do not understand existing resources |
| Adding a response enum value | Can break clients using exhaustive switches |
| Adding an optional response field | Usually more compatible, though strict clients may still fail |
| Changing pagination, idempotency, or auth policy | Can break behavior even when schema is unchanged |

**No diff tool fully understands business compatibility.** For example, adding an optional field looks schema-safe but can bloat responses or expose sensitive data. Reviews must combine consumer contract tests, behavioral changes, parallel deployment, and migration notices.

OpenAPI has a **Link Object** connecting a response to another operation, but it does not automatically turn runtime responses into hypermedia. HATEOAS requires actual state-driven links/actions with semantics that clients understand how to use.

## 12. Practice Exercises with Answers

**Exercise 1 — Distinguishing REST and OAS.** A team has a valid OpenAPI file, yet `GET /orders/42/cancel` mutates order state. Can they claim REST compliance solely because of OAS? **Answer:** No; GET must be safe. State-changing operations must be designed with an appropriate method/resource and the spec updated accordingly.

**Exercise 2 — Finding the Missing Contract Details.** `POST /orders` creates an order and returns `Location`, but the OpenAPI file only declares a 200 JSON response. **Answer:** It must accurately document `201 Created`, the `Location` header, the body schema, and actual error responses, alongside runtime tests.

**Exercise 3 — Security.** OAS declares `security: bearerAuth`, yet `GET /orders/{id}` still returns tenant B's order when given a token belonging to tenant A. Where is the bug? **Answer:** Runtime authorization/resource ownership is missing or broken. YAML does not filter tenants automatically; fix the query/ACL and add negative tests.

**Exercise 4 — Contract Drift.** The spec documents 304 for `If-None-Match`; the controller only returns 200 JSON. What should be done? **Answer:** Implement conditional GET with proper validator/permission/cache policy and test 304 without a body, or remove the 304 promise from OAS until supported.

**Exercise 5 — Breaking Changes.** An API adds status `PAYMENT_REVIEW` to the `Order` response enum. Is this change guaranteed safe? **Answer:** No; clients using exhaustive switches may fail to handle the new value. Assess consumers and apply fallback/versioning per policy.

## 13. Checklist and Conclusion

- [ ] Clearly separated **REST architecture**, **OpenAPI contract**, and **runtime implementation**?
- [ ] Designed resources, URIs, methods, HTTP statuses, and media types before generating docs?
- [ ] OAS uses a consistent version, with `servers`/`paths`/`parameters`/`requestBody`/`responses`/`schema`?
- [ ] Every path parameter is defined; bodies, headers, and errors have accurate schemas/statuses?
- [ ] Security schemes in OAS are enforced by real authentication/authorization?
- [ ] Not relying on schemas to replace tenant checks, business invariants, or idempotency?
- [ ] Spec does not promise 304, 202, ETag, or responses that runtime does not yet support?
- [ ] Lint, API diff, contract tests, security tests, and versioned review/publish processes in place?
- [ ] Evaluated client-breaking changes and REST properties beyond what OAS can check?

**Conclusion:** REST guides **how resource interactions and protocol semantics are organized**; OpenAPI helps **express, share, power tooling for, and verify HTTP contracts**. Both are essential, and neither replaces the other. A reliable API requires sound resource/HTTP design, accurate OAS descriptions, safe Java/Spring implementation, and continuous testing so the contract never drifts from actual behavior.
