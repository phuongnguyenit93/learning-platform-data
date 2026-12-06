# `$ref`, `components`, and Organizing Reusable Documentation

## 1. Why Do OpenAPI Contracts Need Reuse?

An order-management REST API has dozens of endpoints sharing `Order`, `Problem`, `orderId`, authentication headers, and pagination. If every schema is copy-pasted, changing `amountMinor` in one place can easily leave others out of sync; SDKs generated from OpenAPI start drifting from actual responses.

In the **OpenAPI Contracts** chapter of **INTEGRATION_API_REST**, the goal is to define **semantically identical components once**, then reference them via `$ref`. This lesson connects directly to resources/URIs, HTTP methods/statuses, caching, idempotency, OpenAPI, authentication/authorization, errors, and Java/Spring testing.

After this lesson, you will:
1. Use `components` to share schemas, parameters, responses, request bodies, and security schemes.
2. Explain **JSON Pointer, external refs, Reference Object, and Schema Object** in OpenAPI 3.1.
3. Organize multi-file specifications, manage compatibility and security, lint/bundle, and verify against runtime.

**Core idea:** `$ref` is **not copy-paste or arbitrary inheritance with overrides**. Only share when **semantics match**; create separate contracts when requests/responses or business rules differ.

## 2. `components`: Named Definitions Do Not Auto-Generate Endpoints

~~~yaml
openapi: 3.1.0
info: {title: Orders API, version: 1.0.0}
paths:
  /api/orders/{orderId}:
    get:
      responses:
        '200':
          description: Order
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
components:
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id: {type: string, format: uuid}
        status: {type: string}
~~~

`paths` describes HTTP operations; `components` is a **named library**. A schema in `components` **does not automatically generate routes/controllers, validation, or authorization**.

| Component | Reusable Content |
|---|---|
| `schemas` | Resources/DTOs, Problem Details, pagination |
| `parameters` | Path/query/header/cookie parameters |
| `requestBodies` | Request body/media types |
| `responses` | Response descriptions, headers, content |
| `headers`, `examples` | Header Objects, Example Objects |
| `securitySchemes` | Bearer/OAuth2/API key |
| `links`, `callbacks` | Link/Callback Objects |
| `pathItems` (OAS 3.1) | Path Item Objects |

If a request body is used by only one operation and has no shared semantics, keeping it inline can improve readability. **Fewer YAML lines is never more important than correctness.**

## 3. `$ref`: JSON Pointer, Escaping, and External Files

`$ref` holds a **URI reference**; a fragment starting with `#/` is typically a JSON Pointer to an object in the document:

~~~yaml
schema:
  $ref: '#/components/schemas/Order'
~~~

Read from the document root: `components` → `schemas` → `Order`. Names are **case-sensitive**, and the target must be the **matching object kind**. For keys with special characters, JSON Pointer escapes **`~` as `~0`** and **`/` as `~1`**:

~~~yaml
components:
  schemas:
    'money/amount': {type: integer, minimum: 0}
    'Text~Code': {type: string}
# Used in a schema context:
# $ref: '#/components/schemas/money~1amount'
# $ref: '#/components/schemas/Text~0Code'
~~~

Do not write `#/components/schemas/money/amount`: that points to two path segments, not a single key. URI fragments also require percent-encoding for characters that need URI-level escaping.

In multi-file specs, paths resolve **relative to the file containing `$ref`**:

~~~yaml
# Inside paths/order-by-id.yaml
schema:
  $ref: '../components/schemas/Order.yaml'
~~~

If `Order.yaml` is a **Schema Object**, reference it directly as above. If referencing inside a full OpenAPI document, include the fragment: `../openapi.yaml#/components/schemas/Order`. Do not assume `#/components/...` inside a path file automatically searches the root `openapi.yaml`.

Referenced files support **documentation tooling** and do not automatically become REST endpoint URLs. Before publishing, bundle or ensure docs/SDK tools can resolve all dependencies.

## 4. Reference Object vs. Schema Object `$ref` in OAS 3.1

In OAS 3.1 there are **two contexts** with different sibling rules:

**Reference Object** (e.g., parameter/response):

~~~yaml
parameters:
  - $ref: '#/components/parameters/PageSize'
    required: true  # Does NOT override PageSize's definition!
~~~

A Reference Object can include `summary` and `description` in OAS 3.1, yet putting `required` next to `$ref` **is not a valid way to alter a parameter**. To make a parameter required on another operation, define a separate component or declare it inline.

**Schema Object** uses **JSON Schema Draft 2020-12**; `$ref` is a schema keyword and **can appear alongside other keywords**:

~~~yaml
components:
  schemas:
    MoneyAmount:
      type: integer
      minimum: 0
    PositivePrice:
      $ref: '#/components/schemas/MoneyAmount'
      description: Positive price
      exclusiveMinimum: 0
~~~

Constraints from both `MoneyAmount` and `exclusiveMinimum` **apply together**; there is no "later keyword overrides earlier" rule. Do not mechanically apply OpenAPI 3.0 advice to 3.1.

**`allOf` is an intersection of schemas**, not class inheritance:

~~~yaml
OrderSummary:
  allOf:
    - $ref: '#/components/schemas/ResourceIdentity'
    - type: object
      required: [status]
      properties:
        status: {type: string}
~~~

Both identity and status must hold. Watch out for **`additionalProperties: false`** inside subschemas combined with `allOf`; in JSON Schema 2020-12, understand `unevaluatedProperties` if you want to restrict properties after composition. `oneOf` requires exactly one branch and `anyOf` requires at least one; `discriminator` does not replace a validator.

## 5. Contract Example: Sharing Schemas, Parameters, Responses, and Security

The OpenAPI 3.1 example below models **GET order** and **POST create order**. The API uses bearer authentication and enforces tenant permissions at runtime; POST requires `Idempotency-Key` to identify identical intent on retries.

~~~yaml
openapi: 3.1.0
info: {title: Orders API, version: 1.0.0}
security:
  - BearerAuth: []
paths:
  /api/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - $ref: '#/components/parameters/OrderId'
      responses:
        '200':
          description: Order visible to caller
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
  /api/orders:
    post:
      operationId: createOrder
      parameters:
        - $ref: '#/components/parameters/IdempotencyKey'
      requestBody:
        $ref: '#/components/requestBodies/CreateOrderBody'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: New resource URI
              schema: {type: string, format: uri-reference}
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
components:
  parameters:
    OrderId:
      name: orderId
      in: path
      required: true
      schema: {type: string, format: uuid}
    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      schema: {type: string, minLength: 1, maxLength: 200}
  requestBodies:
    CreateOrderBody:
      required: true
      content:
        application/json:
          schema:
            $ref: '#/components/schemas/CreateOrder'
  schemas:
    CreateOrder:
      type: object
      required: [cartId, shippingAddressId]
      properties:
        cartId: {type: string}
        shippingAddressId: {type: string}
      additionalProperties: false
    Order:
      type: object
      required: [id, status, amountMinor, currency]
      properties:
        id: {type: string, format: uuid}
        status:
          type: string
          enum: [PENDING_PAYMENT, PAID, CANCELLED]
        amountMinor: {type: integer, minimum: 0}
        currency: {type: string}
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
  responses:
    BadRequest:
      description: Invalid request
      content:
        application/problem+json:
          schema: {$ref: '#/components/schemas/Problem'}
    Unauthorized:
      description: Missing valid credentials
      headers:
        WWW-Authenticate:
          schema: {type: string}
          example: Bearer
      content:
        application/problem+json:
          schema: {$ref: '#/components/schemas/Problem'}
    Forbidden:
      description: Forbidden
      content:
        application/problem+json:
          schema: {$ref: '#/components/schemas/Problem'}
    NotFound:
      description: Absent or deliberately hidden
      content:
        application/problem+json:
          schema: {$ref: '#/components/schemas/Problem'}
    Conflict:
      description: Conflicting state or idempotency key
      content:
        application/problem+json:
          schema: {$ref: '#/components/schemas/Problem'}
  securitySchemes:
    BearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

**Observations on reuse:** `Order` describes **responses** only and `CreateOrder` describes **requests** only; `CreateOrderBody` adds body metadata. `OrderId` keeps `name` matching the URI variable and `required=true`. Each error response has its own **status/description** even though they all share `Problem` with media type `application/problem+json`.

**Contract boundaries:** This `Problem` schema requires `type/title/status` as an **API-specific rule**; RFC 9457 does not require all three to always be present. `BearerAuth` does not replace checking permissions on a specific order. POST retries can return **replayed 201 / current-state 200 / in-flight 202**, though the example only models the initial creation branch; add other responses to match the real implementation. The `Idempotency-Key` header does not enforce deduplication on its own.

## 6. Why Not Reuse One Schema for Every Context?

A common mistake is reusing `Order` for **POST requests**, **GET responses**, **PATCH requests**, **list items**, and **event payloads** just to avoid "duplicating code". This often lets clients send server-managed fields or imposes wrong validation constraints.

| Context | Schema to Consider | Why |
|---|---|---|
| POST create | `CreateOrder` | Prevents clients from setting `id`, `createdAt`, or total amount |
| GET detail | `Order` | Includes full details and server-generated fields |
| GET collection | `OrderSummary`, `OrderPage` | Abbreviated item, pagination metadata, and next link |
| PATCH update | `UpdateOrderAddress` | Only mutable fields and patch-specific semantics |
| Event to broker | `OrderChangedEvent` | Version/event ID, not necessarily an HTTP response |
| Validation error | `ValidationProblem` if distinct from generic errors | Includes field and rule extensions |

If two structures genuinely share `Money`, `Address`, or `PageInfo`, extract those **value objects** into reusable schemas. **Never force a single "God schema"** across every operation.

### `readOnly` and `writeOnly` Do Not Solve Everything

OpenAPI provides `readOnly`/`writeOnly` to mark a field's role across requests and responses. While useful, when business inputs differ significantly, separating `CreateOrder` from `Order` remains clearer and avoids overly loose interpretations by code generators and validators.

In OpenAPI 3.1, optional/nullable fields should follow JSON Schema, for example:

~~~yaml
nextCursor:
  type: [string, 'null']
~~~

Do not copy `nullable: true` from OAS 3.0 examples and expect equivalent JSON Schema validation in OAS 3.1.

## 7. Reusing Parameters, Headers, and Errors Without Breaking HTTP

A `Parameter Object` has a defined name, location, and schema; for **path parameters**, `required` must be `true`. For `limit`/`after` query parameters:

~~~yaml
components:
  parameters:
    PageSize:
      name: limit
      in: query
      schema: {type: integer, minimum: 1, maximum: 100, default: 20}
    Cursor:
      name: after
      in: query
      description: Opaque cursor
      schema: {type: string}
~~~

An operation references both with `$ref` entries in `parameters`. Avoid two parameters with the same **`(name, in)`** pair on the same operation. An operation-level parameter with the same `name/in` can override a path-level parameter per OAS, but `required` next to a **Reference Object** is not an override.

`components.headers` holds **response Header Objects**, not request parameters. Example:

~~~yaml
components:
  headers:
    RetryAfter:
      description: Seconds to wait before retrying
      schema: {type: integer, minimum: 0}
  responses:
    RateLimited:
      description: Rate limit exceeded
      headers:
        Retry-After:
          $ref: '#/components/headers/RetryAfter'
~~~

HTTP `Retry-After` can be **delay-seconds or an HTTP-date**; the integer schema above is only accurate if the API commits to emitting seconds. Never collapse everything into one `GenericError` across all statuses so clients cannot distinguish **401 (authentication challenge), 403 (authorization), 404 (not found), 409 (conflict), 429 (rate limit), and 503 (unavailable)**. You can share the `Problem` schema while keeping status, description, headers, and client handling distinct per error.

## 8. Splitting Large Documents into Multiple Files While Keeping References Clear

For an API with hundreds of operations, one giant `openapi.yaml` becomes hard to review. Organize by **resource/bounded context**:

~~~text
api-contract/
  openapi.yaml
  paths/
    orders.yaml
    order-by-id.yaml
  components/
    schemas/
      Order.yaml
      CreateOrder.yaml
      Problem.yaml
    parameters/
      OrderId.yaml
      IdempotencyKey.yaml
    responses/
      Unauthorized.yaml
      NotFound.yaml
~~~

A root file pointing to **Path Item Objects**:

~~~yaml
# openapi.yaml
openapi: 3.1.0
info: {title: Orders API, version: 1.0.0}
paths:
  /api/orders:
    $ref: './paths/orders.yaml'
  /api/orders/{orderId}:
    $ref: './paths/order-by-id.yaml'
~~~

A path file:

~~~yaml
# paths/order-by-id.yaml
get:
  operationId: getOrder
  parameters:
    - $ref: '../components/parameters/OrderId.yaml'
  responses:
    '200':
      description: Order
      content:
        application/json:
          schema:
            $ref: '../components/schemas/Order.yaml'
    '404':
      $ref: '../components/responses/NotFound.yaml'
~~~

**Crucial:** writing `#/components/schemas/Order` **inside `paths/order-by-id.yaml`** resolves `components` inside **that path file itself**, not back in `openapi.yaml`. Use **accurate relative file paths**, or a consistent URI/fragment scheme supported by your bundler.

### Bundling vs. Dereferencing

- **Bundle:** packages split documents into a single deliverable artifact for SDKs, docs portals, or gateways; typically preserves internal `$ref`s to avoid duplication.
- **Dereference:** replaces `$ref`s with the referenced content when supported by tools; can produce huge outputs or hit **circular references**.
- **Validate/lint:** checks OAS validity, unresolved refs, schema/security conventions, naming, and style.

A typical workflow is **multi-file source → validate/lint → bundle → publish verified artifact**. Some tools handle external references while others only accept single-file specs; test the **exact version of the tool** you use instead of assuming every importer handles `paths.$ref` identically.

### Document Ownership Boundaries

Assign owners per bounded context. Checkout can own `CreateOrder`, Catalog can own `Product`, while the API platform team manages `Problem`, authentication schemes, and pagination conventions. Changes to shared schemas should be reviewed by **all affected consumers**, because a small edit can ripple across dozens of endpoints.

## 9. Circular References and Shared Schema Changes

A schema can be recursive:

~~~yaml
components:
  schemas:
    CategoryNode:
      type: object
      required: [id]
      properties:
        id: {type: string}
        children:
          type: array
          items:
            $ref: '#/components/schemas/CategoryNode'
~~~

This is valid for trees, though **full dereferencing or code generators** may struggle with recursion; verify against your toolchain. Direct `A → B → A` cycles with no meaningful structure are usually design errors.

When a shared `Order` is used by 12 operations, one change affects all 12:

- Adding a **required field**, changing types, removing fields, or altering relation/status semantics is usually **breaking**.
- Adding an optional field is lower risk, though overly strict clients can still fail.
- Extending an enum requires checking how clients handle unknown values; altering security requirements or statuses is also a contract change.
- Renaming components or file paths can break toolchains even when REST runtime does not change.

Assign **owners and compatibility diffs** for shared components; test all operations that use them. `info.version` only labels the document and does not perform migrations.

## 10. Security: Share the Mechanism, Not Access Permissions

~~~yaml
components:
  securitySchemes:
    BearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
security:
  - BearerAuth: []
~~~

For HTTP bearer schemes, the `[]` array **does not mean roles**. The server must still enforce **BOLA/object-level authorization** by principal, tenant, and `orderId`; OAS does not replace runtime checks. Root `security` applies to operations by default, while **`security: []` on an operation marks the endpoint public in the documentation**; review carefully to prevent accidental exposure.

Separate entries in a `security` array express **OR**; multiple schemes inside the same Security Requirement Object express **AND**. Document only options the server actually supports—do not add an API key option just to look "complete".

**Remote `$ref`s are trusted dependencies.** Pin versions, allowlist trusted origins/repositories, restrict resolver filesystem/network permissions, and avoid leaking secrets or internal paths in public artifacts. For responses, never place sensitive internal fields into a shared schema that is accidentally exposed on a public endpoint. Test **401, 403, cross-tenant reads, and authenticated artifact downloads**.

## 11. Java/Spring: From Controller to `components.schemas`

Two strategies:

- **Design-first:** the OpenAPI contract is reviewed/linted first, interfaces/DTOs or tests are generated, and runtime is verified against it.
- **Code-first:** Spring controllers/DTOs are the source; an OpenAPI generator (such as `springdoc-openapi` matching the Spring Boot version) produces the spec, and the generated artifact is reviewed to catch drift.

**Spring Boot 3 + Swagger annotations** example:

~~~java
import java.net.URI;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;

record OrderResponse(
    UUID id, String status, long amountMinor, String currency) {}
record CreateOrderRequest(String cartId, String shippingAddressId) {}

interface OrderService {
    OrderResponse getVisible(Authentication principal, UUID id);
    OrderResponse create(
        Authentication principal, String key, CreateOrderRequest request);
}

@RestController
@RequestMapping("/api/orders")
@SecurityRequirement(name = "BearerAuth")
class OrdersController {
    private final OrderService service;
    OrdersController(OrderService service) { this.service = service; }

    @GetMapping("/{orderId}")
    @Operation(operationId = "getOrder", summary = "Get an order")
    @ApiResponse(responseCode = "200", description = "Order",
        content = @Content(
            schema = @Schema(implementation = OrderResponse.class)))
    ResponseEntity<OrderResponse> get(
        Authentication principal, @PathVariable UUID orderId) {
        return ResponseEntity.ok(
            service.getVisible(principal, orderId));
    }

    @PostMapping
    @Operation(operationId = "createOrder", summary = "Create an order")
    ResponseEntity<OrderResponse> create(
        Authentication principal,
        @RequestHeader("Idempotency-Key") String key,
        @RequestBody CreateOrderRequest request) {
        OrderResponse order = service.create(principal, key, request);
        return ResponseEntity.created(
            URI.create("/api/orders/" + order.id())).body(order);
    }
}
~~~

This is **illustrative code**, omitting security configuration, validation/exception handlers, databases, and idempotency storage; it is not claimed to have been executed. `OrderService` must check tenant/role permissions, manage transactions, and prevent duplicates. OpenAPI generated from annotations **can** produce named schemas in `components` and `$ref`s, yet component names, required/nullability, security, and Problem Details depend on the tool and version.

Verify runtime GET against the contract: **200**, `Content-Type: application/json`, and `id/status/amountMinor/currency` with matching types. If code renames `amountMinor` to `amount` while OpenAPI still lists `amountMinor`, that is **contract drift** even though every `$ref` resolves cleanly.

## 12. CI: Parse, Resolve, Bundle, Compatibility, and Runtime Tests

~~~mermaid
flowchart LR
    A["OpenAPI source"] --> B["Resolve $ref + lint"]
    B --> C["Bundle artifact"]
    C --> D["Compatibility diff"]
    D --> E["HTTP contract tests"]
    E --> F["Publish spec/SDK"]
~~~

| Check | Pass Criterion |
|---|---|
| **Resolve** | No missing files, case mismatches, broken fragments, or Response used as Schema |
| **OAS/schema** | Valid 3.1, valid JSON Schema, required/nullability/composition |
| **HTTP** | Methods/statuses/media types/headers such as `Location` and `WWW-Authenticate` accurate |
| **Security** | No accidental `security: []`; per-tenant permissions tested |
| **Change impact** | Shared schema changes checked for consumer compatibility |
| **Publish** | Bundled artifact has no broken refs in docs portals or SDKs |

Tooling can `lint`, `bundle`, or dereference; **CLI syntax and external ref support depend on the tool/version**. Succeeding at `bundle` **does not prove the server returns the right responses**.

HTTP testing with **MockMvc**:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersContractTest {
    @Autowired MockMvc mvc;
    @Test
    void getOrderMatchesContract() throws Exception {
        String id = "5f2a8d0c-1b44-46bd-9f88-6697cf5e4424";
        // Seed fixture and mock principal permitted to view order.
        mvc.perform(get("/api/orders/{orderId}", id)
                    .accept("application/json"))
           .andExpect(status().isOk())
           .andExpect(content().contentTypeCompatibleWith(
               "application/json"))
           .andExpect(jsonPath("$.id").value(id))
           .andExpect(jsonPath("$.amountMinor").isNumber());
    }
}
~~~

**This test is an illustrative skeleton**, not an executed test; it needs fixtures, auth, and a controller. MockMvc tests a single route and **does not validate every `$ref`**; combine an OpenAPI schema validator with live response contract tests.

Deliberate failure tests: change pointer `Order` to `Orders` (resolve fails), return string instead of integer (schema fails), omit `WWW-Authenticate` on 401 (HTTP fails), use tenant B's token to read tenant A's order (BOLA fails), and add a new required field to shared `Order` (compatibility gate fails).

## 13. Exercise: Find and Fix Broken References

Given OpenAPI 3.1:

~~~yaml
openapi: 3.1.0
info: {title: Catalog API, version: 1.0.0}
paths:
  /api/products/{productId}:
    get:
      parameters:
        - $ref: '#/components/parameters/ItemId'
          required: false
      responses:
        '200':
          description: Product
          content:
            application/json:
              schema:
                $ref: '#/components/responses/Product'
        '401':
          $ref: '#/components/responses/Error'
components:
  parameters:
    ItemId:
      name: itemId
      in: path
      required: true
      schema: {type: string}
  schemas:
    Product:
      type: object
      required: [id, name]
      properties:
        id: {type: string}
        name: {type: string}
  responses:
    Error:
      description: Error
      content:
        application/problem+json:
          schema: {type: object}
~~~

**Tasks:** (1) Identify four bugs/omissions regarding `$ref`, parameters, and HTTP; (2) fix `parameters` and the 200 response schema; (3) write the relative ref from `paths/product-by-id.yaml` to `components/schemas/Product.yaml`; (4) propose tests/CI; (5) explain when `NotFound` should be shared vs. specialized.

### Suggested Answers

1. **Path mismatch:** `{productId}` is in the URI while `ItemId.name=itemId`; **reference sibling:** `required: false` does not override `Parameter Object`, and path parameters must be required; **wrong target type:** `200.schema` points to `responses/Product` instead of `schemas/Product`; **401:** missing `WWW-Authenticate` challenge for HTTP authentication; no security scheme is declared.
2. Define `components.parameters.ProductId` with `name: productId, in: path, required: true`; fix the operation:

   ~~~yaml
   parameters:
     - $ref: '#/components/parameters/ProductId'
   responses:
     '200':
       description: Product
       content:
         application/json:
           schema: {$ref: '#/components/schemas/Product'}
   ~~~

   Add an `Unauthorized` response with `WWW-Authenticate`, an error body, and an appropriate security scheme.
3. Inside the path file, use `$ref: '../components/schemas/Product.yaml'`; do not use a root fragment out of context.
4. Parse + resolve + bundle; contract test 200/schema, 401/challenge, 403/BOLA, and run compatibility diffs when `Product` changes.
5. Share `NotFound` if HTTP status, description, Problem `type`, and privacy policy are identical. Split responses when error codes or disclosure rules differ; you can still share the `Problem` schema.

## 14. Contract Publishing Checklist

- [ ] Every `$ref` resolves and matches the **right object type** where used; JSON Pointer `~0`/`~1` and file paths are verified.
- [ ] Distinguished Reference Objects from Schema Objects in OAS 3.1; not treating siblings as arbitrary overrides.
- [ ] `allOf/oneOf/anyOf` follow validation semantics, not merely codegen convenience.
- [ ] Request and response schemas are separated when needed; only semantically identical value objects are shared.
- [ ] Path parameters have `required=true` and match URI template names; no duplicate `(name, in)`.
- [ ] Response reuse does not erase differences in **status/Content-Type/Location/WWW-Authenticate/Retry-After**.
- [ ] `securitySchemes` match runtime; `security: []`, 401/403, BOLA, and per-resource permissions are tested.
- [ ] Shared components have owners, versions, and compatibility checks.
- [ ] Multi-file sources follow **lint → resolve → bundle → publish**; remote refs are pinned and trusted.
- [ ] Spring runtime, HTTP contract tests, JSON Schema, and SDKs/docs all reflect one consistent contract.

**Conclusion:** `components` is a reuse library and `$ref` connects document pieces; real value comes from **semantic consistency**, clean reference resolution, compatibility checking, and runtime verification. Never trade HTTP accuracy or security for shorter YAML.

### Reference Foundations

- **OpenAPI Specification 3.1:** Components, Reference Object, Path Item, Security, and Schema Object.
- **JSON Schema 2020-12:** `$ref`, composition, validation, nullability.
- **RFC 6901:** JSON Pointer and escaping.
- **RFC 9110, RFC 9457:** HTTP statuses/headers and Problem Details.
- **Spring Framework / springdoc-openapi:** annotations, generated OpenAPI, and contract tests.
