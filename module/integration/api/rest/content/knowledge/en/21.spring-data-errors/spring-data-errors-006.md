# Separating Structural Validation from Data-Access Validation

**POST /v1/orders** receives a cartId and a shippingAddressId. Spring can validate the JSON, UUID syntax, and note length, **but cannot yet know** who owns the cart, whether it is still open, whether the address is allowed, or whether stock is sufficient. Putting all checks into a DB-querying validator increases cost, risks leaking data, and still suffers from race conditions.

The **Spring Data and Errors** chapter of **INTEGRATION_API_REST** brings together HTTP, Java/Spring MVC, Spring Data/JPA, and consistent REST error handling.

## 1. Objectives and Layering Principles

Objectives:

1. Distinguish **structural validation** based on the request from **data-access validation** based on business state, permissions, or repositories.
2. Use **Jakarta Bean Validation** with **@Valid**, **@NotNull**, **@Size**, and **@Pattern** on DTOs; understand boundaries with JSON deserialization and method validation.
3. Place **data-access/business validation** inside services or domain workflows with transactions and permission-scoped queries.
4. Choose HTTP **400, 401, 403, 404, 409, 412, 422, 503** by cause; use **Problem Details (RFC 9457)** without leaking data.
5. Prevent races using unique constraints, conditional updates, and optimistic locking instead of **SELECT-to-check followed by unconditional INSERT/UPDATE**.
6. Test DB-free structural validation separately from DB/concurrency/security validation.

**Principle:** syntax/data types belong to DTO/MVC; constraints depending on **permissions, resources, state, or concurrent writes** belong to service/database.

~~~mermaid
flowchart LR
    C["HTTP Client"] --> S["Security filters: authentication"]
    S --> M["Spring MVC: JSON parse + @Valid DTO"]
    M --> V["Service: permissions, state, business constraints"]
    V --> D[("DB: locks, unique constraints, conditional update")]
    D --> R["HTTP response / Problem Details"]
    M -. "400" .-> R
    V -. "404 / 409 / 422" .-> R
~~~

**Security filters** usually run before MVC and can return 401/403 before the DTO is validated.

## 2. Validation Classification Table

| Question | Example | Appropriate Check Location | Needs DB? |
|---|---|---|---|
| Is JSON parseable? | Missing brace, malformed UUID | Jackson / HTTP message conversion | No |
| Missing required field? | cartId = null | **@NotNull** on request DTO | No |
| String within bounds? | note is 300 characters | **@Size(max = 200)** | No |
| Valid format? | currency = "XYZ?" | DTO validator if purely syntax/enum | No |
| Valid relationship between two fields? | startDate after endDate | Pure-data custom validator or service | Not necessarily |
| Does Cart exist? | cartId absent from DB | Repository via service | Yes |
| Does Cart belong to user/tenant? | ID from another account | **Authorization + scoped lookup** | Yes |
| Is Cart still OPEN? | Already paid | Service/domain state machine | Yes |
| Can address be used for this order? | Address has different owner or unsupported region | Scoped lookup + business policy | Yes |
| Sufficient stock at commit time? | Two buyers buy the last item simultaneously | **Conditional update/transaction** | Yes, must be atomic |
| Order already created with idempotency key? | Client retries POST after timeout | Unique constraint + stored operation result | Yes |

A rule between two fields like **startDate ≤ endDate** can use a pure-data class-level validator. If it depends on prices, permissions, or schedules in the DB, use the service.

### 2.1. Why Not Put DB Existence Checks in Annotations?

Example to avoid as a default:

~~~java
// Anti-pattern example: validator has to query DB to validate DTO.
@CartExists
private UUID cartId;
~~~

A **ConstraintValidator** can invoke a repository, yet doing so creates risks:

- Querying the DB before the workflow determines permissions/transactions risks leaking another user's IDs.
- Hard to coordinate cart, address, and inventory within one transaction; prone to N+1 queries.
- Checking at T1 **does not stop** the resource from changing at T2.
- DTO unit tests end up mocking repositories.

A DB-querying validator should only be a **deliberate exception with clear security/transaction design**, never proof that data remains valid at commit time.

## 3. Structural Layer: JSON, Types, and Jakarta Bean Validation

### 3.1. DTOs Only Describe the Input Contract

Example with Java 17, Spring Boot 3, and **spring-boot-starter-validation**:

~~~java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.UUID;

public record CreateOrderRequest(
        @NotNull UUID cartId,
        @NotNull UUID shippingAddressId,
        @Size(max = 200) String note
) {}
~~~

DTO rules:

- Missing **cartId/shippingAddressId** becomes null and is rejected by **@NotNull**.
- Malformed UUID is rejected by **Jackson** before @Valid.
- **note** allows null, up to 200 characters.
- DTO **does not check whether the cart exists**.

**@NotBlank** differs from @NotNull/@NotEmpty; nested JSON needs **@Valid** cascading when applicable.

### 3.2. Controller Runs Validation Before Workflow

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/orders")
public class OrderController {
    private final OrderService service;
    private final ActorResolver actors;

    public OrderController(OrderService service, ActorResolver actors) {
        this.service = service;
        this.actors = actors;
    }

    @PostMapping
    public ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request,
            Authentication authentication) {
        Actor actor = actors.fromTrustedAuthentication(authentication);
        OrderView created = service.create(actor, request);
        URI location = URI.create("/v1/orders/" + created.id());
        return ResponseEntity.created(location)
                .cacheControl(CacheControl.noStore())
                .body(created);
    }
}
~~~

**@Valid** runs after Jackson; if input is invalid, the service is never called. **201 + Location** must point to an actual resource.

**Relative Location** is valid; if an absolute URI is needed, use a trusted public origin rather than an arbitrary Host header.

### 3.3. Distinguishing Deserialization Errors from Constraint Errors

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{"cartId":"not-a-uuid","shippingAddressId":"d5c8a4d8-84b9-4c6d-8cb1-aef95085ef4e"}
~~~

This is a JSON type conversion error, typically **400** via **HttpMessageNotReadableException**, before touching any DB.

With properly typed JSON missing cartId:

~~~json
{"shippingAddressId":"d5c8a4d8-84b9-4c6d-8cb1-aef95085ef4e"}
~~~

**@NotNull** typically causes **MethodArgumentNotValidException**, also mapped to 400; the handler should classify these two error sources without reflecting the raw request.

### 3.4. Validation Has Scope and Limits

Annotations do not block oversized bodies, deeply nested JSON, or rate abuse; apply gateway/server limits.

**@RequestParam/@PathVariable** have their own conversion/method validation; test type mismatches and **HandlerMethodValidationException** (version-dependent) rather than assuming MethodArgumentNotValidException.

## 4. Data-Access Layer: Permissions, Existence, and State

Suppose **cartId** is a valid UUID. A client can send any UUID, including someone else's cart ID. If you simply call:

~~~java
cartRepository.findById(request.cartId());
~~~

and return different error details for “exists but belongs to another user” versus “does not exist,” the API may suffer from **IDOR/BOLA** or leak resource existence.

A better design queries within the **authenticated caller's scope**:

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.data.repository.Repository;

interface CartRepository extends Repository<Cart, UUID> {
    Optional<Cart> findByIdAndTenantIdAndOwnerId(
            UUID id, UUID tenantId, UUID ownerId);
}

interface AddressRepository extends Repository<Address, UUID> {
    Optional<Address> findByIdAndTenantIdAndOwnerId(
            UUID id, UUID tenantId, UUID ownerId);
}
~~~

**Actor** comes from trusted authentication, not JSON. Spring Data can use derived queries; raw SQL needs equivalent scoping.

### 4.1. Return 404 or 403?

A non-existent or hidden resource may return **404**; **403** when lack of permission can be disclosed; **401** when unauthenticated, usually from Spring Security.

A syntactically valid UUID whose cart does not exist **is not a 400 structural error**. Never reveal another owner in the error message.

### 4.2. Data State Is a Workflow Rule

A cart that exists and belongs to the user can still be **CHECKED_OUT** or **CANCELLED**. Creating an order may require the cart to be **OPEN** and have items. That is a check **based on current state**, not something to enforce with @NotNull or @Pattern.

For an already-checked-out cart, **409 Conflict** clearly expresses a conflict with current state. For an address outside the supported delivery area despite having the right owner, an API may pick **422 Unprocessable Content** if that is a payload semantic rule, or another published business error code. No single status mapping fits every domain.

### 4.3. Distinguishing Read Checks from Write Conditions

Suppose two requests both read **stock=1** and both proceed to create an order. If you only write:

~~~text
if (stock.available >= 1) {
    stock.available -= 1;
    save(stock);
}
~~~

in transactions without proper protection, you can still **oversell**. Pre-checking is only a **preflight** and cannot replace an atomic update at the write site.

## 5. Service and Transaction: Checking Within Visible Data

The controller handles HTTP/DTOs; **OrderService** orchestrates business logic and repositories.

### 5.1. Contract Between Service and Repository

~~~java
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.security.core.Authentication;

record Actor(UUID tenantId, UUID userId) {}

interface ActorResolver {
    Actor fromTrustedAuthentication(Authentication authentication);
}

record OrderView(UUID id, String status) {}
record CartLine(UUID productId, long quantity) {}
record CartSnapshot(UUID id, String status, List<CartLine> lines) {}

interface CartStore {
    Optional<CartSnapshot> findVisible(
            UUID tenant, UUID owner, UUID cartId);
    // Conditional DB update, returning the number of affected rows.
    int claimOpen(UUID tenant, UUID owner, UUID cartId);
}

interface AddressStore {
    boolean existsForOwner(UUID tenant, UUID owner, UUID addressId);
}

interface InventoryStore {
    // Deduct stock if sufficient; 1 = success, 0 = insufficient/invalid.
    int reserveIfAvailable(UUID tenant, UUID productId, long quantity);
}

interface OrderStore {
    UUID insert(UUID tenant, UUID owner, UUID addressId, UUID cartId);
}

interface OutboxStore {
    void appendOrderCreated(UUID orderId);
}
~~~

These interfaces need real implementations, entities/mappings, and transactions. **CartSnapshot** must remain consistent during checkout.

### 5.2. Service Performing Data Checks and Creating the Order

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final CartStore carts;
    private final AddressStore addresses;
    private final InventoryStore inventory;
    private final OrderStore orders;
    private final OutboxStore outbox;

    public OrderService(CartStore carts, AddressStore addresses,
            InventoryStore inventory, OrderStore orders,
            OutboxStore outbox) {
        this.carts = carts;
        this.addresses = addresses;
        this.inventory = inventory;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public OrderView create(Actor actor, CreateOrderRequest request) {
        CartSnapshot cart = carts.findVisible(
                actor.tenantId(), actor.userId(), request.cartId())
                .orElseThrow(() ->
                    new ResourceNotFoundException("CART_NOT_FOUND"));

        if (!addresses.existsForOwner(
                actor.tenantId(), actor.userId(),
                request.shippingAddressId())) {
            throw new ResourceNotFoundException("ADDRESS_NOT_FOUND");
        }
        if (!"OPEN".equals(cart.status()) || cart.lines().isEmpty()) {
            throw new DomainConflictException("CART_NOT_OPEN");
        }

        // Database atomically decides which request wins.
        int claimed = carts.claimOpen(
                actor.tenantId(), actor.userId(), request.cartId());
        if (claimed != 1) {
            throw new DomainConflictException("CART_CHANGED");
        }

        for (CartLine line : cart.lines()) {
            if (inventory.reserveIfAvailable(
                    actor.tenantId(), line.productId(),
                    line.quantity()) != 1) {
                throw new DomainConflictException("OUT_OF_STOCK");
            }
        }

        UUID id = orders.insert(
                actor.tenantId(), actor.userId(),
                request.shippingAddressId(), request.cartId());
        outbox.appendOrderCreated(id);
        return new OrderView(id, "CREATED");
    }
}

class ResourceNotFoundException extends RuntimeException {
    ResourceNotFoundException(String code) { super(code); }
}

class DomainConflictException extends RuntimeException {
    DomainConflictException(String code) { super(code); }
}
~~~

Key points:

- The service receives **Actor from trusted security context**, not an owner declared by the client.
- Looks up the cart and address within the **tenant/owner scope**, avoiding leaking out-of-scope resources.
- **claimOpen** must be a conditional DB update; if two requests compete for the same cart, only one succeeds.
- **reserveIfAvailable** must also be atomic; a SELECT seeing sufficient stock does not guarantee it remains sufficient at UPDATE time.
- Order creation, stock deduction, marking the cart, and writing outbox must share **one DB transaction** when using the same datasource. Mid-flight failure must roll everything back.
- Outbox writes an **event record** inside the transaction; a separate worker publishes messages to the broker. Never call email/PSP directly assuming a DB rollback will undo external side effects.

This code is illustrative and not standalone runnable. Cart-line modification APIs must follow the same locking/status rules, or checkout must read lines after claiming under appropriate isolation.

### 5.3. Conditional Update Is Stronger Than Check-Then-Act

PostgreSQL example for claiming a cart:

~~~sql
UPDATE carts
   SET status = 'CHECKING_OUT', updated_at = now()
 WHERE cart_id = :cart_id
   AND tenant_id = :tenant_id
   AND owner_id = :owner_id
   AND status = 'OPEN';
~~~

For stock:

~~~sql
UPDATE inventory
   SET available = available - :quantity
 WHERE tenant_id = :tenant_id
   AND product_id = :product_id
   AND available >= :quantity
   AND :quantity > 0;
~~~

After each UPDATE, check **affected rows = 1**. These statements must be implemented with repository/SQL suitable for your database and transaction isolation. If cart lines can be mutated concurrently, cart-editing flows must coordinate locks/statuses so items cannot be added after checkout begins.

**Unique constraints/FKs** protect data under races; e.g., each cart checks out at most once. Translate constraint errors per operation without returning SQL/stack traces.

### 5.4. Data Checks Are Not Immutable Snapshots

**@Transactional** does not lock every SELECT or span brokers/ERPs. Protect specific invariants with:

- **Constraints/conditional updates:** quotas, uniqueness, stock quantities.
- **Optimistic locking @Version:** resource updates only when version matches; clients can use **If-Match** over HTTP.
- **Appropriate row locks:** when business rules require isolating cart line edits and checkout.
- **Idempotency records:** POST retries after timeouts do not create extra logical orders.
- **Transactional outbox:** post-commit side effects can be replayed with consumer deduplication.

Checking and writing form **one workflow**, not two uncoupled steps.

## 6. Designing HTTP Statuses by Error Source

Distinguish a **bad request** from an **unauthorized resource**, **changed state**, and **temporarily unavailable system**.

| Error Source | Typical Status | Application Code | Client Action |
|---|---|---|---|
| Malformed JSON/wrong UUID type | **400 Bad Request** | INVALID_JSON | Fix request |
| @NotNull/@Size/@Pattern failure | **400** (or 422 if contract chooses it for validation semantics) | INVALID_REQUEST | Fix field |
| Missing valid authentication | **401 Unauthorized** | AUTH_REQUIRED | Re-authenticate |
| Authenticated but lacks operation permission | **403 Forbidden** | FORBIDDEN | Do not auto-retry |
| Cart/address not found in scope | **404 Not Found** | RESOURCE_NOT_FOUND | Check resource/path |
| Cart already CHECKED_OUT or insufficient stock at write time | **409 Conflict** | CART_CHANGED / OUT_OF_STOCK | Re-read state, make new decision |
| Syntactically valid payload unprocessable in domain | **422 Unprocessable Content** (when chosen by contract) | UNSUPPORTED_SHIPPING_REGION | Supply valid data |
| Stale If-Match no longer matches | **412 Precondition Failed** | VERSION_CONFLICT | GET new version, resolve conflict |
| Required If-Match omitted | **428 Precondition Required** | PRECONDITION_REQUIRED | Send condition after reading resource |
| Repository/DB unavailable | **503 Service Unavailable** when transient | DEPENDENCY_UNAVAILABLE | Bounded retry/backoff |
| Unexpected code bug | **500 Internal Server Error** | INTERNAL_ERROR | Report, investigate via trace ID |

**Not every data validation error is 409**: an out-of-scope address can be 404, an unsupported shipping region can be 422, and a closed cart is typically 409.

### 6.1. Do Not Turn Infrastructure Errors into User Errors

A database timeout is not 400/404. Use 503 for transient outages or 500 where appropriate; do not catch every **DataAccessException** and blame the client.

### 6.2. Do Not Blindly Retry Write Requests After 503/504

A gateway 504 can arrive **after commit**. Retrying POST requires an **Idempotency-Key** with scope/fingerprint or an operation ID for reconciliation; otherwise duplicate orders may be created.

### 6.3. 412/428 Differ from 409

**If-Match** is an HTTP precondition: an outdated ETag is typically reported as **412**; omitting a required precondition can be **428**. **409** covers business state conflicts not necessarily tied to HTTP preconditions. Never automatically retry 412 by dropping If-Match, as doing so can overwrite someone else's update.

## 7. Spring @RestControllerAdvice and Problem Details

**RFC 9457 Problem Details** provides standard fields **type, title, status, detail, instance** and allows extensions such as application error codes. Spring Framework 6 includes **ProblemDetail** and **ResponseEntityExceptionHandler** to handle MVC HTTP errors. Provide **stable statuses/domain codes** to clients; avoid exposing rejected values, SQL, stack traces, or table names.

Example validation response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "detail": "Request fields failed validation.",
  "code": "INVALID_REQUEST",
  "errors": [
    {"field": "cartId", "message": "must not be null"}
  ]
}
~~~

Example when service finds cart is no longer OPEN:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Order cannot be created",
  "status": 409,
  "detail": "Refresh the cart and review its state.",
  "code": "CART_CHANGED"
}
~~~

### 7.1. Dedicated Handlers for Request and Domain Errors

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@RestControllerAdvice
class ApiErrors extends ResponseEntityExceptionHandler {
    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {
        ProblemDetail p = problem(HttpStatus.BAD_REQUEST,
                "invalid-request", "Invalid request",
                "Request fields failed validation.", "INVALID_REQUEST");

        List<Map<String, String>> errors = ex.getBindingResult()
                .getFieldErrors().stream()
                .map(field -> Map.of(
                        "field", field.getField(),
                        "message", field.getDefaultMessage() == null
                                ? "invalid" : field.getDefaultMessage()))
                .toList();
        p.setProperty("errors", errors);
        return handleExceptionInternal(ex, p, headers,
                HttpStatus.BAD_REQUEST, request);
    }

    @Override
    protected ResponseEntity<Object> handleHttpMessageNotReadable(
            HttpMessageNotReadableException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {
        ProblemDetail p = problem(HttpStatus.BAD_REQUEST,
                "invalid-json", "Malformed request",
                "JSON cannot be parsed or converted.", "INVALID_JSON");
        return handleExceptionInternal(ex, p, headers,
                HttpStatus.BAD_REQUEST, request);
    }

    @ExceptionHandler(ResourceNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound(
            ResourceNotFoundException ex) {
        ProblemDetail p = problem(HttpStatus.NOT_FOUND,
                "resource-not-found", "Resource not found",
                "Resource is unavailable.", "RESOURCE_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(p);
    }

    @ExceptionHandler(DomainConflictException.class)
    ResponseEntity<ProblemDetail> conflict(
            DomainConflictException ex) {
        ProblemDetail p = problem(HttpStatus.CONFLICT,
                "order-conflict", "Order cannot be created",
                "Refresh the cart and review its state.",
                ex.getMessage());
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(p);
    }

    private static ProblemDetail problem(
            HttpStatus status, String slug, String title,
            String detail, String code) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(status, detail);
        p.setType(URI.create("https://api.example.test/problems/" + slug));
        p.setTitle(title);
        p.setProperty("code", code);
        return p;
    }
}
~~~

**Implementation notes:**

- `errors` and `code` are extensions, not required RFC 9457 members. Filter **messages** against a safe allowlist so custom constraint messages cannot inject sensitive values.
- In this example, `ex.getMessage()` on **DomainConflictException** holds only **service-controlled error codes** like CART_CHANGED/OUT_OF_STOCK. Never reuse this pattern for exceptions whose messages contain SQL or internal details.
- **handleExceptionInternal** must be configured with general no-store headers for errors containing user data if required by contract; the snippet explicitly illustrates no-store on the two domain errors rather than every MVC branch.
- **401/403** typically come from Spring Security authentication/authorization handlers **before the controller**; do not expect @RestControllerAdvice to catch every SecurityException.
- Never catch all RuntimeExceptions assuming everything is 400. Unexpected errors need safe logging/tracing and an appropriate 500 code.

### 7.2. Selectively Translating Database Errors into Domain Errors

Consider a unique constraint violation on an **idempotency key** during two concurrent POSTs. When the backend **knows the exact constraint** and operation, it can reload the stored result or return 409 per contract. However, **DataIntegrityViolationException** can stem from unique, FK, null, other constraints, or mapping bugs: **do not map all of them to 409** and never return constraint names/SQL to clients.

For **OptimisticLockingFailureException**, the service must know which version is being protected and translate to 409 or **412 if If-Match failed** per contract. Some DB errors mark the current transaction rollback-only; do not try to keep writing in the same transaction after catching the exception.

## 8. Testing Along Exact Boundaries

| Test | How to Run | What Must Be Proven |
|---|---|---|
| Invalid JSON/UUID syntax | Send unparseable body | 400, OrderService is not invoked |
| Missing cartId / note too long | MockMvc sends DTO violating @Valid | 400 + safe field error |
| Cart missing in scope | Service with repository fixture | 404, no stock reserved |
| Cart belongs to another tenant | Two principals try the same UUID | Cart not leaked, no order created |
| Cart already CHECKED_OUT | Valid DTO with closed cart | 409, transaction creates no order |
| Two requests check out together | Concurrent POSTs on one cart | At most one claim succeeds |
| Stock has only one left | Two carts compete for last item | No negative stock; one transaction rolls back |
| DB outage | Repository throws connection error | Appropriate 5xx/503, no fake 400 |
| POST commits then response drops | Fault injection after commit | Reconciliation/idempotency avoids duplicate order |

MockMvc example for the **structural layer** (requires Spring context, security principal, and service fixture):

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderValidationTest {
    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(authorities = "orders:write")
    void missingCartIdReturns400() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"shippingAddressId":
                      "d5c8a4d8-84b9-4c6d-8cb1-aef95085ef4e"}
                    """))
           .andExpect(status().isBadRequest())
           .andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
    }
}
~~~

**This test does not prove concurrency safety or authorization by itself.** Verify MockMvc runs through properly configured security filters (CSRF if using cookies/sessions), while DB integration tests use real transactions and barriers to synchronize two requests. Service-layer tests can use fake repositories to check control flow, but invariants like **no overselling/unique constraints** must be verified against a real database.

## 9. Exercise: Which Boundary Handles It?

A client creates an order with a valid cartId, an address from another tenant, and a 300-character note. One second later, the cart is paid by another request; simultaneously, two buyers purchase the last item.

**Requirements:** (1) classify structural vs data-access errors; (2) pick statuses for long note, out-of-scope address, closed cart, out-of-stock; (3) write a DTO using Jakarta Validation; (4) propose tenant-scoped repository queries; (5) write an UPDATE condition keeping stock non-negative; (6) list three security/race tests.

**Hints:** @Size rejects the note before the service (**400**); an out-of-scope address can be hidden with **404**; closed cart and out-of-stock at commit time are typically **409**. All authorization checks use the tenant from authentication; conditional UPDATEs on stock and cart must execute inside a transaction. Two concurrent requests must produce results matching available stock without relying on SELECT preflights.

## 10. Checklist and References

- [ ] DTO uses @Valid for structure without arbitrarily calling repositories from validators.
- [ ] Existence/permissions/state are checked in the service with scoped lookups.
- [ ] Races are prevented at the database via transactions, constraints, and conditional updates.
- [ ] HTTP errors are clearly categorized; Problem Details hides internal details.
- [ ] Tests distinguish pre-service errors from DB-backed, concurrent-write, and cross-tenant errors.

References: **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **Spring MVC Validation**, https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-validation.html; **Spring Data JPA Repositories**, https://docs.spring.io/spring-data/jpa/reference/repositories.html; **Spring Transaction Management**, https://docs.spring.io/spring-framework/reference/data-access/transaction.html.

**Conclusion:** **Structural validation** decides whether a request matches the input format/data contract; **data-access validation** decides whether it is valid against actual permissions and state. Spring @Valid and repositories serve **two distinct responsibilities**. End-to-end correctness also requires **transactions, atomic write conditions, cause-accurate HTTP errors, and concurrency tests**.
