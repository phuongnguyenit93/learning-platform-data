# Aligning the Response Contract with Data Commit Timing

A client calls **POST /v1/orders**, and the API returns **201 Created** with **Location: /v1/orders/o-918**. Immediately, the mobile app sends a GET request to that Location and receives **404**; a few seconds later, the order appears. In another scenario, a transaction is persisted successfully, but the connection drops before the API sends the response: the client hits a timeout, retries POST, and creates a duplicate order. Both failures stem from not clearly defining **when changes become durable** relative to **what the HTTP response promises**.

This lesson belongs to the **Business Consistency** chapter of the **INTEGRATION_API_REST** module: designing REST APIs around resources/URIs, methods, HTTP status codes, and data contracts, combined with idempotency, error handling, authorization, and testing in **Java/Spring**. Focus: a response must accurately reflect what the system **has committed**, **has only accepted**, or **has an indeterminate outcome for**—not an operation merely invoked in memory.

## 1. Objectives and Three Concepts to Separate

After this lesson, you will be able to:

1. Distinguish **writing to memory**, **JPA flush**, **database commit**, **event publishing**, **response serialization**, and **full response receipt by the client**.
2. Choose **200/201/202/204**, **409/412**, and **5xx** based on guaranteed outcomes; never promise completion prematurely.
3. Place **@Transactional** boundaries properly in Spring and understand when the transaction interceptor commits.
4. Handle two failure windows: **failure before commit** and **committed, but HTTP response lost**.
5. Design **idempotency keys, operation records, outboxes, and versions/ETags** to support retries, external side effects, and concurrent updates.
6. Verify **read-after-write** across read replicas, caches, event projections, and tenant authorization.
7. Test commit-time conflicts, lost responses, concurrent requests, and retries against a real database.

**Transaction commit** is the point where the database management system confirms the transaction's changes according to its durability/isolation configuration. It does not mean **every replica, cache, search index, or external service** already sees those changes. An **HTTP response** is a network message separate from the database transaction; there is no automatic ACID transaction spanning both the DB write and client receipt of the response.

## 2. Timeline: What Actually Happened Before Returning 201?

~~~mermaid
sequenceDiagram
    autonumber
    participant C as HTTP client
    participant A as Spring Controller
    participant S as Transactional Service
    participant DB as Primary database
    C->>A: POST /v1/orders
    A->>S: create(input, actor)
    S->>DB: BEGIN; validate; INSERT order/outbox
    S->>DB: COMMIT
    DB-->>S: Commit acknowledged
    S-->>A: CreatedOrder(id, version)
    A-->>C: 201 Created + Location + body
    Note over C,DB: Response may be lost after commit
~~~

This is the **intended synchronous happy path**. When a Spring AOP proxy invokes a **@Transactional** service method, the transaction interceptor opens a transaction before the method, executes the logic, and **commits before the proxied call returns to the controller**. If commit fails in a reported manner, the controller must not proceed to build a 201 from the service result; the exception must follow the error path.

Commonly confused milestones:

| Milestone | True Meaning | Safe to Declare Resource Durably Created? |
|---|---|---|
| DTO passes @Valid | Request data is structurally valid | **No** |
| New entity instantiated in Java | Object exists in RAM | **No** |
| **repository.save** | Entity is managed/scheduled for write, depending on JPA mapping | **No** |
| **flush** / SQL INSERT sent to DB | DML may have run, transaction is not yet committed | **No** |
| **COMMIT acknowledged** | Transaction succeeded under database guarantees | **Yes**, for resources written by the transaction |
| Outbox event still in DB | Event is durable alongside the transaction | Guarantees only **data exists to dispatch**, not that consumers processed it |
| Kafka/PSP/search index updated | External systems observe the change | **Only** with evidence from a separate workflow |
| HTTP body serialized | Bytes generated for transmission | Does not guarantee the client received or read them |
| HTTP client receives 201 | Client observed a success response | Still requires consistent read path for subsequent GETs |

**Flush is not commit.** Constraints, triggers, transaction conflicts, or DB connection failures can still make commit fail after flush. Returning 201 immediately upon calling `saveAndFlush()`, triggering external side effects before commit, or returning "completed" data from an asynchronous callback are all risky.

### 2.1. HTTP Contracts Must Match the Level of Guarantee

| Business Outcome | Usually Appropriate HTTP Status | Commitment to Client |
|---|---|---|
| Resource created **and committed** | **201 Created + Location** | New resource exists at the published URI, subject to access policy |
| Processed successfully, returning current representation | **200 OK** | Result describes an operation completed per contract |
| PUT/PATCH/DELETE committed, no entity returned | **204 No Content** | Change applied, no response body |
| **Durably accepted** request for later processing | **202 Accepted** + job link per contract | Work is pending/incomplete; outcome must not be promised |
| Resource state forbids the change | **409 Conflict** | Conflicting change was not committed |
| **If-Match** precondition not met | **412 Precondition Failed** | Does not overwrite a version unknown to the client |
| Infrastructure failure before deterministic commit | **500/503** depending on cause | Does not claim success |
| Response lost after commit | Client may see timeout/502/504 | **Outcome is UNKNOWN to client**; lookup required |

**201 does not require returning the full resource**, though **Location** should point to the primary created resource; any body returned must match the committed identity and version. Relative URI-references are valid. **202 does not guarantee the job will succeed** and should only be used once the system has durably persisted the work under a **trackable/recoverable** mechanism. **204 must not contain a response body**.

There is no rule saying "every successful POST must return 201": an instant calculation POST can return **200**; a POST enqueuing a durably persisted background job can return **202**; a command that creates a resource within a completed transaction returns **201**. Clearly define which resource exists at response time.

## 3. Transaction Boundaries in Spring MVC

A simple, verifiable design: **Controller handles HTTP/actor/DTO; service manages the transaction and business invariants; the database commits before the service returns to the controller; only then does the controller construct the response**.

### 3.1. Request, Service, Response

Spring Boot 3 / Java 17 / Spring Data JPA example. **The interfaces and domain classes represent illustrative contracts**, not a standalone buildable project; production requires proper entity/schema mappings, authentication, repositories, migrations, transaction configuration, and exception handlers.

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import java.net.URI;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record CreateOrderRequest(@NotNull UUID cartId) {}
record CreatedOrder(UUID id, String status, long version) {}

interface AuthenticatedActorResolver {
    Actor fromValidatedJwt(Jwt jwt);
}
record Actor(UUID tenantId, UUID userId) {}

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService service;
    private final AuthenticatedActorResolver actors;

    OrderController(OrderService service, AuthenticatedActorResolver actors) {
        this.service = service;
        this.actors = actors;
    }

    @PostMapping
    ResponseEntity<CreatedOrder> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal Jwt jwt) {
        Actor actor = actors.fromValidatedJwt(jwt);
        // Call goes through Spring proxy: service transaction commits before returning.
        CreatedOrder created = service.create(actor, request);
        URI location = URI.create("/v1/orders/" + created.id());
        return ResponseEntity.created(location)
                .cacheControl(CacheControl.noStore())
                .body(created);
    }
}
~~~

Here the ID is a **server-generated UUID**, making the URI segment safe; never concatenate raw client-supplied path segments. A **relative Location** avoids pulling hostnames from untrusted headers behind a reverse proxy. If the contract requires an absolute URL, derive it from **configured public origin or trusted forwarded headers**. The actor must be derived from a JWT with validated **issuer/audience/lifetime/scopes**, never by trusting a `tenantId` in JSON.

Transactional service and outbox:

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

interface OrderStore {
    // Implementation must insert the order within the current transaction.
    void insert(UUID id, UUID tenant, UUID user, UUID cart, String status);
}
interface CartStore {
    // 404 if the cart does not exist or is outside the actor's scope.
    void requireVisible(UUID tenant, UUID user, UUID cart);
    // Returns 1 if cart is claimed, 0 if state/scope no longer matches.
    int markCheckoutIfOpen(UUID tenant, UUID user, UUID cart);
}
interface OutboxStore {
    void insertOrderCreated(UUID eventId, UUID orderId, UUID tenantId);
}
class CartNotAvailable extends RuntimeException {}

@Service
class OrderService {
    private final CartStore carts;
    private final OrderStore orders;
    private final OutboxStore outbox;

    OrderService(CartStore carts, OrderStore orders, OutboxStore outbox) {
        this.carts = carts;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public CreatedOrder create(Actor actor, CreateOrderRequest request) {
        carts.requireVisible(
                actor.tenantId(), actor.userId(), request.cartId());
        int claimed = carts.markCheckoutIfOpen(
                actor.tenantId(), actor.userId(), request.cartId());
        if (claimed != 1) {
            throw new CartNotAvailable();
        }
        UUID id = UUID.randomUUID();
        orders.insert(id, actor.tenantId(), actor.userId(),
                request.cartId(), "PENDING");
        outbox.insertOrderCreated(UUID.randomUUID(), id, actor.tenantId());
        return new CreatedOrder(id, "PENDING", 0L);
    }
}
~~~

**Mandatory condition:** all three stores must use the **same database/transaction manager** and must not open independent transactions. `requireVisible` looks up the cart by **tenant/owner** and returns 404 if not visible; `markCheckoutIfOpen` uses a conditional update to guard against state changes after lookup, throwing a 409 conflict if it returns 0. `orders` needs a unique constraint preventing duplicate checkouts per cart. **@Transactional** by default requires invocation through a Spring proxy; **self-invocation** can bypass the interceptor. **CreatedOrder does not reach the controller until the proxy finishes committing**.

For orders with DB-generated versions, fetch or compute the exact version before building an ETag or body: `version=0` in the example merely illustrates initial state. Triggers or DB-computed columns may require a readback inside the transaction, and **reading values back does not turn a flush into a commit**. Do not return an ETag from an in-memory object if the post-commit representation differs.

### 3.2. SQL to Protect State Before Commit

~~~sql
-- Same transaction as INSERT orders/outbox.
UPDATE carts
   SET status = 'CHECKING_OUT'
 WHERE id = :cart_id
   AND tenant_id = :tenant_id
   AND owner_id = :user_id
   AND status = 'OPEN';
-- affected_rows must equal 1; if 0, roll back and never emit 201.

-- DDL: run once via schema migration, NEVER inside a request:
CREATE UNIQUE INDEX uq_order_cart_per_tenant
    ON orders(tenant_id, cart_id);
~~~

If two requests attempt to check out the same cart concurrently, only one can claim the state or insert the unique record. **DB constraints are the last line of defense**, whereas check-then-act without an atomic update still has a race window. When the database rejects a write **at flush or commit**, the transaction must roll back and the API must map the error appropriately (typically **409**, or replay the existing result for a matching idempotency key), never returning 201 prematurely.

### 3.3. Incorrect Places to Put Transactions

~~~java
// WRONG: returns 201 when work has only been queued on an in-memory executor.
@PostMapping("/bad/orders")
ResponseEntity<Void> createBad(@RequestBody CreateOrderRequest input) {
    executor.execute(() -> orderService.createLater(input));
    return ResponseEntity.created(URI.create("/v1/orders/unknown")).build();
}

// WRONG: flush only sends SQL to the DB; it does not mean commit succeeded.
@Transactional
void createBadly() {
    repository.saveAndFlush(order);
    externalPaymentClient.charge(card); // DB rollback does not roll back the PSP.
}
~~~

If an API truly accepts an asynchronous job, it must **durably persist the job/operation** before returning **202 + Location**, backed by a worker and status tracking. Calling a PSP or queue inside a transaction risks a **dual-write**: the DB rolls back after the PSP charged the card, or the DB commits while event publishing fails. Use a transactional outbox and downstream idempotency as covered below.

## 4. Two Failure Windows and the Limits of HTTP Responses

A client sees only **the response or the absence of a response**; it never directly observes `COMMIT`. You must therefore separate two questions: **what did the server actually do?** and **what evidence does the client have?**

### 4.1. Errors Before Commit Completes

Examples include constraints checked at commit, database connection exhaustion, or rollback due to contention. If the DB definitively reports that the transaction **did not commit**, the API can return the matching error: 409 for a business conflict, 412 for an unmet `If-Match` condition, or 503/500 for dependency or server errors. **Never return a Location pointing to a resource whose transaction rolled back**.

However, for certain connection drops right at commit time, the server **cannot be certain** whether the DB committed because the DB's acknowledgment was lost. In that case, do not claim "guaranteed rollback." The system must use **operation identity, transaction records, and reconciliation queries** to determine the outcome once connectivity recovers.

### 4.2. Commit Succeeded, Response Never Reached the Client

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API
    participant DB as Database
    C->>A: POST /v1/orders (Idempotency-Key: k-31)
    A->>DB: COMMIT order o-918 + operation k-31
    DB-->>A: COMMIT OK
    A--xC: 201 Lost / connection closed
    Note over C: Timeout: outcome UNKNOWN
    C->>A: Retry same key + same payload
    A->>DB: Read committed operation k-31
    DB-->>A: Result for o-918
    A-->>C: Replayed result, no new order
~~~

**DB commit and HTTP delivery cannot be combined into a single atomic transaction via Spring @Transactional alone.** Client HTTP ACKs or successful TCP writes do not constitute a cross-system commit either. If the server waits for client confirmation before committing, the client may see a "tentative success" before the server rolls back; if it commits before sending, the response can still be lost. The problem must be solved with **idempotency + result lookup**, not by reordering the two steps to fake exactly-once delivery.

### 4.3. 500 Can Still Happen After Commit

Spring MVC usually serializes JSON after the controller returns an object and the service transaction has finished. If **Jackson serialization** fails after commit, or a proxy closes the connection mid-response, the client sees an error or truncated response even though the order exists. **You cannot roll back the DB simply because serialization failed post-commit.**

Return small, serialization-tested DTOs, and never expose lazy JPA entities where a serializer might query after the transaction ends. For streaming/SSE responses or large file downloads, do not keep a DB transaction open across transmission; separate durable state snapshots from the HTTP stream lifecycle.

### 4.4. Outcome Interpretation Matrix

| Observed at API / Client | What Is Known | Correct Action |
|---|---|---|
| Service returns normally **after commit** | Local DB commit confirmed | Build 200/201/204 per contract |
| Validation/authorization fails before write | No side effects occurred | 400/401/403/404 per policy |
| Unique constraint rejects at commit | This attempt did not commit as intended | 409 or look up existing operation |
| DB connection lost during commit | Outcome may be **indeterminate** | Reconcile via operation ID |
| HTTP client timeout | Client does not know whether commit happened | **Do not retry POST with a new key** |
| HTTP 201 received, GET hits replica and gets 404 | Read path lags, or access policy bug | Fix read consistency; do not assume 201 was invalid |
| Local order committed, event not yet dispatched | Outbox pending | Keep domain state `PENDING`/`ASYNC`, monitor delivery |

**An HTTP 5xx status or gateway 504 is not proof that "the server did nothing."** For non-idempotent operations, clients must read status or retry with the **same key**. Document this clearly in OpenAPI and SDK guides.

## 5. Idempotency: Binding Responses to One Logical Operation

**Idempotency-Key** is not a magic header whose semantics HTTP enforces automatically. API and client must agree on **scope, TTL, fingerprint, processing states, and replay behavior**. Example:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: 5f0ed1ca-481e-4aaf-94f6-409fe4ec3ec8
Content-Type: application/json

{"cartId":"e72e0410-b765-4c55-a031-2ec29101b31a"}
~~~

Minimal operation record:

| Field | Role |
|---|---|
| **tenant_id, actor_id, operation_type, idem_key** | Namespace preventing cross-tenant/cross-principal result leakage |
| **request_fingerprint** | Distinguishes valid retries with matching payloads from key reuse with different payloads |
| **state** | `IN_PROGRESS`, `COMPLETED`, `FAILED_FINAL`, or explicit domain state |
| **resource_id, http_status/headers/body** | Lookup and replay of the decided outcome |
| **created_at, expires_at** | TTL and cleanup policy once replay is no longer needed |

**A single transaction** should record both the order and its corresponding idempotency outcome—or use a recoverable claim/complete design that leaves no corrupt result on crash. A **unique constraint** on the key scope stops two concurrent requests from claiming the same operation; handle **IN_PROGRESS** (bounded wait, contract-defined status/409, or 202 backed by a real operation resource) without executing two side effects.

~~~sql
CREATE UNIQUE INDEX uq_order_operation
    ON idempotent_operations
       (tenant_id, actor_id, operation_type, idem_key);

-- Inside the same transaction creating the order:
-- 1. Claim the operation key or inspect an already committed record.
-- 2. Verify fingerprint and cart/owner invariants.
-- 3. INSERT orders, INSERT outbox, UPDATE operation COMPLETED
--    with resource_id/status/response metadata.
-- 4. COMMIT before the controller receives CreatedOrder.
~~~

**Same key + same payload:** return the **already committed** result/identifier without consuming quota or creating a second order. **Same key + different payload:** return **409 Conflict** (or a documented dedicated error), never silently reusing the key to create a new resource. **Different key for an already checked-out cart:** enforce a unique business constraint; `Idempotency-Key` does not replace the invariant "each cart checks out once."

If the DB throws `DataIntegrityViolationException` at commit, do not catch it and keep querying inside a transaction marked rollback-only; let that transaction end, then inspect the operation record in a separate read transaction. If a competing in-flight request just inserted the record, use a bounded wait or return an in-progress status rather than assuming the failure is a completed retry.

**TTL expiration must not break domain invariants.** Once an operation key expires, a new request may be treated as a new operation; cart/payment/beneficiary constraints must still prevent invalid duplicates. For operations with financial side effects, TTL and reconciliation windows must cover client and downstream retry windows—not an arbitrary 30 seconds.

### 5.1. Response Replay Differs from HTTP Caching

Idempotent replay can return **201 + the same Location and body**, or another status if clearly specified in the contract. Do not regenerate a fresh ETag or Location from the current clock when the prior response should remain stable. **HTTP caching** is separate: persisting a POST response for internal idempotency **does not permit** proxies/CDNs to cache it publicly. For orders containing personal data, use **Cache-Control: no-store** and re-verify identity on every replay.

### 5.2. Client Retry Rules by Operation Type

| Operation | Retry After Timeout | Safety Conditions |
|---|---|---|
| **GET** | Generally permitted | Bounded attempts/backoff; data may have changed |
| **PUT** | Idempotent by method semantics, still subject to races | ETag/`If-Match` or version when preventing lost updates |
| **DELETE** | Idempotent by intended effect | Repeated responses may be 204 or 404 per contract |
| **POST create order** | Not automatically without deduplication | **Same Idempotency-Key**, fingerprint, and result lookup |
| **POST charge/refund** | Only when PSP supports idempotency or status lookup | Same operation ID across every hop |

Clients must not treat a timeout as a negative outcome and generate a new key. SDK, gateway, and service retries need a **shared budget**, jitter, and deadlines to avoid retry storms. HTTP transmissions may exceed one, **but the logical operation must keep a stable identity**.

## 6. Transactional Outbox and Boundaries Outside the DB

Even when **orders** commits, whether "payment completed," "email sent," "search indexed," or "ERP stock deducted" succeeded is a **separate question** if those systems live outside. Combining **DB transaction + Kafka publish + HTTP response** does not create cross-system atomicity.

~~~mermaid
flowchart LR
    A["POST /v1/orders"] --> T["Local DB transaction"]
    T --> O["orders: PENDING"]
    T --> E["outbox: OrderCreated"]
    T --> C["COMMIT"]
    C --> R["201 Created: order PENDING"]
    C --> P["Outbox dispatcher"]
    P --> B["Broker / consumer"]
    B --> S["Downstream processing"]
    S --> U["Order status updated later"]
~~~

In practice, **orders + outbox** are written in the **same transaction**. A post-commit dispatcher reads unpublished events, publishes with retries, and records completion. Use **unique `event_id`, idempotent consumers, or inbox deduplication** because events can be delivered more than once. Using **@TransactionalEventListener(AFTER_COMMIT)** to call the broker directly is **not a durable queue**: the process can crash between commit and publish. Use an outbox whenever event loss is unacceptable.

**Key contract point:** returning **201** for a committed **PENDING** order resource is valid, whereas returning 200 with `"paymentSucceeded": true` before PSP confirmation is **not**. If the resource does not yet exist and the system has only accepted an instruction for later execution, returning **202** with the URI of a durably stored job/operation is the clearer choice.

### 6.1. 202 and Operation Status

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-918
Retry-After: 3
Cache-Control: no-store
Content-Type: application/json

{"operationId":"op-918","state":"QUEUED"}
~~~

Clients can GET the operation to see **QUEUED, RUNNING, SUCCEEDED, FAILED**, plus the result or link to the created resource. **Retry-After** advises polling frequency; it does not guarantee completion in 3 seconds. Do not return 202 if the command only sits in an in-memory queue or if broker publishing fails without a persisted record for recovery. When using an outbox, write both the operation/job and outbox record in the same transaction before returning 202.

### 6.2. Sagas and Compensation

For long workflows such as reservation → payment → fulfillment, each service maintains its own transaction. A **Saga** coordinates steps and triggers **compensation**—like releasing a reservation or issuing a refund—if a later step fails. Compensation is a **new business action**, not an ACID rollback of prior side effects: it can take time, fail transiently, or require manual intervention. APIs must expose intermediate states like **PENDING/PROCESSING/COMPENSATING/FAILED** reflecting real consistency rather than a bare boolean `success`.

## 7. Read-After-Write: What Should GET Return Immediately After 201?

A common failure: POST writes to the **primary**, and GET is routed by the load balancer to a lagging **read replica**. The client receives 201, yet GET on `Location` returns 404. Locally in the DB, the order committed; from the client's perspective, the API contradicts itself.

Mitigations matched to consistency requirements:

| Approach | Benefit | Trade-off |
|---|---|---|
| Read newly created resource from **primary** | Clear read-your-writes for GET after POST | Increases load on primary |
| Session stickiness or **consistency token** | Routes to a replica caught up to the commit position | Requires LSN/version tracking infrastructure |
| Bounded wait for replica watermark | Client sees consistent data once caught up | Adds latency and requires timeouts |
| **202 + job status** | Honest when the resource is not yet ready per contract | Client must poll |
| Return **201 + committed representation** | Client receives data immediately without a GET | Subsequent GETs still require a consistency policy |

Never use `sleep(500ms)` as proof a replica has caught up; replication lag varies with load. Do not promise edges/CDNs are invalidated immediately on primary commit; if read-after-write is required, design explicit cache invalidation/ETags or cache bypass per contract.

**Security:** A 404 returned because the tenant/owner lacks permission is completely different from a 404 caused by replica lag. Never "fix" lag by routing post-201 GETs through unauthenticated or un-scoped queries. **Location must refer to an appropriately scoped resource**, and GET must re-authenticate and re-authorize. An exposed URI is not a bearer credential.

### 7.1. ETag, If-Match, and Point-in-Time Versioning

A client updates an order after reading its ETag:

~~~http
PUT /v1/orders/o-918 HTTP/1.1
If-Match: "order-v4"
Content-Type: application/json
Authorization: Bearer <access-token>

{"shippingAddressId":"addr-13"}
~~~

The server must validate the version **within the same atomic write operation**, for example:

~~~sql
UPDATE orders
   SET shipping_address_id = :address_id,
       version = version + 1
 WHERE id = :order_id
   AND tenant_id = :tenant_id
   AND owner_id = :user_id
   AND version = :expected_version;
-- If affected_rows = 0: distinguish 404 by scope vs 412 from If-Match.
~~~

**If-Match uses strong comparison** per RFC 9110; the ETag in the example is an intentionally designed representation/version identifier, not automatically a raw DB column in every API. If the row changed after the client read it, the update must be rejected with **412** before commit. When **If-Match is mandatory** but omitted, the contract may return **428 Precondition Required**.

After a **successful commit**, the server may return **204 + new ETag** or **200 + new body**, per contract. **Never return a new version from an uncommitted tentative update.** If a client repeats the same conditional PUT after a lost response, the second call may get 412 because the first call incremented the version; that **does not prove the first call failed**. The client should GET the current state and reconcile.

## 8. Error Handling, Transaction Propagation, and Security

### 8.1. Exception Handlers Must Distinguish Business and Infrastructure Errors

Spring MVC can use **@RestControllerAdvice** to standardize **Problem Details (RFC 9457)**. Example for an unavailable cart:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/cart-not-available",
  "title": "Cart cannot be checked out",
  "status": 409,
  "code": "CART_NOT_AVAILABLE"
}
~~~

~~~java
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrderProblemAdvice {
    @ExceptionHandler(CartNotAvailable.class)
    ResponseEntity<ProblemDetail> conflict(CartNotAvailable error) {
        ProblemDetail body = ProblemDetail.forStatus(
                HttpStatus.CONFLICT);
        body.setType(URI.create(
                "https://api.example.test/problems/cart-not-available"));
        body.setTitle("Cart cannot be checked out");
        body.setProperty("code", "CART_NOT_AVAILABLE");
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .contentType(MediaType.valueOf("application/problem+json"))
                .cacheControl(CacheControl.noStore())
                .body(body);
    }
}
~~~

**Do not catch every `DataIntegrityViolationException` and return 409**: a constraint error might come from a bug or broken schema rather than a defined business conflict. Map specific invariant/operation names; dependency failures may map to **500/503**, and if DB acknowledgment is lost right at COMMIT, the outcome may be indeterminate. **Never auto-retry write transactions** without operation identity. Authorization failures must return **401/403/404 per policy**, not 500 or 409 masking missing permissions.

### 8.2. `@Transactional` Configuration Must Match Actual Invocation

Pitfalls to verify:

- **AOP proxy/self-invocation:** a method on the same instance calling another `@Transactional` method can bypass the proxy; use separate service beans or Spring-supported transaction management.
- **Rollback rules:** Spring rolls back by default on **RuntimeException/Error**, not all checked exceptions; declare `rollbackFor` when genuinely needed, or use consistent domain exceptions. Never swallow an exception and return a "success" result.
- **Propagation `REQUIRES_NEW`:** an inner block may commit independently even if the outer transaction later rolls back. Do not use it for core business writes that require joint atomicity.
- **Async threads:** imperative transactions bind to the current thread; **@Async/`CompletableFuture`** on another thread do not share the transaction; for R2DBC/reactive, use the corresponding **reactive transaction context**.
- **`afterCommit` hooks:** callbacks running **after commit** can still throw and disrupt the request, yet cannot roll back already committed changes. Do not replace a durable outbox with a raw broker-publishing callback.
- **Entity return timing:** avoid letting Jackson serialize lazy JPA associations after the transaction closes. Use DTOs with explicit fields, caching, and masking.

If the transaction ends and the controller then calls an external API to enrich the response, a failure there can return 5xx to the client **after local commit**. Choose one of two options: keep downstream calls off the synchronous success path and return only committed data, or expose an explicit **partial/pending** state per contract.

### 8.3. Authorization, Caching, and Response Data

A **guessable Idempotency-Key** must never expose another actor's outcome. When looking up operations, scope by **tenant, principal, and operation type**, compare fingerprints securely, and re-verify permissions as required. Never include raw tokens, keys, account numbers, SQL errors, or internal transaction IDs in URLs, Problem Details, or logs.

After commit, the response and **Location/ETag** must point only to authorized resources; avoid building absolute URLs from client-controlled **Host/X-Forwarded-Host** headers (Host header poisoning). For personal data, typically set **Cache-Control: no-store** to keep shared caches or browsers from retaining sensitive data. **BOLA/IDOR** cannot be fixed simply by using hard-to-guess UUIDs.

## 9. Testing the Contract Right at the Commit Point

A unit test returning **CreatedOrder** proves DTO mapping, **not** that the database committed. To test transactions, use a real database or production-like environment; in-memory tests differing from production DBs can miss **deferred constraints, isolation semantics, triggers, and serialization behavior**.

| Scenario | Setup / Fault Injection | Required Evidence |
|---|---|---|
| Standard POST order creation | HTTP integration test + real DB | 201 + Location, order row and outbox committed, GET returns data |
| Validation failure before transaction | Request missing `cartId` | 400, no order/outbox created |
| Different tenant/owner | Tenant A JWT, Tenant B cart | 403/404 per contract, cart unchanged |
| Two concurrent requests on same cart | Concurrent barrier against primary DB | At most one order; cart not checked out twice |
| Unique/constraint failure at COMMIT | Deferred constraint or DB fault point | **No 201**; whole transaction rolled back when deterministic |
| Failure between order and outbox | Throw exception before commit | No "orphan" order or "orphan" event |
| Commit succeeds, client loses response | Proxy drops connection after commit | Retry with same key creates no second order or quota charge |
| Same key + different payload | Two POSTs with different bodies | 409/contract error, no exposure of other result |
| GET immediately after 201 | Route through real replica/cache | Matches read-after-write policy, no false 404 from lag |
| Stale `If-Match` | Two clients concurrently update same version | One commits, the other receives 412; version/ETag consistent |
| Outbox worker retries event | Consumer receives duplicate event | Consumer deduplicates; business effect happens at most once |
| Serialization failure after commit | Inject MessageConverter failure | Server logs/metrics detect it; client reconciles via operation ID |

Example HTTP contract test using **MockMvc**, assuming the project defines the GET order endpoint, Spring Security JWT fixture, and tenant-isolated database:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderCommitContractIT {
    @Autowired MockMvc mvc;

    @Test
    void createdOrderCanBeReadImmediately() throws Exception {
        UUID cart = fixtureOpenCartForCurrentActor();
        var result = mvc.perform(post("/v1/orders")
                .with(jwt().jwt(t -> t.subject("user-1")
                        .claim("tenant_id", "tenant-1"))
                        .authorities(
                                new SimpleGrantedAuthority("SCOPE_orders:write"),
                                new SimpleGrantedAuthority("SCOPE_orders:read")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"cartId\":\"" + cart + "\"}"))
            .andExpect(status().isCreated())
            .andExpect(header().exists("Location"))
            .andReturn();

        String location = result.getResponse().getHeader("Location");
        mvc.perform(get(location)
                .with(jwt().jwt(t -> t.subject("user-1")
                        .claim("tenant_id", "tenant-1"))
                        .authorities(
                                new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }
}
~~~

This is a **test skeleton**, not standalone runnable code: it requires `fixtureOpenCartForCurrentActor`, the GET endpoint, claims/scopes matching your issuer/audience, and test database setup. Mock JWT tests routing, **not production signature and token validation**. This sample verifies a request **after receiving 201**; to verify real commits, inspect rows from a **separate connection after the HTTP request**, rather than annotating the entire test with **@Transactional** and accidentally reading the test's own uncommitted data.

### 9.1. Testing Races and Commit Uncertainty

Trigger competing requests with a **barrier** (not sequential calls) on two independent transactions, then verify final order counts, versions, and outbox events. For deferred constraints, use a real DB engine/constraint: failures may appear only at commit, **not** on `saveAndFlush`. For failures between **DB processing COMMIT** and the client receiving the HTTP response, inject a fault at the proxy/network after commit and have the client retry with the same key and query the operation.

Do not conclude lost responses are solved just because a mock repository returned "success." Tests across gateways/proxies/replicas must cover **502/504s, load balancer routing, cache staleness, Location headers**, and SDK retries. Also measure rates of **committed-but-unacknowledged, idempotency replays, outbox lag, rollbacks, commit latency, and 409/412/503s**; avoid logging PII.

## 10. Exercise: Exactly When Can 201 Be Returned?

A **POST /v1/tickets** API accepts seat reservation requests. The server writes the booking to PostgreSQL and sends an event via Kafka for the payment system to process; clients may retry POST after a timeout. The system runs three replicas, and ticket GETs hit a read replica that typically lags by a few hundred milliseconds. Each seat can be held by only one active booking.

Tasks:

1. Decide between **201 and 202** when the booking is committed but unpaid; describe the corresponding status and URI.
2. Identify the **commit** point before constructing `Location`; explain why `saveAndFlush` is insufficient.
3. Design SQL/unique constraints or conditional updates preventing two requests from claiming the same seat.
4. Lay out **operation ID, Idempotency-Key, fingerprint**, and result records so a POST retry does not create a second booking.
5. Design an **outbox** so Kafka publish failures do not lose messages; explain how consumers deduplicate.
6. Resolve **404 after 201** caused by replica lag without leaking bookings belonging to other tenants.
7. Write at least six test cases including commit failure, concurrent booking, response-lost-after-commit, and stale conditional updates.

**Suggested direction:** You can return **201** for a committed **`PENDING_PAYMENT`** booking because the booking resource truly exists while payment is a downstream state—or **202 + `/v1/operations/{id}`** if only the task was accepted before creating the booking. Either choice is valid when **the contract accurately states what is durable**. Persist booking + outbox + idempotency result in the same transaction rather than publishing to Kafka and returning 201. Serve consistent GETs from the primary or via a consistency token while still checking owner/tenant. Timeouts do not prove the booking failed.

## 11. Checklist and References

- [ ] Responses **200/201/204** declare only outcomes confirmed per contract; **202** declares durable acceptance only.
- [ ] Service transactions **commit before** controllers construct responses; Spring proxy boundaries, rollback rules, and serialization behavior are well understood.
- [ ] **save/flush** is not confused with **commit**, and external side effects are not treated as part of the same ACID transaction.
- [ ] Clear boundaries exist for **uncertain commits** and **responses lost after commit**; retries never mint a new logical operation.
- [ ] Idempotency keys have scope, fingerprint, TTL, and stored committed results; the DB enforces business unique constraints.
- [ ] Outbox and consumer deduplication protect events; domain states do not prematurely promise downstream completion.
- [ ] **Location/ETag/If-Match** match resource/version and authorization; post-201 GETs have a read consistency policy.
- [ ] Tested against a real DB, deferred commit failures, races, replica lag, proxy/network drops, and cross-tenant isolation.

References: **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **Spring Transaction Management**, https://docs.spring.io/spring-framework/reference/data-access/transaction.html; **Spring Declarative Transaction Rollback**, https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html; **Spring MVC**, https://docs.spring.io/spring-framework/reference/web/webmvc.html; **Transactional Outbox Pattern**, https://microservices.io/patterns/data/transactional-outbox.html.

**Conclusion:** The HTTP contract must reflect **the commit point and consistency scope the server actually guarantees**. A local DB commit does not mean external systems have finished, and an HTTP timeout does not prove the transaction failed. Placing transactions properly, persisting operation identities, using an outbox, and protecting read-after-write enable APIs to respond honestly, prevent duplicates, and reconcile cleanly after failures.
