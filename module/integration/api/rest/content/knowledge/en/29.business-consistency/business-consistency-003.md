# Atomicity for a Single Resource or a Batch Operation

> **Module:** `INTEGRATION_API_REST` — **Business Consistency** chapter. This lesson clarifies *atomicity* in REST APIs: updating a single resource with multiple fields, updating multiple items in a batch, database transaction boundaries, version control, and idempotency. Examples use HTTP, Java 17, Spring Boot 3 / Spring MVC, Spring Data JPA, security, OpenAPI, and testing.

## 1. Problem: A Single Request Is Not Necessarily an Atomic Transaction

Suppose a user requests two changes to order `ord_42`: modifying the shipping address and changing the quantity. If the system updates the address, then discovers the quantity exceeds available stock and returns an error **while keeping the new address**, the order ends up half-old, half-new. In another scenario, a client reserves stock for three SKUs:

~~~http
POST /v1/inventory-reservations/batches HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 920bfec1-b36f-4d45-b00c-c92715f7f733
Accept: application/json

{
  "items": [
    {"sku": "SKU-A", "quantity": 2},
    {"sku": "SKU-B", "quantity": 1},
    {"sku": "SKU-C", "quantity": 5}
  ]
}
~~~

`SKU-C` only has three units left. Should the API reserve `SKU-A` and `SKU-B` and report an error on `SKU-C`, or reject **the entire batch**? The answer is a **business contract decision**, not something a framework decides automatically.

In this lesson, we adopt two illustrative contracts:

- **Single-resource update:** all fields change together; if any invariant or condition fails, no field is committed.
- **Atomic batch:** all items are applied together in **one database transaction**, or none are applied. Partial success is never reported as if the batch committed.

**Objective:** distinguish all-or-nothing from best-effort, design HTTP status codes and payloads, guard against lost updates, scope `@Transactional` properly, handle retries/side effects, and test rollbacks and per-item authorization.

## 2. What Does Atomicity Actually Guarantee?

*Atomicity* is the **all-or-nothing property of changes within a single commit unit**. It does not mean a request executes only one SQL statement, nor that the entire system observes the change simultaneously, and **it does not mean external services roll back too**.

~~~mermaid
flowchart TD
    A["HTTP PATCH or POST batch"] --> B["Authenticate + authorize per item"]
    B --> C["Parse, validate, check invariants"]
    C --> D["DB transaction: read/lock, write multiple rows"]
    D --> E{"All conditions and commit succeeded?"}
    E -- "Yes" --> F["Commit + HTTP 2xx"]
    E -- "No" --> G["Rollback + appropriate HTTP 4xx/5xx"]
    F --> H["Outbox worker emits event post-commit"]
    G -. "No success event emitted" .-> H
~~~

### 2.1. Four Concepts Easily Conflated

| Concept | Question | Key Point |
|---|---|---|
| **Atomicity** | Can only part of a transaction's writes commit? | No: all commit or all roll back |
| **Consistency** | Which invariants must hold after commit? | E.g., non-negative inventory, valid tenant, valid totals |
| **Isolation** | How do concurrent transactions interact? | Requires locking/versioning to avoid lost updates and write skew |
| **Durability** | After commit, are changes durably stored? | Depends on the DB/storage and configuration |

An atomic transaction can still produce invalid business state if invariant checks are incomplete or isolation is inadequate. For instance, two transactions both read `stock=5`, each reserves 4 and writes `stock=1`; without locking or compare-and-swap, both reservations may be recorded even though actual stock only covers one.

### 2.2. Commit Scope Must Be Stated Accurately

Within one relational DB, Spring `@Transactional` can wrap operations using **the same transaction manager / datasource**. However, if the transaction also calls a payment gateway, sends email, writes to S3, publishes to Kafka, or makes RPC calls to another service, a DB rollback **does not automatically undo** those external side effects.

Never document "atomic across all microservices" simply because an endpoint uses `@Transactional`. When resources live across **multiple independent DBs/services**, use workflows/compensation (Sagas), idempotency, transactional outboxes, or an explicit distributed protocol; that provides **eventual consistency**, not single-DB transaction semantics.

## 3. Atomicity When Updating **a Single Resource**

HTTP APIs for a single resource typically accept `PUT` or `PATCH`:

- `PUT /v1/orders/ord_42` carries replacement semantics per contract. If the client sends only a subset of fields, explicitly define whether full replacement applies; do not label every partial update as `PUT`.
- `PATCH /v1/orders/ord_42` describes a set of changes; per RFC 5789, the server **MUST apply the entire set of changes atomically**. If the full patch cannot be applied, never expose a half-patched representation.
- `POST` for a business command (such as `/v1/orders/ord_42/cancellations`) also needs clear invariants and transaction boundaries, even though `POST` is not inherently idempotent.

### 3.1. A PATCH with Multiple Changes Where One Is Invalid

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "ord_42-v7"

{
  "deliveryNote": "Deliver to side gate",
  "shippingAddressId": "addr_other_tenant"
}
~~~

Suppose the caller owns the order, **but does not own the new address**. The server must:

1. Authenticate and verify the caller is permitted to update `ord_42`.
2. Validate all fields and verify `shippingAddressId` ownership by tenant/owner, **before or inside the transaction**.
3. Verify the `If-Match` ETag and ensure the current order state still permits edits.
4. Commit only when **all conditions** pass; if the address is invalid, `deliveryNote` must **remain unchanged** as well.

Do not call `BeanUtils.copyProperties(request, entity)` and validate the address afterward, especially when the persistence session may auto-flush. With JSON Patch (`application/json-patch+json`), multiple `add/remove/replace/test/move/copy` operations belong to the **same patch document** and must be applied atomically; if a `test` operation fails, prior modifications must not persist.

### 3.2. Lost Updates and HTTP Conditional Requests

Two clients both read ETag `"ord_42-v7"`. Client A updates the address and commits version v8. Client B still uses ETag v7 to change the delivery note:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
If-Match: "ord_42-v7"
Content-Type: application/merge-patch+json

{"deliveryNote":"After 6 PM"}
~~~

Since the resource is already at v8, return:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/stale-order",
  "title": "Resource version changed",
  "status": 412,
  "code": "STALE_VERSION",
  "detail": "Reload the order before updating."
}
~~~

`If-Match` uses **strong comparison**: weak ETags (`W/"..."`) do not satisfy strong matching for writes. If the API requires preconditions and the header is omitted, return **428 Precondition Required**. ETag verification must pair with DB concurrency control (`@Version`/atomic compare-and-swap/row locks) to prevent races between checking and writing. Never treat `ETag` as an authorization token; every update must still validate owner, tenant, and scope.

### 3.3. Transaction ≠ Safe Retry

If the server commits and the response is lost, the client sees a timeout even though the DB updated. Safe `POST` replay requires a server-handled **Idempotency-Key** or an inherently idempotent URI/command; for `PATCH`, clients can re-read the resource and ETag to reconcile. Rollback on pre-commit exceptions says nothing about post-commit timeouts.

## 4. Batches: All-or-Nothing or Per-Item Results?

A batch of N operations has at least two valid models, **but clients must never have to guess which applies**:

| Property | **Atomic Batch** | **Best-Effort / Partial Batch** |
|---|---|---|
| Failure at item N | **No items are committed** | Other items may have committed |
| DB transaction | Typically **one transaction** covering the entire batch | Independent transaction per item or small chunk |
| Success response | 200/201 per contract, all items succeeded | 200 with per-item results; occasionally 207 if explicitly defined |
| Error response | One batch-wide error + sanitized offending item indices/codes | List of per-item success/failure entries |
| Duration & locks | Scales with batch size; needs caps and lock ordering | Scales more easily; requires partial-success handling |
| Retry | Replay **same batch ID/key** when idempotent | Retry failed items individually by ID/key |
| Best suited for | Updates requiring all-or-nothing in a single DB | Independent imports, notifications, large jobs |

**`207 Multi-Status` is not a universal "partial transaction" signal.** It comes from WebDAV; non-WebDAV APIs should only use it with an explicit contract for parsing bodies, clients, and tooling. Many JSON batch APIs choose **200** with a `results` array containing per-item statuses. Conversely, if the contract is atomic, never return `207` with mixed 200s and 409s implying a partial commit.

### 4.1. URI and Request for an Atomic Batch

~~~http
POST /v1/inventory-reservations/batches HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: 920bfec1-b36f-4d45-b00c-c92715f7f733
Content-Type: application/json
Accept: application/json

{
  "items": [
    {"sku":"SKU-A","quantity":2},
    {"sku":"SKU-B","quantity":1},
    {"sku":"SKU-C","quantity":5}
  ]
}
~~~

This endpoint is **always atomic**, so the request carries no `atomic` flag. If another endpoint supports both `atomic=true` and `atomic=false`, define separate status, body, and retry contracts for **each mode**, ensuring partial successes are never presented as all-or-nothing.

Full batch success:

~~~http
HTTP/1.1 201 Created
Location: /v1/inventory-reservations/batches/batch_451
Content-Type: application/json

{
  "batchId": "batch_451",
  "status": "COMMITTED",
  "reservations": [
    {"sku":"SKU-A","reservationId":"res_1","quantity":2},
    {"sku":"SKU-B","reservationId":"res_2","quantity":1},
    {"sku":"SKU-C","reservationId":"res_3","quantity":5}
  ]
}
~~~

If SKU-C lacks stock, neither SKU-A nor SKU-B commits:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Cannot reserve entire batch",
  "status": 409,
  "code": "BATCH_REJECTED",
  "detail": "Unable to reserve inventory for the entire request.",
  "failedItems": [{"index":2,"code":"INSUFFICIENT_STOCK"}]
}
~~~

`failedItems` is an API-defined extension member, not a standard required field of RFC 9457. `index` is 0-based matching the input array order; avoid returning actual stock levels, foreign tenant IDs, or sensitive reasons. The client knows **zero reservations** were created—not "2 out of 3 succeeded."

### 4.2. Non-Atomic Batches Need a Different Contract

If the actual requirement is "process each import row independently," expose `POST /v1/import-jobs` returning **202 Accepted**, let clients track `GET /v1/import-jobs/{id}`, and once complete, present per-item success/failure in the result resource. Atomicity in that case is **per item**, not across the whole job.

Example partial-batch payload (for an API using that contract):

~~~json
{
  "mode": "BEST_EFFORT",
  "results": [
    {"index":0,"status":201,"id":"res_1"},
    {"index":1,"status":201,"id":"res_2"},
    {"index":2,"status":409,"code":"INSUFFICIENT_STOCK"}
  ]
}
~~~

Do not return an ambiguous `500` for a batch that committed several items when clients need reconciliation. Assign an **operation ID**, clear states, and item/batch-level idempotency to avoid re-applying already succeeded items after a lost response.

## 5. Batch Limits and Validating **Every Item**

An atomic batch is not a license to submit tens of thousands of operations in a single transaction. Large batches hold locks too long, consume RAM, raise deadlock probabilities, and complicate retries.

**Minimum policies to enforce:**

1. Cap **item count** (e.g., 1–50 depending on workload), **byte size**, distinct SKU count, reservation count, and total quantity.
2. Authenticate and authorize **every SKU/resource**, not just `hasAuthority("inventory.reserve")` on the controller.
3. Reject undefined duplicate items; if duplicate SKUs are merged, document summation and overflow behavior.
4. Validate shapes, types, positive quantities, SKU format, and cross-item invariants before mutating state.
5. Inside the transaction, read current state and apply required locks or compare-and-swap; do not rely solely on prior preflight reads.
6. Enforce **timeouts** and per-tenant concurrency quotas so slow batches do not exhaust DB connections.

For example, `items=[{"sku":"A","quantity":2},{"sku":"A","quantity":3}]`: if a loop deducts stock twice while the response records only one reservation, state easily diverges. Either **reject duplicates** with `400` or **normalize per contract** and validate the combined sum. Guard against integer overflow when summing quantities and enforce total caps.

### 5.1. Per-Item Authorization and BOLA Prevention

Every item must belong to the tenant authorized by the validated access token. Never read `tenantId` from the request body and trust it blindly; use verified `tenant_id`/membership or server-resolved identity. Repository queries must filter by tenant directly, followed by resource- and action-level policy checks.

If even one item belongs to another tenant, the entire atomic batch must be **rejected and rolled back**. Return **404** for hidden resources to avoid leaking existence, or **403** if permissions are explicitly exposed by policy. Never include foreign tenant names or stock balances inside `failedItems`.

### 5.2. Pre-Transaction Validation Alone Is Insufficient

Checking `stock=5` on request arrival does not guarantee stock remains 5 at write time. Two concurrent batches can both pass preflight validation. Determining **sufficient stock** must be coupled with synchronization **inside the transaction**: row locks, optimistic versioning with bounded full-transaction retries, or an atomic SQL conditional update `WHERE available >= quantity` checking the affected row count.

To minimize lock hold times: validate parsing/schema, general auth, quotas, item counts, and duplicates **before opening the transaction**; re-verify **resource ownership, current stock, and invariants** when executing writes.

## 6. Transaction Boundaries and "Fake Atomicity"

Some code looks atomic but does not guarantee all-or-nothing behavior:

~~~java
for (ReservationItem item : request.items()) {
    try {
        reservationRepository.save(makeReservation(item));
    } catch (Exception ex) {
        // Log error and continue => no longer an atomic batch.
    }
}
~~~

If each `save` runs via a service with an independent transaction, earlier items may have committed before a later item fails. If `@Transactional` is on the method, yet **an exception is caught/swallowed** and the method returns normally, the transaction may commit partial changes (or be marked rollback-only and throw at commit), depending on exception type and propagation.

Other design flaws:

- Calling a `@Transactional` method **from the same object** (self-invocation) under standard Spring AOP proxies can bypass the proxy so the annotation does not take effect.
- Treating `@Transactional(readOnly=true)` as proof of zero side effects; it is mainly a hint/implementation setting, not authorization enforcement.
- Using `REQUIRES_NEW` per item inside a batch loop: each item commits independently, breaking all-or-nothing unless the contract calls for partial commits.
- Writing to DB A and DB B under one local transaction manager and claiming "atomic across DBs."
- Sending messages or emails **before commit**: if the transaction rolls back, external side effects have already occurred.

Place transactions at the **application service boundary** invoked from the controller through a Spring-managed bean; all DB writes must share the same transaction manager and connection context. By default, Spring rolls back on `RuntimeException` and `Error`, not checked exceptions unless configured (`rollbackFor`). Failures at flush or commit must be treated as transaction failures even if preceding Java code completed.

## 7. Java/Spring: Transactional Single-Resource Update with ETag

Example using Spring Boot 3.x, Java 17, Spring Security 6, and JPA. `PUT /v1/orders/{id}/delivery-preferences` replaces **the entire** pair of delivery attributes (note and address) of an order; clients cannot submit `tenantId`, `status`, or `totalAmount`. Unlike PATCH, PUT here contracts **full replacement of the delivery-preferences subresource**. Entity/repository classes and security configuration are omitted beyond relevant portions; a real project needs DB mappings and method security enabled.

### 7.1. Request DTO, Auth, and HTTP Boundary

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record DeliveryPreferences(
    @Size(max = 500) String deliveryNote,
    @NotBlank String shippingAddressId
) {}

record OrderView(
    String id, String status, String deliveryNote,
    String shippingAddressId, long version
) {}

record UpdatedOrder(OrderView view, String etag) {}

@RestController
@RequestMapping("/v1/orders")
class OrderResource {
    private final OrderCommandService commands;

    OrderResource(OrderCommandService commands) {
        this.commands = commands;
    }

    @PutMapping(path = "/{id}/delivery-preferences",
                consumes = "application/json",
                produces = "application/json")
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    ResponseEntity<OrderView> replaceDelivery(
            @PathVariable String id,
            @RequestHeader(value = HttpHeaders.IF_MATCH,
                           required = false) String ifMatch,
            @AuthenticationPrincipal Jwt jwt,
            @Valid @RequestBody DeliveryPreferences body) {
        String tenant = jwt.getClaimAsString("tenant_id");
        UpdatedOrder updated = commands.replaceDelivery(
            tenant, jwt.getSubject(), id, ifMatch, body);
        return ResponseEntity.ok()
            .eTag(updated.etag())
            .cacheControl(CacheControl.noStore())
            .body(updated.view());
    }
}
~~~

Because `If-Match` is declared `required=false`, the service can return **428** when it is missing instead of letting Spring return 400 before reaching business logic. `jwt` is trustworthy only when Resource Server validates issuer, audience, signature, and expiration. `@PreAuthorize` checks action scope, while tenant, ownership, and relational checks live in the service.

### 7.2. Service Applying All Changes or Rolling Back

~~~java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {
    private final OrderRepository orders;
    private final AddressRepository addresses;
    private final EntityManager em;

    public OrderCommandService(
            OrderRepository orders,
            AddressRepository addresses,
            EntityManager em) {
        this.orders = orders;
        this.addresses = addresses;
        this.em = em;
    }

    @Transactional
    public UpdatedOrder replaceDelivery(
            String tenant, String caller, String id,
            String ifMatch, DeliveryPreferences input) {
        if (tenant == null || tenant.isBlank()) {
            throw new ForbiddenOperationException();
        }
        if (ifMatch == null || ifMatch.isBlank()) {
            throw new PreconditionRequiredException();
        }

        OrderEntity order = orders.findByIdAndTenantId(id, tenant)
            .orElseThrow(OrderNotFoundException::new);
        if (!order.getOwnerUserId().equals(caller)) {
            throw new OrderNotFoundException(); // Hide existence.
        }
        String current = etag(order.getId(), order.getVersion());
        if (!current.equals(ifMatch)) {
            throw new StaleVersionException();
        }
        if (order.getStatus() != OrderStatus.DRAFT) {
            throw new OrderStateConflictException();
        }
        AddressEntity address = addresses
            .findByIdAndTenantId(input.shippingAddressId(), tenant)
            .orElseThrow(OrderNotFoundException::new);
        if (!address.getOwnerUserId().equals(caller)) {
            throw new OrderNotFoundException();
        }

        order.setDeliveryNote(input.deliveryNote());
        order.setShippingAddressId(address.getId());
        em.flush(); // Detect constraint/version errors before returning DTO.
        OrderView view = new OrderView(
            order.getId(), order.getStatus().name(),
            order.getDeliveryNote(), order.getShippingAddressId(),
            order.getVersion());
        return new UpdatedOrder(
            view, etag(order.getId(), order.getVersion()));
    }

    private static String etag(String id, long version) {
        return "\"order-" + id + "-v" + version + "\"";
    }
}
~~~

`OrderEntity`, `AddressEntity`, repositories, and exception classes are defined separately in the project. `OrderEntity.version` must be annotated with `@Version`. When two transactions both read v7 and update concurrently, the DB/JPA detects the conflict at flush/commit or via locking. `em.flush()` **is not commit**; commit happens when the transaction proxy finishes. The controller receives the result normally **after the service method's transaction completes** when invoked via a Spring proxy.

**Limitations of the example:** Deriving an ETag from `version` is straightforward when representation and version remain aligned; if returned fields change without incrementing `version`, or representations vary by role, the validator may fail to reflect actual content. Never use ETag to simultaneously obfuscate ownership and act as an access token. On no-op replacements, JPA may not bump `version`; that preserves idempotency, though ETag contracts still merit testing.

## 8. Java/Spring: An Atomic Inventory Reservation Batch

A batch is atomic only when **all writes share the same DB transaction**. The following example intentionally caps items at 30, disallows duplicate SKUs, locks stock rows in SKU order, and inserts reservation records in one transaction.

### 8.1. Request DTO and Endpoint

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.List;
import java.net.URI;
import org.springframework.http.*;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record ReserveLine(
    @NotBlank String sku,
    @Min(1) int quantity
) {}

record AtomicReserveRequest(
    @NotEmpty @Size(max = 30)
    List<@Valid ReserveLine> items
) {}

record ReservedLine(String sku, String reservationId, int quantity) {}
record ReservedBatch(
    String batchId, String status, List<ReservedLine> reservations
) {}

@RestController
@RequestMapping("/v1/inventory-reservations")
class ReservationResource {
    private final InventoryCommandService service;

    ReservationResource(InventoryCommandService service) {
        this.service = service;
    }

    @PostMapping(path = "/batches", consumes = "application/json")
    @PreAuthorize("hasAuthority('SCOPE_inventory.reserve')")
    ResponseEntity<ReservedBatch> reserve(
            @AuthenticationPrincipal Jwt jwt,
            @Valid @RequestBody AtomicReserveRequest request) {
        String tenant = jwt.getClaimAsString("tenant_id");
        ReservedBatch created = service.reserveAtomically(
            tenant, jwt.getSubject(), request);
        return ResponseEntity.created(URI.create(
            "/v1/inventory-reservations/batches/"
                + created.batchId())).body(created);
    }
}
~~~

This endpoint illustrates **all-or-nothing** semantics; the sample does not yet read `Idempotency-Key`, so it **is not yet safe to retry POST after a timeout**. Production code must persist a deduplication record + fingerprint in the same transaction, as described in Section 10.

### 8.2. Service and Row Locking

~~~java
import java.util.*;
import java.util.stream.Collectors;
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryCommandService {
    private final StockRepository stocks;
    private final ReservationRepository reservations;
    private final InventoryAuthorization policy;
    private final EntityManager em;

    public InventoryCommandService(
            StockRepository stocks,
            ReservationRepository reservations,
            InventoryAuthorization policy,
            EntityManager em) {
        this.stocks = stocks;
        this.reservations = reservations;
        this.policy = policy;
        this.em = em;
    }

    @Transactional
    public ReservedBatch reserveAtomically(
            String tenant, String caller,
            AtomicReserveRequest request) {
        if (tenant == null || tenant.isBlank()) {
            throw new ForbiddenOperationException();
        }
        List<ReserveLine> lines = request.items();
        if (lines == null || lines.isEmpty()
                || lines.size() > 30) {
            throw new InvalidBatchException();
        }

        Set<String> seen = new HashSet<>();
        for (ReserveLine line : lines) {
            if (line == null || line.sku() == null
                    || line.sku().isBlank()
                    || line.quantity() <= 0
                    || !seen.add(line.sku())) {
                throw new InvalidBatchException();
            }
        }
        List<ReserveLine> ordered = lines.stream()
            .sorted(Comparator.comparing(ReserveLine::sku))
            .toList();
        String batchId = UUID.randomUUID().toString();
        List<ReservedLine> results = new ArrayList<>();

        for (ReserveLine line : ordered) {
            // Repository method acquires PESSIMISTIC_WRITE on the exact row.
            StockEntity stock = stocks
                .findLockedByTenantIdAndSku(tenant, line.sku())
                .orElseThrow(StockNotFoundException::new);
            policy.checkReserve(caller, tenant, stock);
            if (stock.getAvailable() < line.quantity()) {
                throw new InsufficientStockException(line.sku());
            }
            stock.setAvailable(
                stock.getAvailable() - line.quantity());
            String reservationId = UUID.randomUUID().toString();
            reservations.save(new ReservationEntity(
                reservationId, batchId, tenant,
                line.sku(), line.quantity()));
            results.add(new ReservedLine(
                line.sku(), reservationId, line.quantity()));
        }
        em.flush(); // Constraint failures roll back the entire transaction.
        return new ReservedBatch(
            batchId, "COMMITTED", List.copyOf(results));
    }
}
~~~

The repository uses JPA write locking via a method annotated with `@Lock(LockModeType.PESSIMISTIC_WRITE)` scoped to **tenant + SKU**:

~~~java
import java.util.Optional;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.*;
import org.springframework.data.repository.query.Param;

interface StockRepository extends JpaRepository<StockEntity, String> {
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select s from StockEntity s
        where s.tenantId = :tenant and s.sku = :sku
        """)
    Optional<StockEntity> findLockedByTenantIdAndSku(
        @Param("tenant") String tenant,
        @Param("sku") String sku);
}
~~~

`InventoryAuthorization` checks permissions **on each stock resource**. `ReservationEntity` has its own constructor and schema. Inventory rows must exist and carry a unique constraint on `(tenant_id, sku)` so one SKU never matches multiple rows. All repositories must share the **same DB transaction manager**; if `reservations.save` hits a constraint violation on the last item, all preceding stock updates roll back.

Locking in deterministic SKU order lowers deadlock risk across batches sharing SKUs, though it **does not eliminate all deadlocks** if other code paths or foreign keys are involved. Include DB constraints/invariants (e.g., `available >= 0` where supported), transaction timeouts, deadlock handling, and metrics. When the DB reports a deadlock or lock timeout, retry the **entire transaction** in an outer orchestration layer with a retry budget and idempotency—never just the last item.

## 9. Atomicity, Isolation, and Commit Failures: Control Points

### 9.1. Starting a Transaction Does Not Guarantee Business Conditions

Even inside a transaction, enforce:

- **Unique and foreign key constraints:** an item must not reference another tenant's object or a deleted product; never rely solely on frontend validation.
- **Balance/inventory invariants:** values remain non-negative after subtraction; add DB concurrency controls.
- **Lifecycle rules:** do not modify shipped orders, reserve from locked warehouses, or perform illegal state transitions.
- **Mid-flight permission changes:** read/verify membership or resource state right before writing, per isolation and revocation policy.
- **Deadlocks and timeouts:** the DB may abort transactions; the HTTP layer must map errors cleanly and never assume partial saves succeeded.

Many DBs default to `READ_COMMITTED` isolation, though exact behavior varies by vendor and configuration. `@Transactional(isolation = Isolation.SERIALIZABLE)` can eliminate certain anomalies at the cost of higher lock/conflict rates and does not replace invariant checks; serialization failures typically require retrying the **whole transaction**. Never raise isolation globally without measuring load.

### 9.2. A Response Is Successful Only After Commit

When a service uses `@Transactional` through a Spring proxy, the transaction usually commits as the service method returns and the interceptor finishes. If the controller returns 201 after the service call completes normally, commit has completed. Still:

- `save`/`flush` **is not commit**. The DB can still fail at commit, or the network can drop the response afterward.
- `@Async` methods or event subscribers outside the transaction may keep running after the response; document them as asynchronous processing, not part of the atomic DB guarantee.
- If response streaming starts before batch processing finishes, you can no longer cleanly switch the status to 409 if the final item fails.

Therefore, synchronous atomic batches should **evaluate and commit before writing the response body**; oversized batches should use an operation resource and a separate `202 Accepted` contract.

### 9.3. Distinguishing "Did Not Happen," "Failed," and "Unknown Outcome"

| Client Observation | Is DB Commit Known? | Recommended Handling |
|---|---|---|
| Server returns `409 BATCH_REJECTED` per contract | Yes: batch rolled back, no reservations created | Adjust request/stock |
| Server returns `201 COMMITTED` | Yes: server guarantees state persisted at response time | Use `Location`/result |
| TCP reset/timeout after sending full body | **Uncertain** | Query operation, or retry with same idempotency key |
| Gateway `503` while upstream may still be running | **Uncertain** | Do not resend POST with a new key |
| Client cancels request after server received it | **Uncertain** | Cancellation does not automatically roll back a committed transaction |

Never infer "timeout = rollback." In distributed systems, clients cannot determine outcome from silence; **idempotency and status lookup** resolve the ambiguity.

## 10. Idempotency and Durable Results for Atomic Batches

A reservation POST has side effects. If a client retries with a new key after a timeout, the batch can reserve inventory **twice** even though each execution was atomic. Thus, an explicit **idempotency contract** is required:

~~~http
POST /v1/inventory-reservations/batches HTTP/1.1
Idempotency-Key: 920bfec1-b36f-4d45-b00c-c92715f7f733
Content-Type: application/json
Authorization: Bearer <access-token>

{"items":[{"sku":"SKU-A","quantity":2},{"sku":"SKU-B","quantity":1}]}
~~~

The server maintains a table or equivalent state:

~~~text
batch_request
  (tenant_id, client_id, operation, idempotency_key) UNIQUE
  request_fingerprint
  batch_id
  state: IN_PROGRESS | COMMITTED | REJECTED
  response_status / response_body_location
  created_at / expires_at
~~~

Policies:

1. Scope keys by **tenant + client + operation** and store a normalized request fingerprint. Never allow one tenant to replay another tenant's result.
2. **Same key + same payload**: if `COMMITTED`, replay the stored result per contract; if `IN_PROGRESS`, return an appropriate poll/retry status; never run a second batch.
3. **Same key + different payload**: reject, usually with `409 Conflict`, modifying no reservations.
4. Persist the reservation/batch result **in the same transaction** as the idempotency outcome record whenever possible. If an `IN_PROGRESS` record must survive across an active transaction, design dedicated leases/fencing and crash recovery rather than two disconnected commit paths.
5. Document retention/TTL, expired-key behavior, request size limits, and whether error responses replay; never promise "exactly once forever."

Concurrent requests sharing the **same key** must be serialized or blocked via DB unique constraints/admission control—not an in-JVM `ConcurrentHashMap` (since services run multiple instances). Replaying a key never exempts the caller from authorization: every replay request must still authenticate and validate scope, tenant, and read permissions.

In Section 8, `batchId` is only a valid `Location` **if the batch resource is actually persisted** and `GET /v1/inventory-reservations/batches/{id}` exists with proper authorization. Store batch headers/results in the DB or a durable operation store rather than returning links to unreachable resources.

## 11. Transactional Outbox and Side-Effect Limits Outside the DB

If reserving stock must publish `InventoryReserved` to Kafka for fulfillment, this pattern **is unsafe**:

~~~java
@Transactional
public void reserveAndPublish(...) {
    saveAllReservations(...);
    kafkaTemplate.send("inventory", event); // May send before commit.
    // Commit may fail after the event was already published.
}
~~~

If the DB rolls back after the event is emitted, fulfillment believes stock was reserved. Conversely, if the DB commits and publishing fails, the event is lost. **Transactional outbox** solves this by writing **business changes + event record in the same DB transaction**:

~~~mermaid
sequenceDiagram
    participant API as Inventory API
    participant DB as DB (reservation + outbox)
    participant W as Outbox worker
    participant MQ as Message broker
    API->>DB: BEGIN; stock updates; reservations; outbox event
    DB-->>API: COMMIT
    API-->>API: Return 201 (DB commit succeeded)
    W->>DB: Read unpublished events
    W->>MQ: Publish InventoryReserved
    MQ-->>W: Ack
    W->>DB: Mark delivered
~~~

The outbox guarantees **business state is never persisted without its event intent** in the same DB transaction. It **does not guarantee single delivery to the broker**: a worker may publish and crash before marking the row delivered, resulting in redelivery. Consumers must process **idempotently** via event ID/deduplication; event ordering and retry/backoff also require their own contract.

JPA cannot "roll back a sent email." For payments, shipping, or multi-DB services, use workflows/Sagas with compensating actions and operation status tracking; **compensation does not turn the whole system into one ACID transaction**. When stakeholders demand strict atomicity across DB + payment provider, reset expectations around feasible boundaries and intermediate business states.

## 12. HTTP Errors, Authorization, and Observability

| Error | Typical Appropriate Status | API Atomicity Commitment |
|---|---|---|
| Malformed JSON, empty batch, duplicate SKU | `400 Bad Request` | No reservations created |
| Missing/expired token | `401 Unauthorized` | Business command not executed |
| Missing scope/action privilege | `403 Forbidden` | No data modified |
| SKU outside tenant / hidden | `404 Not Found` per policy | No items committed |
| Insufficient stock / state changed | `409 Conflict` | Entire batch rolled back |
| Structurally valid, violates defined business rule | `422 Unprocessable Content` if chosen by contract | No modifications |
| Stale ETag `If-Match` | `412 Precondition Failed` | Resource not updated |
| Missing mandatory precondition | `428 Precondition Required` | Resource not updated |
| Request/batch exceeds size or item limit | `413` for oversized body; `400/422` for item count | Rejected before commit |
| Rate limit / concurrency quota | `429 Too Many Requests` | Not executed if rejected at admission |
| DB timeout / resource unavailable | `503` or `500` depending on cause | Outcome must be verified; never return false success |

Errors can use `application/problem+json` per RFC 9457 with `type/title/status/detail` and safely filtered extensions `code/failedItems/traceId`. Never expose SQL, other tenants' stock balances, raw bodies, or stack traces. `409` does not always mean "retry": for insufficient stock, the client must change the request; deadlocks may warrant a short **full-batch** retry if the operation is idempotent and within budget.

Return 201 only after **the entire batch has committed** per contract. When using 202, the body must point to an operation resource—never report `COMMITTED` while background processing is still running. For private data, consider `Cache-Control: no-store` on status/result responses and authorize every operation read.

**System observability** should measure: batch size, total transaction duration, lock wait time, deadlocks/retries, rollbacks by reason, idempotency replays/conflicts, outbox lag, and counts of committed vs rejected items. Logs should carry controlled `requestId/operationId` values without tokens, payment details, or user PII.

## 13. OpenAPI 3.1: Documenting All-or-Nothing as a Contract

OpenAPI must explicitly state whether a batch allows partial success, item limits, and error codes rather than leaving the frontend to infer from a `200` response.

~~~yaml
openapi: 3.1.0
info:
  title: Inventory API
  version: 1.0.0
paths:
  /v1/inventory-reservations/batches:
    post:
      summary: Reserve inventory for an entire batch in one transaction
      description: |
        Atomic all-or-nothing: one invalid item or insufficient stock
        prevents all reservations in the batch from committing.
        Same idempotency key and same body returns the same logical result.
      security: [{bearerAuth: []}]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string, minLength: 1, maxLength: 128}
      requestBody:
        required: true
        content:
          application/json:
            schema: {$ref: '#/components/schemas/ReserveBatch'}
      responses:
        '201':
          description: All reservations committed
          headers:
            Location:
              schema: {type: string, format: uri-reference}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/ReservedBatch'}
        '400': {$ref: '#/components/responses/Problem'}
        '401': {description: Unauthenticated}
        '403': {description: Insufficient permissions}
        '404': {description: Resource not visible}
        '409': {$ref: '#/components/responses/Problem'}
        '429': {description: Overloaded or quota exceeded}
        '503': {$ref: '#/components/responses/Problem'}
components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  schemas:
    ReserveBatch:
      type: object
      additionalProperties: false
      required: [items]
      properties:
        items:
          type: array
          minItems: 1
          maxItems: 30
          items:
            type: object
            additionalProperties: false
            required: [sku, quantity]
            properties:
              sku: {type: string, minLength: 1}
              quantity: {type: integer, minimum: 1}
    ReservedBatch:
      type: object
      required: [batchId, status, reservations]
      properties:
        batchId: {type: string}
        status: {type: string, enum: [COMMITTED]}
        reservations:
          type: array
          items: {type: object}
  responses:
    Problem:
      description: Error that prevented partial batch commit
      content:
        application/problem+json:
          schema:
            type: object
            required: [type, title, status]
            properties:
              type: {type: string, format: uri-reference}
              title: {type: string}
              status: {type: integer}
              detail: {type: string}
              code: {type: string}
              failedItems:
                type: array
                items:
                  type: object
                  properties:
                    index: {type: integer, minimum: 0}
                    code: {type: string}
~~~

This is a contract excerpt, not a system made functional by schema alone. The code in Section 8 **does not yet implement `Idempotency-Key` deduplication**, whereas the OpenAPI spec **requires** that header—implement Section 10 before publishing an API against this spec. Additionally, document that the `Idempotency-Key` header does not prevent duplicates unless the server durably stores keys, and test mapping domain errors to `ProblemDetail`.

## 14. Testing Rollback, Tenant Isolation, and Concurrency

**Testing HTTP status codes alone is not enough.** An endpoint returning `409` while still deducting stock for `SKU-A` is a severe atomicity bug. Tests must re-read the **database after the request**, against real committed/rolled-back data, including failures right at the end of the transaction.

| Scenario | Expected Outcome to Prove |
|---|---|
| PUT updates valid note + address | 200, both fields change and ETag updates |
| PUT includes unauthorized address | 404/403, **note also remains unchanged** |
| PUT with stale `If-Match` | 412, no DB changes |
| PUT missing mandatory `If-Match` | 428, no DB changes |
| Multi-operation JSON Patch where `test` fails midway | No operations committed |
| Atomic batch of 3 SKUs with sufficient stock | 201, all three stocks decremented and three reservations created |
| Last SKU lacks stock | 409, **first SKUs not decremented**, no new reservations |
| One SKU belongs to another tenant | 404/403, zero items committed, no cross-tenant data leaked |
| Batch has duplicate SKU or quantity 0 | 400, DB unchanged |
| Unique/FK constraint fails at flush/commit | 5xx or 409 per domain, entire transaction rolled back |
| Two batches reserve the same SKU concurrently | Total reserved never exceeds stock, never negative |
| Two requests with same key/body | One logical batch, same batch/result |
| Same key with different body | 409, no extra reservations |
| Response lost after commit | Retry with same key does not reserve stock twice |
| Event publishing fails after DB commit | Outbox retains event for retry; intent is not lost |

### 14.1. MockMvc + Database Test for a Failing Batch

Assume a DB fixture with `tenant=t_1`, stock A=10, B=10, C=1, and initial reservation count 0. The test runs real services/repositories with Spring Security Test configured:

~~~java
// @SpringBootTest + @AutoConfigureMockMvc; do not annotate the test
// with @Transactional because it can mask service commit boundaries.
// import static org.springframework.security.test.web.servlet
//     .request.SecurityMockMvcRequestPostProcessors.jwt;
// import static org.springframework.test.web.servlet.request
//     .MockMvcRequestBuilders.post;
// import static org.springframework.test.web.servlet.result
//     .MockMvcResultMatchers.*;

mockMvc.perform(post("/v1/inventory-reservations/batches")
        .with(jwt().jwt(token -> token
            .subject("user_1")
            .claim("tenant_id", "t_1"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_inventory.reserve")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "items": [
                {"sku":"SKU-A","quantity":2},
                {"sku":"SKU-B","quantity":1},
                {"sku":"SKU-C","quantity":5}
              ]
            }
            """))
    .andExpect(status().isConflict())
    .andExpect(jsonPath("$.code").value("BATCH_REJECTED"));

// Using the same seeded test DB, read via JDBC after the request:
assertEquals(10, availableOf("t_1", "SKU-A"));
assertEquals(10, availableOf("t_1", "SKU-B"));
assertEquals(1, availableOf("t_1", "SKU-C"));
assertEquals(0L, reservationCount("t_1"));
~~~

`availableOf(...)` and `reservationCount(...)` are test DB query helpers you implement; `BATCH_REJECTED` must be populated by your exception mapper. Do not mock `InventoryCommandService` in rollback tests because mocks cannot prove real transaction behavior. Use Testcontainers or a production-equivalent DB to verify pessimistic locks, foreign keys, and deadlocks. Test **DB commit failures**, not only exceptions thrown before `save`.

### 14.2. Concurrency Tests and Checking Indeterminate Windows

Have two requests each attempt to reserve 4 units when starting stock is 5. Execute concurrently across two independent transactions/connections; one request must commit and the other must fail or resolve per contract. Assert `available >= 0` and total reserved quantity never exceeds 5. Never annotate the test method with a shared `@Transactional` that accidentally puts both tasks in the same transaction or leaves fixture data uncommitted.

Test idempotency with the **server actually persisting keys**, sending two concurrent requests with the same key rather than only testing sequentially. To simulate post-commit timeouts, call the endpoint through an HTTP test server/proxy configured to **drop the response** right after DB commit, then resend the same key and verify no second batch or reservation is created. Use a fake clock/lease if implementing `IN_PROGRESS`/expiration, and test expired-key behavior.

## 15. Exercise: Design a Loyalty-Points Transfer Batch

**Scenario:** A loyalty platform provides an API to transfer points from account A to B and a batch endpoint executing three transfers. Reliability requirements:

- Total points must never be created or destroyed in the DB.
- Each transfer must verify authorization on the source account and tenant membership for both sides.
- Atomic mode: **if one transfer fails, zero transfers are recorded**.
- Clients may time out right after server commit; requests carry `Idempotency-Key`.

**Tasks:**

1. Define `POST /v1/point-transfers/batches` with request body, success/error responses, item limits, duplicate transfer ID handling, and an `atomic` field if multiple modes are genuinely supported.
2. Write an invariant table covering point conservation, non-negativity, tenant rights, account status, and versioning.
3. Design a `@Transactional` service that reads and locks all accounts in a deterministic order, validates the entire batch, updates balances, and writes transfer records.
4. Specify exact placement of `@Version`/row locks/conditional updates; handle two concurrent batches transferring from the same account.
5. Design the idempotency store with unique keys, fingerprints, TTL, and post-timeout status lookup.
6. If sending notification emails to recipients, use an outbox; explain why emails cannot participate in DB rollback.
7. Write at least 10 tests covering last-item failure, cross-tenant access, commit failure, concurrency, post-commit timeout, key payload mismatch, and duplicate consumer events.

**Self-check question:** If two transfers succeed and the third lacks sufficient points, what do you return? In **atomic mode**, roll back all three and return a batch-wide error (e.g., 409). In **best-effort mode**, return per-item results per contract; never share the same "all-or-nothing" promise across both modes.

## 16. Summary

**Atomicity is tied to an explicit commit boundary.** A `PUT`/`PATCH` may touch multiple fields, yet must never leave a resource half-updated; an atomic batch must commit **all items or none**. `@Transactional` organizes changes within one DB, while **locking/`@Version`, constraints, and validation** protect invariants under concurrency.

On the HTTP side, explicitly document batch modes, status codes/Problem Details, conditional requests, idempotency, and operation monitors. On the security side, authorize **every resource/item**; on the operations side, test rollbacks, races, commit failures, and external side effects. For messaging, email, or external services, use an outbox or Saga—never call them one ACID transaction merely because they start at the same endpoint.
