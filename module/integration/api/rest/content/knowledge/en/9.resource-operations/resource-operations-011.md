# Preventing Internal Data Models from Dictating the Entire API Design

> **Scope:** Lesson in **INTEGRATION_API_REST**, chapter **Resource Operations**. Learners design REST APIs deliberately around resources, URIs, HTTP methods, status codes, and data contracts—keeping public structures aligned with client needs rather than mirroring database tables or JPA Entities. Examples use Java/Spring, DTOs, mappers, OpenAPI, pagination, idempotency, authentication, authorization, and contract testing; identical principles apply to other stacks.

## 1. Problem: a database table is not automatically an API resource

In a new project, the fastest way to spin up endpoints often seems to be creating a JPA Entity, repository, and controller that serializes the entity straight to JSON. Given an `orders` table, developers immediately expose `GET /orders`, `POST /orders`, `PUT /orders/{id}`, and `DELETE /orders/{id}` with every column open to clients. That feels convenient early on, yet over time every internal change turns into a breaking change for clients:

- Renaming column `customer_id` to `buyer_account_id` unexpectedly renames JSON keys.
- Splitting `orders` and `order_items` alters the JSON shape even though order placement did not change.
- Adding `fraud_score`, `internal_note`, or `cost_price` accidentally leaks them in API responses.
- Clients can submit `status: "PAID"` or `discountPercent: 100` because entity fields expose setters.
- Lazy relationships trigger N+1 queries, circular serialization loops, or `LazyInitializationException`.
- A business workflow like cancelling an order requires refund and return rules, yet `DELETE /orders/{id}` blindly deletes the row outside any workflow.

**Core anti-pattern:** treating the storage schema as the default API contract, coupling clients to database optimizations, persistence frameworks, and internal code structure. APIs exist to exchange **meaningful capabilities and information with consumers**, not to expose server memory directly.

This does not mean every DTO must differ field-for-field from tables. For straightforward CRUD features, public resources may resemble stored rows closely. What matters is that similarity is **deliberate and controlled**, never an accidental side effect of a serializer.

### 1.1. Learning outcomes

After this lesson, learners will be able to:

- Distinguish **API resources**, **JSON representations**, **domain models**, **persistence entities**, and **database schemas**.
- Recognize when an API is overly coupled to DB schemas/JPA Entities and explain its impact on security, performance, versioning, and client experience.
- Design URIs and operations from business journeys, resource lifecycles, and aggregate boundaries.
- Design request/response DTOs with stable public fields, validation rules, edit permissions, and clear error contracts.
- Implement controllers, application services, mappers, and repositories in Java/Spring without exposing persistence models.
- Apply idempotency, ETag/`If-Match`, pagination, caching, and OpenAPI appropriately to protect contracts across internal refactors.
- Write contract tests enabling internal storage refactors while keeping clients working seamlessly.

## 2. Five concepts to distinguish

| Concept | What question does it answer? | Ordering system example | Must it be public to clients? |
|---|---|---|---|
| **API resource** | Which business object or concept is the client acting upon? | An order identified as `ord_916` | URI and behavior yes; storage layout no |
| **Representation** | What data is published at read or write time? | JSON containing order ID, status, line items, total | Yes, per permissions and contract |
| **Domain model** | What are the business rules and invariants? | Orders cannot confirm without reserved stock; cancellation rules | Not necessarily; may stay internal |
| **Persistence entity / ORM mapping** | How does the application interact with stored data? | `OrderEntity`, `OrderLineEntity`, version column | No |
| **Database schema** | How is data physically organized and normalized? | Tables `orders`, `order_lines`, `payment_attempts` | No |

One **resource** can aggregate data from multiple tables or services. Conversely, an internal table might never merit its own endpoint because it exists purely as an implementation detail. Resources typically have stable URI identities, supported HTTP methods, and state-/permission-dependent representations.

~~~mermaid
flowchart LR
    C["Web / mobile / partner clients"] -->|"HTTP: URI, method, JSON, status"| A["REST API contract"]
    A -->|"DTO + validation + authorization"| UC["Application use case"]
    UC -->|"Domain objects and business rules"| D["Domain model"]
    D -->|"Repository abstraction"| R["Persistence adapter / JPA"]
    R --> DB[("Tables / indexes / storage")]
    UC --> M["Response projection / mapper"]
    M --> A
    note1["Entities/schemas can evolve while keeping public DTOs intact"] -.-> R
~~~

The diagram highlights distinct layer responsibilities. Small applications need not split into separate physical modules, yet should still preserve **input/output data and behavioral boundaries** independent of the persistence framework.

## 3. Start from business journeys, not from tables

Suppose an e-commerce backend internally has these tables:

~~~text
customer_accounts
orders
order_lines
payment_attempts
inventory_reservations
shipment_events
fraud_reviews
audit_entries
~~~

This relational schema aids storage design yet does not tell you directly what clients need to do. Ask users and partners:

1. Customers need to **place orders**, inspect orders, check shipping status, and request cancellations.
2. Support agents need **lookup** capabilities without seeing internal fraud-investigation details.
3. Payment providers need to deliver transaction outcomes under a separate authenticated webhook contract.
4. Operations teams investigate incidents and inspect internal audits, separate from customer-facing JSON.

From this, design resources and operations:

| Need | Possible URI and method | Meaning to client |
|---|---|---|
| Create order | `POST /v1/orders` | Requests creating an order; server calculates prices and checks constraints |
| Read order | `GET /v1/orders/{orderId}` | Fetches the order representation the caller is permitted to view |
| List user's orders | `GET /v1/orders?limit=20&cursor=...` | Browses orders with controlled pagination |
| Request cancellation | `POST /v1/orders/{orderId}/cancellations` | Creates a **cancellation request** workflow, which may succeed or be rejected |
| Read cancellation status | `GET /v1/orders/{orderId}/cancellations/{id}` | Inspects business outcome of a cancellation request |
| Check shipping status | `GET /v1/orders/{orderId}/tracking` | Aggregated view from shipment events without exposing raw rows |

URIs are illustrative, not a single rigid standard. For a simple, always-synchronous cancellation, updating an order resource or creating a cancellation resource can both be considered. When cancellation involves refunds, stock release, and waiting on external services, a **cancellation request resource** captures the lifecycle far better than deleting the `orders` row.

### 3.1. Questions for selecting resources

When evaluating a proposed resource concept, check:

- **Identity:** do clients need to reference it across multiple calls or sessions?
- **Lifecycle:** what rules govern its creation, transitions, and completion?
- **Ownership:** who may read, create, edit, cancel, and in which states?
- **Invariants:** which fields must the server calculate or enforce rather than trusting client input?
- **Boundaries:** is it a business object, a trackable action/process, or merely a DB detail?
- **Stability:** do its name and shape hold long-term meaning for users/partners, or merely describe current storage mechanics?

**Not every table needs CRUD, and not every resource needs GET/POST/PUT/PATCH/DELETE.** Pick methods according to real behavior and HTTP semantics.

### 3.2. Designing representations from the client's perspective

An **order-creation request** needs only data the client is authorized to propose:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Idempotency-Key: 475990a5-887f-4fb2-9acd-0fb3a1b79ed1
Content-Type: application/json

{
  "shippingAddressId": "addr_84",
  "items": [
    {"sku": "BOOK-123", "quantity": 2}
  ]
}
~~~

The server resolves the account from the authenticated identity, verifies the address belongs to that customer, looks up valid prices and promotions, computes totals using exact decimals, checks stock, and assigns the initial status. Never let clients supply `ownerId`, `totalAmount`, `paymentStatus`, `fraudScore`, or `createdAt` when those belong to server control.

The **creation response** can look like:

~~~http
HTTP/1.1 201 Created
Location: https://api.example.test/v1/orders/ord_916
Content-Type: application/json
ETag: "ord_916-v1"

{
  "id": "ord_916",
  "status": "PENDING_PAYMENT",
  "currency": "VND",
  "totalAmount": "250000",
  "items": [
    {
      "sku": "BOOK-123",
      "displayName": "Core Java Book",
      "quantity": 2,
      "unitPrice": "125000"
    }
  ],
  "createdAt": "2026-11-18T09:00:00Z",
  "links": {"self": "/v1/orders/ord_916"}
}
~~~

Here, monetary amounts are passed as **decimal strings** to avoid binary floating-point surprises across clients. That is a contract choice; another API might use integer minor units plus currency or JSON numbers with stated precision. What is mandatory is publishing unit, rounding, currency, and range rules clearly.

### 3.3. A single JSON document can aggregate multiple sources

An order resource might draw header fields from `orders`, line items from `order_lines`, display names from a catalog service, and payment status from a payment service. APIs do not have to mirror every foreign key as its own URI. Still, aggregation requires explicit design for **latency, caching, fallbacks, and consistency**. If the catalog service is unreachable, does the API serve snapshotted product names or fail/omit fields? That decision belongs in the contract.

## 4. Database-driven API anti-patterns

| Anti-pattern | Symptom | Consequence | Better design |
|---|---|---|---|
| **Database-as-API** | URIs and JSON reuse raw table/column names | Clients couple tightly to schema | Define resources and fields around consumer needs |
| **Expose JPA Entity** | Controller returns `OrderEntity` directly | Data leaks, lazy loads, cycles, N+1, serializer dictates contract | Use request/response DTOs or controlled projections |
| **Generic CRUD for every table** | Every table gets GET/POST/PUT/DELETE | Allows operations bypassing business rules | Expose endpoints matching lifecycles and invariants |
| **Mass assignment** | `save(requestBody)` populates all entity fields | Clients tamper with status/price/owner | Whitelist editable fields; split input DTOs by use case |
| **Deep ORM graph** | JSON dumps full lazy/eager relations | Bloated payloads, reference cycles, N+1, data leaks | Flat DTOs, resource links, targeted queries |
| **Leaky internal IDs** | Clients see join-table keys or technical transaction IDs | Coupling and enumeration risks | Stable public IDs mapped to internal PKs if needed |
| **Data access dictates authorization** | If a DB row exists, return it | BOLA/IDOR, cross-tenant leaks | Authorize principal and resource before returning |
| **Arbitrary status columns** | `PATCH {"status":"PAID"}` | Bypasses payment verification | Transition state through guarded business use cases |
| **Filtering by SQL column names** | Client sends `sort=cost_price,table_id` | Exposes schema, causes unstable or expensive queries | Allowlist public filter/sort names |
| **Passing raw DB errors to API** | Returns constraint names or SQL exceptions | Leaks internals, breaks SDK generation | Map to stable HTTP statuses and Problem Details |

### 4.1. Example of a harmful controller

~~~java
// ANTI-PATTERN: illustrates problems only; never use as a production API.
@RestController
@RequestMapping("/v1/order_table")
class UnsafeOrderController {
    private final JpaRepository<OrderEntity, Long> repository;

    @PostMapping
    OrderEntity create(@RequestBody OrderEntity entity) {
        return repository.save(entity);
    }

    @GetMapping("/{id}")
    OrderEntity get(@PathVariable Long id) {
        return repository.findById(id).orElseThrow();
    }
}
~~~

The flaw goes well beyond ugly URI names. Taking `OrderEntity` in requests lets deserializers populate fields clients must never control. Returning the entity in responses turns associations, Jackson annotations, Java field types, column names, and lazy loading into unintended parts of the public contract. Even with `@JsonIgnore`, ignored fields vary across use cases and user roles.

## 5. Contract-first design: from needs to requests/responses

**Contract-first** here means finalizing resource semantics, fields, error codes, permissions, and examples before locking in how persistence stores them. Writing OpenAPI before every line of code is not mandatory; what matters is that contracts can be reviewed and tested independently of DB schemas.

A repeatable workflow:

1. **Pick journeys:** "Customer places order," "Customer views order," "Customer requests cancellation."
2. **List business invariants:** server computes prices, never exceed confirmed stock, only order owner may cancel under eligible conditions.
3. **Define resources:** names, URIs, identifiers, lifecycles, links, and permissions.
4. **Define representations:** fields accepted from clients, returned by server, or hidden for security.
5. **Define HTTP contracts:** methods, statuses, `Location`, `ETag`, `If-Match`, errors, pagination, caching, and idempotency.
6. **Define translation layers:** DTO → command → domain → persistence, and domain/read projection → response DTO.
7. **Define test cases:** happy paths, bad inputs, unauthorized callers, state conflicts, retries, and DB schema refactors.

### 5.1. Separate DTOs per behavior

Never create one giant `OrderDto` serving as POST input, PATCH input, GET output, admin response, and DB write payload. Different use cases have distinct requirements:

| DTO | Allowed fields | Deliberately excluded fields |
|---|---|---|
| `CreateOrderRequest` | `shippingAddressId`, `items[].sku`, `items[].quantity` | `id`, `ownerId`, `price`, `paymentStatus`, `createdAt` |
| `OrderResponse` | ID, public status, item snapshots, money, timestamps, links | Fraud score, internal notes, raw tokens, hashes, investigation data |
| `CancelOrderRequest` | Reason from allowed list, brief optional note | Authority to force refunds or override payment provider IDs |
| `SupportOrderView` | Fields support agents are authorized to inspect | Security-team internal data, secret keys |

Choose DTOs by **purpose and authorization**, not table structure. A field may exist in the domain without belonging to any public representation.

### 5.2. Never "silently ignore" unknown fields on sensitive commands

Suppose a client sends `{"status":"PAID"}` inside an order-creation request. Silently ignoring it leaves the client thinking status updated; binding it to the entity creates a security hole. Decide explicitly:

- Request schemas include only permitted fields.
- Handle unknown/unsupported fields per published policy (e.g., reject with `400`, or ignore with documented backward-compatibility rules).
- On sensitive state-changing commands, prefer **rejecting out-of-contract fields** so client misunderstandings surface fast.

Never use a generic object mapper to copy arbitrary JSON keys onto entities by name without an allowlist.

## 6. HTTP methods express behavior, not SQL operations

REST resources have lifecycles; SQL `INSERT/UPDATE/DELETE` are internal implementation details, not determinants of HTTP methods.

| HTTP method | Semantics | Ordering scenario | Notes |
|---|---|---|---|
| `GET` | Read representation, protocol-safe | Read order, order list | Never use GET to cancel or pay |
| `POST` | Submit processing request under target resource semantics | Create order, request cancellation, start report export | Not inherently idempotent; guard against retry duplicates |
| `PUT` | Create/replace target resource state per defined representation | Replace full settings of a resource with clear control | Semantically idempotent; never force into "update all columns" |
| `PATCH` | Apply a set of changes to target resource | Edit user-editable fields | Requires patch document format, validation, and conflict rules |
| `DELETE` | Request removing target resource link/availability per contract | Delete draft if domain allows | Do not default to cancelling paid orders or physical erasure |

For instance, `POST /orders/{id}/cancellations` creates a cancellation request with identity and status. Behind the scenes the system may write multiple tables and call payment/inventory services, without clients needing to know SQL steps. If synchronous and creating a cancellation resource, return `201 Created` with `Location` pointing to the cancellation; if queued for deferred execution, `202 Accepted` with an operation/monitor URI fits per contract.

Avoid turning every action into `POST /cancelOrder` or `POST /updateOrder` mirroring internal method names, while also avoiding forcing complex workflows into meaningless CRUD. A **resource representing a business request or process** provides clean URIs and trackable statuses.

### 6.1. PUT and PATCH do not mean "allow editing the whole entity"

When shipping address is an editable sub-resource, the API can expose:

~~~http
PATCH /v1/orders/ord_916/shipping-address HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Content-Type: application/merge-patch+json
If-Match: "shipping-ord_916-v2"

{"recipientName":"Nguyen An"}
~~~

This represents an **independent shipping-address representation** if the API defines that resource and permits editing under current order state. JSON Merge Patch follows specific rules: objects contain only fields to change; `null` deletes fields; arrays replace wholesale rather than element-merging. If using `application/json-patch+json`, syntax and semantics differ completely. Document the exact patch format, allowed fields, and `null` handling.

Never allow arbitrary PATCHing of `status` from `PENDING_PAYMENT` to `PAID`. That transition depends on verified payment evidence and must pass through a protected use case.

### 6.2. Concurrency: `ETag` and `If-Match`

Suppose two clients both read a shipping address at version 2. Client A updates it to version 3; client B submits an edit based on version 2. Unconditional overwrites lose A's edit.

A clean design returns:

~~~http
HTTP/1.1 200 OK
ETag: "shipping-ord_916-v2"
Content-Type: application/json

{"recipientName":"Nguyen An","city":"Hanoi"}
~~~

Updates then include `If-Match: "shipping-ord_916-v2"`. If the version already changed, the server returns:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-resource",
  "title": "Resource was modified",
  "status": 412,
  "detail": "Resource version has changed. Reload before modifying."
}
~~~

If an endpoint mandates preconditions and the header is missing, `428 Precondition Required` fits. `409 Conflict` fits **business rule or state conflicts** outside HTTP preconditions. Do not leak a raw `version` column publicly merely because JPA uses `@Version`; ETags can incorporate internal versions and representation policies while maintaining valid HTTP validator semantics. For strong ETags, values must change whenever the corresponding representation changes; never rely blindly on a DB version column that misses fields aggregated from external services.

## 7. Java/Spring design with clean boundaries

### 7.1. Request/response DTOs

Concise example with Java 17+, Spring MVC, and Jakarta Validation:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;

public record OrderLineInput(
    @NotBlank String sku,
    @Min(1) int quantity
) {}

public record CreateOrderRequest(
    @NotBlank String shippingAddressId,
    @NotEmpty List<@Valid OrderLineInput> items
) {}

public record OrderLineResponse(
    String sku,
    String displayName,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderResponse(
    String id,
    String status,
    String currency,
    BigDecimal totalAmount,
    List<OrderLineResponse> items,
    Instant createdAt
) {}
~~~

These DTOs **contain no `OrderEntity`, `paymentToken`, or `internalNote`**. Also add list-size caps, string length bounds, ID format validation, and total-quantity limits to block oversized payloads. Annotations check structure; use cases still verify stock, pricing, address ownership, and business rules.

`BigDecimal` fits exact monetary math in Java, while JSON serialization format (number vs. string), precision, and currency units must stay consistent across Jackson, OpenAPI, and clients. These DTOs **illustrate shape only**; do not assume Jackson serializes `BigDecimal` as strings like the HTTP example in Section 3.2 without explicit configuration and tests.

### 7.2. Application layer receives commands, returns projections

~~~java
import java.util.List;

public record PlaceOrderCommand(
    String authenticatedCustomerId,
    String shippingAddressId,
    List<OrderLineInput> items
) {}

public record CreatedOrder(
    String id,
    OrderView view
) {}

public record OrderView(
    String id,
    String status,
    String currency,
    java.math.BigDecimal totalAmount,
    List<OrderLineView> items,
    java.time.Instant createdAt
) {}

public record OrderLineView(
    String sku,
    String name,
    int quantity,
    java.math.BigDecimal price
) {}

public interface OrderApplicationService {
    CreatedOrder placeOrder(PlaceOrderCommand command);
    OrderView findVisibleOrder(String id, String authenticatedCustomerId);
}
~~~

The service uses commands bound to verified identity, never trusting client-passed `customerId`. `OrderView` is an internal API read projection, not a JPA Entity. The domain can model an `Order` aggregate enforcing invariants, while repository/persistence adapters translate between domain objects and tables.

### 7.3. Controller orchestrates HTTP only

~~~java
import java.net.URI;
import java.security.Principal;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

@RestController
@RequestMapping("/v1/orders")
public class OrderController {
    private final OrderApplicationService application;
    private final OrderApiMapper mapper;

    public OrderController(
            OrderApplicationService application,
            OrderApiMapper mapper) {
        this.application = application;
        this.mapper = mapper;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            Principal principal) {
        var command = new PlaceOrderCommand(
            principal.getName(),
            request.shippingAddressId(),
            request.items());
        CreatedOrder created = application.placeOrder(command);

        URI location = ServletUriComponentsBuilder.fromCurrentRequest()
            .path("/{id}")
            .buildAndExpand(created.id())
            .toUri();

        return ResponseEntity.created(location)
            .body(mapper.toResponse(created.view()));
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderResponse> get(
            @PathVariable String id,
            Principal principal) {
        OrderView visible = application.findVisibleOrder(
            id, principal.getName());
        return ResponseEntity.ok(mapper.toResponse(visible));
    }
}
~~~

`Principal` represents an authenticated identity. Production apps must configure Spring Security, authentication, authorization, and missing-principal handling; merely accepting a parameter does not secure anything. `findVisibleOrder` must verify owner/tenant even with unguessable IDs. Place `@Transactional` and transaction boundaries in the appropriate service/repository layer—never have controllers call `JpaRepository.save(requestBody)`.

`ServletUriComponentsBuilder` derives URIs from the request, so behind proxies configure **trusted proxy** forwarded headers and public origin rules; otherwise `Location` can leak internal hostnames or be spoofed via untrusted headers. Preferring a fixed public base URL is often safer. This example omits Idempotency-Key handling to keep layering focused; add durable idempotency middleware/services matching the contract before production.

### 7.4. Mapper selects public fields

~~~java
import java.util.List;
import org.springframework.stereotype.Component;

@Component
public class OrderApiMapper {
    public OrderResponse toResponse(OrderView view) {
        List<OrderLineResponse> lines = view.items().stream()
            .map(line -> new OrderLineResponse(
                line.sku(),
                line.name(),
                line.quantity(),
                line.price()))
            .toList();

        return new OrderResponse(
            view.id(),
            view.status(),
            view.currency(),
            view.totalAmount(),
            lines,
            view.createdAt());
    }
}
~~~

Mappers must never silently trigger DB queries or remote service calls per line item. Application/query services should load targeted projections, batch lookups, or deliberate joins to avoid N+1 queries. For large collections, expose links or separate paginated endpoints instead of deeply nested payloads.

### 7.5. Persistence entities can evolve independently

Suppose `OrderEntity` originally holds `customerId`, `createdAt`, and `OrderLineEntity` items. Later, the database team splits tables for storage scaling, renames `customer_id` to `buyer_account_id`, or moves pricing snapshots to a separate table. As long as the persistence adapter returns the same domain/read projection, **the public `OrderResponse` contract remains unchanged**.

This is **conditional stability**: if business semantics genuinely change—say, deprecating an order state or changing tax calculation—evolve the API intentionally via new fields, sub-resources, or versions with managed transitions. The goal is not blocking API evolution, but **avoiding forced client changes purely from storage refactors**.

## 8. Protecting data, preventing mass assignment and information leaks

### 8.1. Write-field allowlist

Suppose a client submits:

~~~json
{
  "shippingAddressId": "addr_84",
  "items": [{"sku":"BOOK-123","quantity":2}],
  "ownerId": "user_other",
  "status": "PAID",
  "totalAmount": "0",
  "internalNote": "approve"
}
~~~

Binding straight to entities lets extra fields overwrite internal state. With dedicated DTOs, requests express only permitted intent while status/totals/ownership stay server-controlled. Test that out-of-contract fields are rejected or handled per documented policy; on sensitive commands, **rejecting unknown fields** surfaces client errors instead of failing silently.

### 8.2. Object-level authorization checks

For `GET /v1/orders/ord_916`:

1. Authenticate caller from bearer token/session.
2. Fetch order by ID scoped to the right tenant (or owner-constrained query).
3. Verify read permissions by role and state; e.g., support staff may view a restricted subset.
4. Select the matching response projection; never send internal fields hoping the frontend hides them.
5. Return `403 Forbidden` or `404 Not Found` per existence-hiding policy.

Having a valid `orderId` in the DB never proves the caller may read it. This vulnerability class is known as **Broken Object Level Authorization (BOLA)** or IDOR.

### 8.3. Personal data, secrets, and caching

Never auto-serialize `CustomerEntity` or `PaymentEntity` graphs into responses, as they often carry emails, phone numbers, tokens, and payment histories. Tailor representations to the caller's minimum needs and mask fields where appropriate. For sensitive responses, use `Cache-Control: private` or `no-store` as required; never let shared caches serve one user's order to another. ETags and conditional GET still work when cache policies and user scopes are properly isolated.

## 9. Pagination, filtering, and sorting: do not turn query strings into public SQL

ORM-driven internal APIs sometimes pass `sortBy=internalColumn` or arbitrary predicates straight to repositories. That couples clients to column names, enables expensive queries or unauthorized field access, and with dynamic SQL can introduce injection risks.

Define filters/sorts **in domain terminology**:

~~~http
GET /v1/orders?status=SHIPPED&limit=20&sort=createdAt_desc HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
~~~

Sample response:

~~~json
{
  "data": [
    {"id":"ord_916","status":"SHIPPED","totalAmount":"250000","currency":"VND"}
  ],
  "page": {
    "limit": 20,
    "nextCursor": "opaque_cursor_example",
    "hasMore": true
  }
}
~~~

`sort=createdAt_desc` is an **allowlisted public identifier**. Adapters can map it to renamed or composite columns if schemas evolve. Cap `limit` explicitly and reject invalid inputs; block arbitrary internal fields outside the allowlist.

### 9.1. Offset vs. cursor pagination

| Approach | Pros | Limitations |
|---|---|---|
| `offset/limit` | Easy to explain; fine for small, mostly static datasets | Deep pages are costly; concurrent inserts/deletes cause duplicates or skipped rows |
| `cursor/limit` | Suits large streams, usually more stable when sorted deterministically | Cursors must be managed, tied to sort/filter/TTL |

Keep cursors **opaque to clients**, encoding sort keys, filters, and scope, signed/encrypted against tampering if needed. Ensure deterministic sort ordering such as `createdAt DESC, id DESC` to break timestamp ties cleanly. Avoid exposing raw internal primary keys as plain cursors if they are implementation details; they may sit inside an opaque token without clients relying on their meaning.

**Pagination stability does not automatically give snapshot consistency** across concurrent edits. If exact point-in-time exports are needed, build snapshot/export jobs or use snapshot isolation rather than relying on cursors alone.

## 10. API errors must express business meaning

Never return raw SQL/JPA exceptions like `ConstraintViolationException: uq_orders_customer_id` to clients. Internally, unique constraints enforce integrity; at the API layer, map them to stable **HTTP statuses and Problem Details**.

| Error | Suitable status in many APIs | Notes |
|---|---|---|
| Malformed JSON / missing required field | `400 Bad Request` | Schema validation |
| Unauthenticated | `401 Unauthorized` | Proper auth / `WWW-Authenticate` |
| Unauthorized for order | `403 Forbidden` or `404 Not Found` | Per resource-disclosure policy |
| Order absent | `404 Not Found` | Leaks no DB details |
| Cannot cancel because shipped | `409 Conflict` | Business state conflict |
| Syntactically valid input violating processing rules | `422 Unprocessable Content` | E.g., disallowed export date range |
| Stale `If-Match` on PATCH | `412 Precondition Failed` | Conflicts with request precondition |
| Missing required precondition | `428 Precondition Required` | When API mandates precondition |
| Retrying POST past rate limit | `429 Too Many Requests` | Can include `Retry-After` |
| Dependent system temporarily down | `503 Service Unavailable` when appropriate | Define retry/backoff policy |

Business error example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "The order has already entered shipping and cannot be cancelled directly.",
  "code": "ORDER_NOT_CANCELLABLE",
  "orderId": "ord_916"
}
~~~

Document error types, `code`, field errors, and statuses; the `type` URL above is illustrative. Omit stack traces, table names, internal paths, or other users' data. A `@RestControllerAdvice` can map domain exceptions to Spring's `ProblemDetail`, keeping controllers decoupled from individual `SQLException`s.

## 11. Idempotency: designed around business effects

`POST /orders` can be retried if the client disconnects after the server persisted the order and before receiving `201`. Without protection, two orders are created. One pattern uses `Idempotency-Key` scoped by caller/tenant, operation, and payload fingerprint.

Contracts must specify:

1. For **same key and same content**, return the same order/compatible response without creating another order.
2. For **same key with different payload**, return a documented conflict error, such as `409`.
3. Reserving the key and writing the business effect must be **atomic/durable** to block concurrent duplicates.
4. Define key TTL; once expired, retries are no longer guaranteed deduplicated under that key.
5. Authorization cannot be bypassed merely by guessing another user's key.

HTTP-level idempotency does not automatically protect queue/worker redeliveries. Payments or notification side effects need deduplication keys or constraints inside their respective handlers.

This design centers on **"one business intent causes one logical effect,"** regardless of whether persisted data spans one table or ten.

## 12. OpenAPI: the contract is an asset independent of internal schemas

API specifications should publish URIs, methods, request bodies, response DTOs, statuses, headers, errors, security schemes, and idempotency rules. Concise OpenAPI 3.1 example:

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create order from customer-permitted details
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema: {type: string}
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
              schema: {type: string, format: uri}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '400': {description: Invalid request}
        '401': {description: Authentication required}
        '409': {description: Business or idempotency conflict}
        '422': {description: Unprocessable data per rules}
  /v1/orders/{orderId}:
    get:
      summary: Read an order visible to the caller
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: orderId
          required: true
          schema: {type: string}
      responses:
        '200':
          description: Order exists and is readable
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '403': {description: Forbidden}
        '404': {description: Not found or hidden}
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    CreateOrderRequest:
      type: object
      required: [shippingAddressId, items]
      additionalProperties: false
      properties:
        shippingAddressId: {type: string}
        items:
          type: array
          minItems: 1
          items:
            type: object
            required: [sku, quantity]
            additionalProperties: false
            properties:
              sku: {type: string}
              quantity: {type: integer, minimum: 1}
    OrderResponse:
      type: object
      required: [id, status, currency, totalAmount, items, createdAt]
      properties:
        id: {type: string}
        status:
          type: string
          enum: [PENDING_PAYMENT, CONFIRMED, SHIPPED, CANCELLED]
        currency: {type: string}
        totalAmount:
          type: string
          description: Decimal string without currency symbol; unit matches currency
        items:
          type: array
          items:
            type: object
            properties:
              sku: {type: string}
              displayName: {type: string}
              quantity: {type: integer}
              unitPrice: {type: string}
        createdAt: {type: string, format: date-time}
~~~

This is a **concise** contract illustration, not a complete production API. Add operationIds, response examples, Problem Details schemas, pagination, `ETag` headers where optimistic concurrency applies, and all remaining business endpoints. `bearerFormat: JWT` is documentation metadata; actual token format and permissions must still be validated at runtime.

Setting `additionalProperties: false` in request schemas expresses intent to reject unknown fields. OpenAPI helps drive contract tests, yet **does not automatically make Jackson reject unknown fields**; configure runtime deserialization/validation and test it directly.

## 13. Changing internals while keeping the external contract intact

### 13.1. Database refactoring example

Version A stores:

~~~text
orders(id, customer_id, status, total, created_at)
order_lines(id, order_id, sku, qty, unit_price)
~~~

Version B optimizes storage:

~~~text
purchase_orders(pk, buyer_account_id, lifecycle_code, created_on)
order_amount_snapshots(order_pk, currency_code, amount_decimal)
purchase_items(pk, order_pk, product_code, units, price_at_order)
~~~

Clients **still** call `GET /v1/orders/ord_916` and receive `id`, `status`, `currency`, `totalAmount`, `items`, `createdAt`. The persistence adapter maps B into the public projection while preserving semantics. Real migrations still require backfills, consistency checks, updated queries/indices, and rollback plans—never assume column renames are risk-free.

### 13.2. Expand–migrate–contract plan

1. **Expand:** add new tables/columns/write paths while keeping backward-compatible reads on old data.
2. **Migrate:** backfill, reconcile counts/values, update repositories/read projections; if dual-writing, guard against drift and reconcile errors.
3. **Switch:** shift application reads/writes to the new store with monitored rollouts; run contract and performance tests.
4. **Contract:** once old dependencies are gone, drop legacy structures per plan after verifying rollback safety and retention.

Throughout, the API layer need not break. Conversely, if business semantics truly change—for instance, an order splitting into multiple shipments where a single `status` no longer suffices—evolve the API deliberately via new fields, sub-resources, or versions, communicating timelines to clients.

### 13.3. Versioning based on contract changes

Not every DB migration needs `/v2`. Consider new versions or compatibility layers only on **breaking** changes to the public contract, such as:

- Removing or changing the meaning of a client-consumed field.
- Altering money formats or enum values so old clients misinterpret them.
- Switching an endpoint from synchronous creation to async workflow without compatibility support.
- Changing authorization or query semantics in ways that break committed client journeys.

Adding optional fields is usually more compatible, though you should verify how existing clients handle unknown fields or enums. Use consumer-driven contract tests or telemetry to learn which fields clients actually rely on before changing them.

## 14. Testing to prove the API is independent of persistence

### 14.1. Test matrix

| Group | Scenario | Expectation |
|---|---|---|
| Create order | Send contract fields only | `201 Created`, valid Location, server-calculated pricing |
| Mass assignment | Include extra `status`/`totalAmount`/`ownerId` | Cannot alter internals; error/behavior matches contract |
| Read order | Read caller's own order | `200`, only public fields, matches schema |
| BOLA | User B reads A's `orderId` | `403`/`404`, zero data leaked |
| Validation | Quantity ≤ 0 or unauthorized address | Appropriate `400`/`422`/`403`, no bad order created |
| Workflow | Cancel order in disallowed state | `409` and stable business error code |
| Optimistic concurrency | PATCH with stale ETag | `412`, newer update preserved |
| Idempotency | POST with same key/payload twice or concurrently | Single logical order, consistent response/Location |
| Pagination | Limit over max, tampered cursor, unknown sort | Clean contract error, no internal query leaked |
| Serialization | Entity with lazy/cyclic associations | Response DTO keeps expected shape and cost without loops |
| Internal migration | Rename/split DB tables keeping behavior | Public contract tests stay green |
| Error mapping | DB unique constraint violation | Stable Problem Details, no SQL exposed |
| Security/cache | Read caches or logs from another tenant | Zero PII, secrets, or cross-tenant responses leaked |

### 14.2. Purposeful test layers

- **Schema/contract tests:** verify status, `Location` header, field names, types, enums, errors, and OpenAPI alignment against live responses.
- **Controller tests (MockMvc):** verify input validation, status mapping, security filters, and DTO serialization with purposefully mocked use cases.
- **Application/domain tests:** verify business constraints, state transitions, and pricing/stock/authorization logic.
- **Repository integration tests:** verify projection mappings against real schemas, transactions, batch/eager fetching, N+1 avoidance, and index usage.
- **Consumer-driven tests:** if independent clients/partners exist, verify their relied-upon assumptions and catch breaking changes pre-rollout.
- **Migration tests:** run against representative sample data, reconcile before/after states, and verify semantically identical public responses.

Avoid shallow tests that merely verify a mapper copied fields using the exact same logic while failing to guard real risks: mass assignment, data leaks, lost orders, lost updates, miscalculated totals, or JSON breakage across DB refactors.

### 14.3. Meaningful MockMvc assertion example

~~~java
// Illustrative assertion snippet assuming configured @WebMvcTest,
// mocked application service, and valid Spring Security user context.
mockMvc.perform(post("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "shippingAddressId": "addr_84",
              "items": [{"sku":"BOOK-123","quantity":2}]
            }
            """))
    .andExpect(status().isCreated())
    .andExpect(header().exists("Location"))
    .andExpect(jsonPath("$.id").value("ord_916"))
    .andExpect(jsonPath("$.status").value("PENDING_PAYMENT"))
    .andExpect(jsonPath("$.internalNote").doesNotExist());
~~~

This is an **illustrative assertion fragment**, not a standalone runnable test class: configure principals, mock dependencies, use-case stubs, and imports. Add tests submitting out-of-contract fields, cross-user read attempts, and concurrent order creation; checking absent fields alone is insufficient proof of security.

## 15. Practice exercise: fixing a database-coupled API

**Scenario:** a team currently has:

~~~text
Table customers(id, email, phone, vip_flag)
Table order_table(id, customer_id, status_code, cost_total, private_note)
Table order_item(id, order_id, sku, qty, price_snapshot)

POST /api/order_table
GET  /api/order_table/{id}
PUT  /api/order_table/{id}
DELETE /api/order_table/{id}

Requests and responses are raw JSON of OrderEntity,
including the customer object and OrderItemEntity list.
~~~

The team plans to migrate from this legacy schema to a new one; meanwhile, the mobile app needs to place orders, view orders, and request cancellations, without ever seeing `private_note`, another customer's internal details, or overriding `status_code`.

### 15.1. Learner tasks

1. **Identify at least five problems** in the current design and their impact: coupling, mass assignment, data permissions, lazy loading, and DELETE/PUT semantics.
2. **Draw a resource map** with URIs for order creation, reading, paginated listing, and cancellation requests. Explain why cancelling a paid order is not simply deleting a row.
3. **Design CreateOrderRequest** omitting prices, statuses, owner, and notes; specify at least four validation rules.
4. **Design OrderResponse** for mobile: ID, public status, line items, total and currency, timestamps, and links. List internal fields that must never serialize.
5. **Choose status codes** for successful creation, unauthorized access, missing order, disallowed cancellation state, stale-version edit, and retry with same idempotency key.
6. **Diagram the layers** controller → application → domain/repository → DB plus the return projection/DTO path; mark where validation, authorization, mapping, transactions, and error handling live.
7. **Write concise OpenAPI** for order creation POST and read-by-ID GET, including at least two error responses.
8. **Propose a migration plan** for renaming `order_table.customer_id` to `purchase_orders.buyer_account_id` while keeping `id`/`status`/`totalAmount` unchanged in the API.
9. **Create a test table** covering happy path, mass assignment, IDOR/BOLA, concurrency, idempotency, pagination, and DB schema changes.

### 15.2. Reference solution outline

**Sample resource map:**

~~~text
POST /v1/orders
  -> 201 Created
     Location: /v1/orders/{id}

GET /v1/orders/{id}
  -> 200 OrderResponse (if authorized)

GET /v1/orders?limit=20&cursor=...
  -> 200 list + nextCursor

POST /v1/orders/{id}/cancellations
  -> 201 if creating cancellation request resource synchronously
  -> or 202 if accepted for async cancellation per contract
~~~

For order creation, obtain caller identity from authentication rather than `ownerId` in JSON. The application service checks address ownership, stock/pricing, and valid status. Mappers output only public fields. If taxes or promotions apply, define calculation rules server-side without trusting client `cost_total`.

During DB migration, swap `OrderRepositoryAdapter` and projection queries while leaving controllers and OpenAPI intact. Run contract tests before/after, benchmark performance as line-item counts grow, and verify neither `private_note` nor account secrets leak after refactoring. If public semantics genuinely change, plan deliberate versioning or compatibility paths.

### 15.3. Discussion questions

**If an API only does simple CRUD, do we still need DTOs?** Separate DTOs remain a helpful boundary whenever entities have internal columns, differing permissions, or future schema changes. For tiny apps, simple projections work; the key is consciously deciding public fields and maintaining contract tests rather than serializing entities accidentally.

**If a DTO shares the exact same fields as an entity, did we fail?** No. Identical fields can match current requirements. What matters is controlling change: modifying the entity must not silently alter JSON, and requests must not assign unauthorized fields.

**If a table has `status_code`, must we expose the raw DB enum?** No. Map technical codes to public business statuses and manage enum evolution under the contract. Clients do not need internal operational codes or fraud flags.

**Does every transaction require its own microservice?** No. A well-layered monolith with stable API contracts often fits well. Split services only when domain boundaries, scaling needs, operational ownership, and trade-offs justify it.

## 16. Pre-release design checklist

### Resources and behavior

- [ ] URIs and methods express business concepts, not raw table/ORM method names.
- [ ] Every resource has clear identity, ownership, and lifecycle rules.
- [ ] Only meaningful HTTP methods are exposed; avoid forcing full CRUD on every table.
- [ ] Critical state transitions flow through guarded use cases.

### Representations and security

- [ ] Request DTOs include only fields callers are allowed to provide.
- [ ] Response DTOs/projections include only fields callers are permitted to view; never return JPA Entities directly.
- [ ] Structural validation and domain rules run; unknown fields follow an explicit policy.
- [ ] Object/tenant authorization runs on reads, writes, cancellations, and listings.
- [ ] Internal columns, PII, passwords, tokens, and stack traces never leak through serialization.

### HTTP contract and integration

- [ ] Statuses, `Location`, `ETag`/`If-Match` where needed, error schemas, and concurrency behavior are aligned.
- [ ] Idempotency guards retryable POSTs and single-effect business operations.
- [ ] Public pagination/filtering/sorting use allowlists, caps, and stable semantics.
- [ ] Caching, retention, and access rules match resource sensitivity.
- [ ] OpenAPI and response examples are tested against live runtime behavior.

### Internal evolvability

- [ ] Controllers do not depend directly on persistence entities or repositories.
- [ ] Mappers and query projections are deliberate, avoiding N+1 queries and unbounded payloads.
- [ ] Schema migrations avoid unexpected JSON breakage; before/after contract tests verify stability.
- [ ] Breaking changes follow compatibility or versioning plans with client impact tracking.

## 17. Summary

**REST API design starts from resources and user journeys, not from ORM classes or database tables.** Database schemas optimize storage; domain models guard business invariants; API contracts define capabilities and representations exposed to clients. All three concerns collaborate cleanly while preserving clear boundaries.

DTOs, mappers, and use cases are not bureaucratic boilerplate: they let the server govern what data it accepts, what it publishes, and which actions are valid. Combining HTTP semantics, OpenAPI, idempotency, authorization, pagination, concurrency controls, and contract testing lets an API evolve with product needs while DB schemas, JPA entities, and storage optimizations evolve independently.
