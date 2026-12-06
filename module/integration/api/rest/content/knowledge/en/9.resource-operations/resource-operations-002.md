# Creation Response Data and Resource URIs

## 1. Lesson objectives

In a REST API, a resource creation operation is not complete merely because the server persisted the data successfully. The client also needs to know **what was just created**, **what the resource's identifier is**, and **which URI can access the resource**. How status codes, headers, and bodies are returned determines the clarity of the API contract.

This lesson belongs to the **Resource Operations** chapter of the **INTEGRATION_API_REST** module. Learners combine resources, URIs, HTTP methods, status codes, data contracts, OpenAPI, and testing with Java/Spring or equivalent technologies. The focus is designing creation responses so clients can proceed safely without inferring database implementation details.

After this lesson, you will be able to:

1. Explain the meaning of **201 Created** and the **Location** header.
2. Design a response body that describes the new resource at the needed level of detail.
3. Distinguish collection URIs, resource URIs, asynchronous operation URIs, and URIs displayed in links.
4. Choose accurately among 201, 200, 202, 204, or error codes based on actual outcomes.
5. Implement responses in **Spring Boot / Spring MVC** and document the contract in **OpenAPI**.
6. Test that creation responses stay consistent with persisted data, access permissions, and retry behavior.

## 2. Starting from the resource creation contract

Suppose an order management service exposes a collection:

- **POST /api/v1/orders**: request to create an order.
- **GET /api/v1/orders/{id}**: retrieve order details by identifier.
- **GET /api/v1/orders**: query a paginated list of orders.

The client sends:

~~~http
POST /api/v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>

{
  "sku": "BOOK-42",
  "quantity": 2
}
~~~

Suppose the server has verified permissions, validated the data, and **durably created** the order with ID **8e56e37d-0c12-4fc9-9804-1ffed57bd7da**. A typical response:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/8e56e37d-0c12-4fc9-9804-1ffed57bd7da
Content-Type: application/json
Cache-Control: no-store

{
  "id": "8e56e37d-0c12-4fc9-9804-1ffed57bd7da",
  "sku": "BOOK-42",
  "quantity": 2,
  "status": "PENDING",
  "createdAt": "2026-11-18T09:00:00Z"
}
~~~

This response answers three questions:

- **201 Created:** the request has been fulfilled and resulted in the creation of one or more new resources.
- **Location:** a URI reference identifying the **primary** newly created resource, here the specific order.
- **Body:** a JSON representation describing the order's state after creation. The body may differ from the submitted payload because the server adds the ID, creation timestamp, status, or normalized values.

The client can use the reference in Location to perform a GET, update the order, or store the link. **Location is not a database file address**; it belongs to the API's public HTTP contract.

## 3. What does 201 Created actually guarantee?

According to HTTP Semantics (RFC 9110), a **201 Created** response indicates the request has been fulfilled and created one or more resources. The primary resource is identified by the **Location** header if present; if Location is absent, under HTTP semantics, the primary resource is identified by the target URI of the request.

This leads to a very practical rule:

- When a client **POSTs to a collection** and the server generates a new ID, the request target URI is the collection, such as **/orders**, whereas the new resource is **/orders/{id}**. **Return Location** to point clearly to the newly created resource.
- When a client **PUTs to a client-chosen resource URI**, such as **PUT /orders/external-123**, the target URI is already the resource URI. If PUT creates the resource successfully, return **201 Created**; Location can be returned for clarity, though it is not always required since the target URI is already known.
- A 201 response **does not require** a JSON body. However, when clients typically need the ID, status, or metadata, returning a body is a helpful design choice.
- Do not use 201 merely because a job was **enqueued** to potentially create a resource in the future. If request processing is not yet complete, **202 Accepted** usually reflects the state more accurately.

**Durability and correctness:** HTTP 201 does not by itself prove the system has database transactions, backups, or synchronous replication. The engineering team must define when creation counts as complete under business commitments. For orders, 201 should be emitted after the core order-creation transaction succeeds; auxiliary actions like sending emails can continue asynchronously if the contract states so.

### When creating multiple resources at once

201 can be used when a request creates multiple resources and has a clearly identified **primary resource**. However, for batch-creation APIs that can partially succeed, a single Location cannot describe every outcome. A separate contract is needed with per-item IDs, statuses, transaction rules, and retry behavior. Per-item statuses should not be inferred from the single HTTP response status code.

## 4. Designing the URI of the new resource

URIs are part of the API contract, so design them to be understandable to API consumers, stable, and free of internal implementation details.

| Scenario | Example URI | Role |
| --- | --- | --- |
| Collection | **/api/v1/orders** | POST target to create an order; can support paginated GET |
| Specific resource | **/api/v1/orders/8e56e37d-...** | Identifies the new order; suitable for Location |
| Nested under owner | **/api/v1/customers/42/orders/8e56e37d-...** | Suitable when the path expresses a contractual relationship |
| In-progress operation | **/api/v1/operations/op-739** | Tracks an asynchronous task; not necessarily the order URI |
| Sub-resource | **/api/v1/orders/{id}/items** | Collection of items belonging to an order |

### Principles when generating URIs

1. **Point to the resource**, not internal class names, tables, or action names. A URI like **/orders/{id}** is usually clearer than **/createOrderResult/{id}**.
2. **Use durable identifiers** consistent with publication policy. Server-generated IDs can be UUIDs, ULIDs, or another key type; unpredictable IDs must not replace authorization checks.
3. **Never place secrets in URIs**: access tokens, passwords, payment details, and personal data should not appear in path/query strings because URIs are frequently written to logs and history.
4. **Encode dynamic segments properly**. If an ID or external key contains spaces, slashes, or special characters, do not concatenate strings blindly and assume the URI is valid.
5. **Keep URIs consistent with real routes**. Never return a Location pointing to an endpoint missing from the router, an internal host, a container name, or an admin-only path.
6. **Remain stable after creation**. If data can be renamed, do not use a mutable name as the sole identifier unless an explicit redirect mechanism is designed.

### Absolute or relative Location?

HTTP allows the **Location value to be a URI-reference**, so both forms are valid:

~~~http
Location: https://api.example.com/api/v1/orders/8e56e37d-0c12-4fc9-9804-1ffed57bd7da
~~~

~~~http
Location: /api/v1/orders/8e56e37d-0c12-4fc9-9804-1ffed57bd7da
~~~

Relative values are resolved by the client against the request URI according to URI reference rules. A path starting with **/** is a host-root-relative reference, which avoids some bugs where internal hosts leak behind reverse proxies.

If the application builds an **absolute URI**, use a trusted public base URL or properly vetted proxy/forwarded header configuration. Never blindly trust client-sent **Host** or **X-Forwarded-Host** headers to construct Location, as this can lead to spoofed URLs or leak internal hosts. For multi-tenant or multi-domain systems, define explicitly which hosts are allowed to appear in Location.

## 5. Should the body of the new resource be returned?

No single body template fits every resource. Choose based on client needs and security requirements.

| Option | Example | When appropriate | Trade-offs |
| --- | --- | --- | --- |
| **201 + Location + representation** | Body contains ID, status, key attributes | Client needs to update UI immediately and avoid an extra GET | Larger response; requires stable field design |
| **201 + Location, no body** | Empty body | Client only needs the URI and will GET when needed | Client may need an additional request |
| **201 + Location + minimal representation** | ID, status, createdAt, links | Complex resource, avoiding sending full data | Must document which fields are present |
| **202 + operation** | Operation ID, PENDING status | Creation is not yet complete | Client must poll/handle callbacks and async errors |

Responses should typically contain:

- **id:** stable identifier.
- **Fields needed for display:** status or server-accepted data.
- **Server-determined metadata:** creation timestamp, version token, server-calculated total, where appropriate.
- **Optional links:** **self** or actions valid for the resource's state.

Do not mechanically echo the entire input payload. For example, an account creation API must not return passwords/password hashes; a payment creation API must not return gateway secret keys; a multi-tenant API must not display internal attributes from another tenant.

### Request DTO and response DTO should be separated

Example:

~~~json
{
  "sku": "BOOK-42",
  "quantity": 2
}
~~~

This request **does not** ask the client to assign an ID, decide the final status, or assert ownership. After checking permissions, the server returns:

~~~json
{
  "id": "8e56e37d-0c12-4fc9-9804-1ffed57bd7da",
  "sku": "BOOK-42",
  "quantity": 2,
  "status": "PENDING",
  "createdAt": "2026-11-18T09:00:00Z"
}
~~~

Separating DTOs reduces **mass assignment** risk: clients trying to inject sensitive fields like **ownerId**, **isAdmin**, or **approved=true** into the body to alter unauthorized fields. The creation contract must define which fields clients may submit and which fields the server controls.

## 6. Distinguishing Location and Content-Location

Both headers talk about URIs, yet their meanings differ.

| Header | Role | Example |
| --- | --- | --- |
| **Location** | Identifies the primary newly created resource in 201; also used for redirect targets in 3xx responses | **Location: /api/v1/orders/{id}** |
| **Content-Location** | Provides a URI identifying the resource corresponding to the **representation in the body**; not a redirect instruction | **Content-Location: /api/v1/orders/{id}** |

With 201, if **Content-Location** matches **Location**, it signals that the response payload is the current representation of the newly created resource. This helps clients with caching/metadata mechanisms, though most simple CRUD APIs do not need to add Content-Location without a clear use case.

**Do not confuse them:** Content-Location does not replace Location for announcing where a resource was created. Nor does Location prove the body matches a later GET, because the resource can continue to change.

### ETag and conditional updates

If the API returns a representation with an explicit version, consider returning **ETag**:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/8e56e37d-0c12-4fc9-9804-1ffed57bd7da
ETag: "v1"
Content-Type: application/json
~~~

The client can use the appropriate validator on the next modification:

~~~http
PATCH /api/v1/orders/8e56e37d-0c12-4fc9-9804-1ffed57bd7da HTTP/1.1
If-Match: "v1"
Content-Type: application/merge-patch+json

{"status":"CONFIRMED"}
~~~

The server only applies the update if the version condition still holds; otherwise, it returns **412 Precondition Failed** under conditional semantics. ETag generation and validation must accurately reflect the server-managed representation/version. Do not emit fake ETags or compute them from fields that do not represent the protected concurrency state.

## 7. Status codes by operation outcome

| Situation | Usually appropriate code | Reason |
| --- | --- | --- |
| POST created a new resource successfully | **201 Created** | New resource exists; URI communicated via Location |
| PUT created at a specified URI that previously did not exist | **201 Created** | PUT resulted in creating a representation at the target URI |
| PUT replaced an existing representation | **200 OK** if returning body, or **204 No Content** if no body | Not creating a new resource |
| POST performed an action without creating a new resource and returned a result | **200 OK** | Synchronous success; result is in the response body |
| Valid request accepted but processing not yet finished | **202 Accepted** | Does not claim the final resource has been created |
| Request succeeded with no body and no need to report a new resource | **204 No Content** | No representation in the response |
| Malformed JSON payload or unparseable request | **400 Bad Request** | Syntactically/format-wise invalid request |
| Missing valid authentication when endpoint requires it | **401 Unauthorized** | Proper authentication needed |
| Authenticated, but lacks permission to execute | **403 Forbidden** | Not permitted to create resources in that scope |
| Parent URI / related resource does not exist | **404 Not Found** | Depends on API policy and information hiding |
| Duplicate unique key or state conflict | **409 Conflict** | Current state prevents completing creation as requested |
| Unsupported body format | **415 Unsupported Media Type** | Invalid Content-Type |
| Syntactically valid content violating business constraints | **422 Unprocessable Content** if the API follows that convention | Client must fix data per business rules |

Choosing **400 vs. 422** for validation errors is a contract decision that must remain consistent. Many systems use 400 for Bean Validation errors, while some APIs distinguish 422 for syntactically valid data that cannot be processed semantically. Do not vary arbitrarily across endpoints.

### Response selection diagram

~~~mermaid
flowchart TD
    R[Receive creation request] --> V{Data, permissions, conditions valid?}
    V -->|No| E[Return appropriate 4xx error]
    V -->|Yes| P{Resource creation completed?}
    P -->|Not yet, async processing| A[202 Accepted + tracking URI if available]
    P -->|Completed| N{New resource created?}
    N -->|Yes| C[201 Created + resource Location]
    N -->|No| O[200 OK or 204 No Content per contract]
~~~

The diagram summarizes most POST cases. For PUT updating existing resources, apply separate rules distinguishing creation from replacement.

## 8. Asynchronous creation: don't return 201 too early

Suppose a client requests importing 10,000 products. The server only receives the request, performs basic checks, and enqueues a job; the final product records **do not exist yet**.

Appropriate response:

~~~http
HTTP/1.1 202 Accepted
Location: /api/v1/operations/op-739
Content-Type: application/json
Retry-After: 3

{
  "operationId": "op-739",
  "status": "PENDING",
  "statusUrl": "/api/v1/operations/op-739"
}
~~~

Here, **Location** per the API contract is the tracking task URI, **not** a created product URI. The client can GET the operation and observe running, failed, or succeeded statuses along with the resulting resource URI:

~~~http
GET /api/v1/operations/op-739 HTTP/1.1
Host: api.example.com
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-739",
  "status": "SUCCEEDED",
  "result": {
    "productId": "prd-101",
    "resourceUri": "/api/v1/products/prd-101"
  }
}
~~~

**202 does not define a polling protocol by itself.** Document the URI, retry interval, status meanings, operation retention window, job failure error codes, operation read permissions, and behavior for repeated requests.

Another situation: **the order has been durably created**, while sending the confirmation email is queued for later processing. In that case **201 Created** is still right for order creation if the contract only promises the order exists and email is an auxiliary task. The boundary of "created" must be defined by the domain.

## 9. POST, PUT, and who chooses the identifier?

**POST to a collection:** client asks to create an order, server decides the ID.

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json

{"sku":"BOOK-42","quantity":2}
~~~

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/8e56e37d-0c12-4fc9-9804-1ffed57bd7da
~~~

**PUT to a specific URI:** client already knows the target URI (for example, via an integration key or an allowed naming policy).

~~~http
PUT /api/v1/preferences/user-42 HTTP/1.1
Content-Type: application/json

{"theme":"dark"}
~~~

If the resource **did not exist** and is created, the response is **201 Created**. If it **already existed** and is replaced, the response is usually 200 or 204. PUT is **idempotent** regarding the intended effect of multiple identical requests, which does not mean every repetition must return the same status: the first may be 201 and subsequent ones 200/204.

**Do not allow clients to decide URIs by default** if doing so opens ID spoofing or creating resources under another owner. Enforce authorization and uniqueness in the data layer.

## 10. Implementation in Java/Spring MVC

The examples use **Java 17+** and Spring MVC. The service layer handles business validation and persistence; the controller builds the HTTP response. The code assumes repositories, permission checks, and exception handlers are appropriately implemented.

### 10.1. Defining DTOs

~~~java
import java.time.Instant;
import java.util.UUID;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record CreateOrderRequest(
    @NotBlank String sku,
    @Min(1) int quantity
) {}

public record OrderResponse(
    UUID id,
    String sku,
    int quantity,
    String status,
    Instant createdAt
) {}
~~~

Fields **id**, **status**, and **createdAt** cannot be set by the client through CreateOrderRequest. In real systems, ownership should be obtained from the authenticated principal after permission checks, not taken from an arbitrary owner field submitted by the client.

### 10.2. Controller returning 201 and Location

~~~java
import java.net.URI;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;
import jakarta.validation.Valid;

@RestController
@RequestMapping("/api/v1/orders")
@Validated
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderResponse created = orderService.create(request);

        URI location = URI.create("/api/v1/orders/" + created.id());

        return ResponseEntity
                .created(location)
                .body(created);
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderResponse> findById(@PathVariable UUID id) {
        return orderService.findById(id)
                .map(ResponseEntity::ok)
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

**Important points:**

- **ResponseEntity.created(location)** sets **201 Created** and the **Location** header.
- **body(created)** returns the new representation so clients can render it immediately.
- An **absolute path** URI starting from the host root is valid in HTTP; if the contract requires an absolute URI, build it using a trusted public base URL.
- The service must finish authoritative persistence **before** returning the response. If no record was created, do not return 201.
- The GET example returns 404 when the ID is absent. For applications with complex authorization, verify caller permissions before returning data.
- In production APIs, controllers should also return Problem Details on errors and configure validation and content negotiation rather than leaking exceptions or stack traces.

### 10.3. Transactions and atomicity

An illustrative service class:

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public OrderResponse create(CreateOrderRequest request) {
        OrderEntity entity = new OrderEntity();
        entity.setSku(request.sku());
        entity.setQuantity(request.quantity());
        entity.setStatus("PENDING");
        entity.setCreatedAt(Instant.now());

        OrderEntity saved = repository.save(entity);

        return new OrderResponse(
                saved.getId(),
                saved.getSku(),
                saved.getQuantity(),
                saved.getStatus(),
                saved.getCreatedAt());
    }

    public Optional<OrderResponse> findById(UUID id) {
        return repository.findById(id).map(saved ->
                new OrderResponse(
                        saved.getId(), saved.getSku(),
                        saved.getQuantity(), saved.getStatus(),
                        saved.getCreatedAt()));
    }
}
~~~

Imports/definitions for **OrderEntity**, **OrderRepository**, and transaction configuration are omitted to focus on the HTTP contract. With Spring's transaction proxy, the controller only returns 201 after the transactional service call commits successfully; check real-world configuration, especially with async transactions or writes across distributed systems.

**Never call an external payment service and assume a DB transaction can roll back that side effect.** If order creation includes tasks outside the database, use idempotency, outbox, sagas, or an appropriate workflow to maintain end-to-end correctness.

## 11. Retries, idempotency, and avoiding duplicate creation

POST is **not inherently idempotent**. A client can submit order creation, the server succeeds and emits 201, but the connection drops before the client receives the response. Retrying the same payload can create a **second order** unless the server enforces controls.

Depending on the domain, **Idempotency-Key** can be used:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 5be4d80d-f0db-4f91-86e5-4a9776ce930f

{"sku":"BOOK-42","quantity":2}
~~~

Proper design includes:

1. Scoping keys to **caller/tenant and operation type**; do not let keys from another account retrieve someone else's data.
2. Storing the idempotency key, request fingerprint, and result/resource URI in a race-safe mechanism using unique constraints or locks.
3. For a new key, processing creation once and saving the mapping to the new resource.
4. On retry with **same key + same valid request**, returning the outcome matching the published contract, usually the same 201 and Location, or pointing to the same resource.
5. On **same key but different payload**, returning a conflict error (e.g., 409) without creating a new resource.
6. Defining key retention, in-progress states, concurrency behavior, and retryability after timeout; avoid permanent intermediate states.

**201 does not guarantee idempotency.** Client and server must agree on the retry mechanism. If using a unique business key, you must still distinguish "previously created" from "duplicate request with mismatched data."

## 12. OpenAPI specification for creation responses

A minimal **OpenAPI 3.1** example focusing on the 201 response and Location header:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/v1/orders:
    post:
      summary: Create an order
      operationId: createOrder
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [sku, quantity]
              properties:
                sku:
                  type: string
                  minLength: 1
                quantity:
                  type: integer
                  minimum: 1
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI-reference of the new order
              schema:
                type: string
                format: uri-reference
              example: /api/v1/orders/8e56e37d-0c12-4fc9-9804-1ffed57bd7da
          content:
            application/json:
              schema:
                type: object
                required: [id, sku, quantity, status, createdAt]
                properties:
                  id:
                    type: string
                    format: uuid
                  sku:
                    type: string
                  quantity:
                    type: integer
                  status:
                    type: string
                    example: PENDING
                  createdAt:
                    type: string
                    format: date-time
        '400':
          description: Invalid request
        '409':
          description: State or business key conflict
~~~

In real implementations, also declare authentication, standard error schemas (such as Problem Details), the resource GET endpoint, 401/403 codes, and other required responses. For this lesson, the key point is that OpenAPI must document **Location as a response header** and **the schema of the created representation** so clients and tests can verify them.

If you choose to return 201 with no body, omit the **content** section of the 201 response instead of declaring a JSON schema and always returning empty. If the API only accepts an async job, document 202 and the status endpoint to match the actual workflow.

## 13. Contract testing with Spring MockMvc

Creation cases should verify **status**, **headers**, **body**, and **URI reachability**, rather than merely checking that the response succeeded.

An illustrative Spring Boot integration test:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderCreationHttpTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void create_returnsResourceUriAndReadableRepresentation() throws Exception {
        MvcResult result = mockMvc.perform(
                post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .content("""
                        {"sku":"BOOK-42","quantity":2}
                        """))
            .andExpect(status().isCreated())
            .andExpect(header().exists("Location"))
            .andExpect(jsonPath("$.id").isNotEmpty())
            .andExpect(jsonPath("$.status").value("PENDING"))
            .andReturn();

        String uri = result.getResponse().getHeader("Location");
        assertNotNull(uri);
        assertTrue(uri.startsWith("/api/v1/orders/"));

        mockMvc.perform(get(uri).accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.sku").value("BOOK-42"))
            .andExpect(jsonPath("$.quantity").value(2));
    }
}
~~~

To run this example, the project needs Spring Boot Test/MockMvc dependencies, static imports, a test database configuration, and proper authentication setup. If the endpoint requires authentication, tests must supply a valid principal rather than disabling security to turn tests "green."

### Essential test matrix

| Scenario | Expectation |
| --- | --- |
| Valid POST | 201, valid Location, response body contains ID and status |
| GET on URI from Location | 200 and returns the right resource within the same permission scope |
| Malformed request / missing required field | 400 or contract-defined validation code; no new resource |
| Unauthorized caller | Appropriate 401/403; no data created |
| Duplicate business key | 409 or specified idempotent outcome; no duplication |
| POST timeout then retry with same Idempotency-Key | Points to same resource/result; no new order created |
| Client reuses key with different payload | Conflict error; no other data written |
| DB save failure | Must not return 201; no false creation success |
| Async job creation | 202 and tracking URI/status, not pretending resource is finished |
| Behind reverse proxy | Location uses public URI, does not leak internal hostname |
| Unknown or unauthorized ID | GET returns 404/403 per policy, does not leak another tenant's data |

For systems with an API gateway, include tests routed **through public ingress**, because MockMvc alone will not catch host, context-path, TLS, or forwarded-header bugs.

## 14. Common design mistakes

### Mistake 1: Returning 200 by default after every POST

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":true}
~~~

This response leaves the client without an ID or resource location when the operation actually created a resource. When creation is complete, **201 + Location** expresses the outcome accurately. 200 is not forbidden for all POSTs, but it must accurately reflect the operation's contract.

### Mistake 2: Returning Location pointing to the collection

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders
~~~

If POST creates **one specific order**, this Location does not tell the client where the new resource lives. Return **/api/v1/orders/{id}**. If the primary resource truly is a new collection or batch result, the contract must explicitly document that distinction.

### Mistake 3: Returning 201 before persistence succeeds

For instance, a controller generates an ID, enqueues a command, and returns 201 while the consumer can still fail and the resource does not yet exist. Incomplete processing should use **202** and specify how to track or resolve failures.

### Mistake 4: Returning an ID in the body inconsistent with the URI

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/123

{"id":"456","status":"PENDING"}
~~~

Unless the contract intentionally describes different IDs, this is a serious bug. Both Location and the primary resource ID must come from **the same persisted result**.

### Mistake 5: Using resource URIs as an authorization mechanism

A URL with a hard-to-guess UUID is **not enough** to protect an order. GET/PATCH/DELETE endpoints must authenticate and authorize by user, tenant, and action.

### Mistake 6: Returning representations containing sensitive data

Do not put passwords, tokens, full card details, secrets, or staff-only internal fields into the body just because the database entity has them. Map to a response DTO per the public contract.

### Mistake 7: Confusing the Location header with a JSON self-link

The body may contain **links.self**, yet that link does not replace the HTTP meaning of **Location** in a 201 response. When both body link and header exist, ensure they point to the same primary resource.

## 15. Hands-on exercise: designing a support ticket creation API

A customer support system needs ticket creation endpoints:

- **POST /api/v1/tickets**
- **GET /api/v1/tickets/{ticketId}**

Users send **subject**, **description**, and **priority**. The server assigns **ticketId**, **createdAt**, **status=OPEN**, and the owner from the login session. After creation, the system may asynchronously publish an event to send an email.

### Tasks

1. Write a sample request body and a **201 Created** response with **Location** pointing to the new ticket.
2. Design the response DTO, explaining which fields clients may send and which are server-controlled only.
3. Implement the controller and service in Java/Spring (or equivalent) with validation and creator authorization.
4. Describe **400**, **401**, **403**, and **409** responses for appropriate situations.
5. Add **Idempotency-Key** so retries after timeouts do not create two tickets. Define key retention and different-payload handling.
6. Write an OpenAPI snippet describing the 201 response, Location header, JSON schema, and validation errors.
7. Write tests verifying a ticket is created, GET from Location returns matching data, clients cannot assign owner/status, and cross-tenant data is not leaked.
8. If ticket creation requires approval in an asynchronous workflow before the resource exists, switch the design to **202 Accepted + operation resource** and describe how clients poll status.

### Evaluation criteria

A strong solution satisfies three invariants:

- **Right code:** 201 only when contractual resource creation has finished.
- **Right location:** Location is a stable URI-reference, accessible per permissions, pointing to the right ticket.
- **Right data:** body reflects server-confirmed state without leaking sensitive fields; retries produce no duplicate side effects.

## 16. Pre-publication API checklist

| Check question | Passes when |
| --- | --- |
| Is the resource scope clearly defined? | Collection, resource URI, and ID rules are consistent |
| Do status codes reflect real outcomes? | 201 when created, 202 when incomplete, errors on failure |
| Is Location correct? | Valid URI-reference, no internal host leaked, points to primary resource |
| Is the body useful and safe? | Contract-compliant DTO, includes needed fields, omits secrets |
| Is GET on Location meaningful? | Endpoint or documentation explains access by permissions/state |
| Are duplicates and retries handled? | Data constraints, idempotency, and concurrency are defined |
| Are validation and authorization in place? | Invalid/unauthorized requests do not create data |
| Does OpenAPI match the implementation? | Documents 201/Location/body, 202, errors, and schemas |
| Are end-to-end tests present? | Tests cover status + header + body + GET + error cases |
| Have proxies/gateways been considered? | Public URIs are accurate in real deployment environments |

## 17. Key takeaways

**Resource creation is a complete HTTP contract:** the client sends a request to a collection or target URI, the server validates and creates the data, and then responds with the right status, resource URI, and appropriate representation. The trio **201 Created + Location + meaningful body** is a very useful pattern for synchronous POST creation, but must be adjusted when resources already exist, operations run asynchronously, multiple resources are created, or idempotency is required.

When reviewing your design, ask from the client's perspective: **"What resource did I just create, which URI is the primary reference, what data was actually saved, and what happens if I send the request again?"**
