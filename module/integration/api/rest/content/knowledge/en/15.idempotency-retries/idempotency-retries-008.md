# Key Scope, Request Fingerprinting, and Detecting Improper Reuse

## 1. The Same Key Does Not Automatically Mean the Same Intent

Suppose a client calls **POST /api/v1/orders**. The database creates order **ord-501**, yet the connection drops before the client receives **201 Created**. The client retries with the same **Idempotency-Key**. The API must recognize this as a resubmission of the **same order-creation intent**, rather than creating **ord-502**.

Conversely, a client might accidentally reuse the first order's key for a different order. If the server blindly replays the old outcome, the client believes the new order was created; if it creates a new order, deduplication breaks. The problem hinges on three decisions:

1. **Key scope:** for which tenant, user, and operation kind is a key unique?
2. **Request fingerprint:** do two requests sharing a key carry the same business effect?
3. **Misuse detection:** when a key is bound to a different request, how does the API reject and explain it?

This lesson belongs to the **Idempotency and Retries** chapter of the **INTEGRATION_API_REST** module: designing REST APIs via resources, URIs, HTTP methods/codes, and data contracts; practicing idempotency, security, OpenAPI, and testing in Java/Spring.

After this lesson, you should be able to design key scopes, canonical fingerprints, atomic state persistence, distinguish valid retries from improper reuse, handle post-commit timeouts, and prove correctness through concurrent integration tests.

> Choices like **409 Conflict** for key mismatches and **48-hour** record retention are **conventions of this illustrative API**, not default rules enforced by every HTTP server. Design teams must publish consistent error codes, TTLs, and replay behaviors.

## 2. Starting From the HTTP Contract

Clients mint a fresh key for each **business intent** and preserve it across all retries of that intent.

~~~http
POST /api/v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: b0264990-ace7-4721-b420-c53dbf761d81

{
  "sku": "BOOK-42",
  "quantity": 2,
  "shippingAddressId": "addr-17"
}
~~~

First response upon successful creation:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/ord-501
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ord-501",
  "sku": "BOOK-42",
  "quantity": 2,
  "status": "PENDING"
}
~~~

Retrying with the **same key**, **same scope**, and **same fingerprint** returns the stored outcome—e.g., **201 Created** with the same **Location: /api/v1/orders/ord-501** and body. The system neither creates another order nor emits duplicate order-creation business events.

**Idempotency-Key does not turn POST into a default HTTP-idempotent method.** It is an additional contract between client and server; both sides must agree on key rules, scope, retention, and conflict semantics.

## 3. Scope: Whose Key Is It and For Which Operation?

Storing **key → response** in a single flat table risks letting two tenants with matching key strings receive each other's outcomes. A key could also collide across different operations like payments, refunds, or shipments.

This lesson's contract defines:

~~~text
idempotencyIdentity = (
    authenticatedTenantId,
    operationId,
    idempotencyKey
)

operationId = "orders.create.v1"
~~~

Examples:

| Scope | Conclusion |
| --- | --- |
| **(T1, orders.create.v1, K-001)** | One intent under T1 to create an order |
| **(T2, orders.create.v1, K-001)** | Different scope; never replays T1's outcome |
| **(T1, shipments.create.v1, K-001)** | Different operation; never replays order creation |
| **(T1, orders.create.v1, K-001)** second call | Same scope; must compare fingerprints |

**authenticatedTenantId** must come from a verified principal/token or checked membership. Never trust a client-supplied tenant field in the request body to look up idempotency records.

### Scoping by Tenant vs. Principal

If a human user creates an order and a service account in the same tenant is allowed to retry on their behalf, **tenant-level** scoping may suit better than access-token or user-ID scoping. Conversely, if two users in one tenant must never view each other's data, include ownership boundaries in the scope or enforce strict authorization checks during lookup/replay.

**Scope does not replace authorization.** A matching key is not an access pass: the server must check whether the **current** caller is authorized to create/view outcomes in that scope, particularly after permissions are revoked.

### Avoid Blindly Coupling to Raw URLs

**POST /v1/orders** and **POST /api/v1/orders** might route to the same operation behind a reverse proxy. If scope derives from raw unnormalized URLs, a client retrying via an alternate path could be treated as a new command. Using a **server-defined `operationId`** keeps contracts stable across gateway changes.

Conversely, **staging** and **production** must maintain isolated idempotency scopes/stores; never share records merely because URLs or keys match. When upgrading API versions alters operation semantics, update `operationId`/version so old keys cannot accidentally bind incompatible commands.

## 4. Fingerprint: Identifying Business Meaning, Not Raw JSON Bytes

A **fingerprint** is a server-computed digest of the fields governing the request's effect. For order creation, outcome-affecting inputs include:

- **sku** after contract normalization.
- **quantity**.
- **shippingAddressId**.
- Any other relevant inputs: **couponCode**, **currency**, delivery option, query parameters, or business-significant headers.

These two bodies can be equivalent because JSON property ordering carries no semantic difference:

~~~json
{"sku":"BOOK-42","quantity":2,"shippingAddressId":"addr-17"}
~~~

~~~json
{"shippingAddressId":"addr-17","quantity":2,"sku":"BOOK-42"}
~~~

Hashing **raw HTTP body bytes** directly produces unnecessary mismatches. Better flow: **parse JSON → validate into typed DTO → normalize per execution rules → canonical serialize → hash**.

| Request Change | How Should Fingerprint Behave? | Why |
| --- | --- | --- |
| Reordering JSON keys or adding whitespace | **Identical** | JSON object meaning unchanged |
| Changing quantity from 2 to 3 | **Different** | Alters order quantity |
| Changing `shippingAddressId` | **Different** | Alters delivery destination |
| Changing SKU `book-42` to `BOOK-42` | **Possibly identical** | Only if business logic truly normalizes SKUs case-insensitively |
| Changing an active `couponCode` | **Different** | Alters pricing/discount |
| Changing trace ID, retry timestamp, or access token | **Usually identical** | Does not alter business intent |
| Adding unsupported extra JSON fields | **Reject per schema** | Never silently ignore input the client thinks matters |

**Critical invariant:** canonicalization must **match persistence logic**. If the fingerprint treats two SKUs as identical while the service stores them distinctly, the hash fails to reflect the effect. Never over-normalize: array order, casing, or whitespace may be meaningful for certain resources.

### API Fingerprints Need Versioning

Suppose an API adds **deliveryMethod** in a new release. In-flight keys within the TTL lacking that field could look mismatched if a new deployment changes canonical serialization.

Store **`fingerprintVersion`** (e.g., `1`), keeping the old algorithm for retries of existing keys and using the new version for fresh keys. Test canonicalization changes across rolling deployments as contract changes, not trivial refactors.

## 5. Improper Reuse: Block Before Running Business Logic

Client keeps the same key yet changes quantity:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: b0264990-ace7-4721-b420-c53dbf761d81

{
  "sku": "BOOK-42",
  "quantity": 3,
  "shippingAddressId": "addr-17"
}
~~~

This illustrative API returns **409 Conflict** with a Problem Details payload and stable code:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/idempotency-key-reused",
  "title": "Idempotency key reused",
  "status": 409,
  "detail": "This key is already associated with a request having different business content.",
  "code": "IDEMPOTENCY_KEY_REUSED"
}
~~~

Some APIs use **422** for this scenario; choose one code and document it consistently. Here we use **409** to denote scoped key conflicts cleanly and testably.

**Never execute the new command and never replay the prior 201 when fingerprints differ.** Replaying the old outcome misleads the client into thinking quantity=3 was created; creating a new order breaks idempotency.

### Distinguishing Mismatches From In-Progress States

| Scope/Key | Fingerprint | Record | Response / Behavior |
| --- | --- | --- | --- |
| Absent | Valid | None | Claim, create, and store outcome |
| Present | Match | **COMPLETED** | Replay 201, Location, and body |
| Present | Mismatch | **COMPLETED** | **409 IDEMPOTENCY_KEY_REUSED** |
| Present | Match | **IN_PROGRESS** | Bounded wait or **409 IDEMPOTENCY_IN_PROGRESS** per contract |
| Present | Mismatch | **IN_PROGRESS** | **409 IDEMPOTENCY_KEY_REUSED** |
| Fresh key | Any valid | Absent in that scope | New intent; still enforce business uniqueness |
| Identical key string, different scope | Any | Independent record | Never replay across tenants/operations |

If returning **409 IN_PROGRESS**, consider adding **Retry-After** so the client retries with the same key/payload after backoff. **409 KEY_REUSED is never a signal to blindly retry**; the client must inspect key, payload, and user intent.

## 6. The Claim Point Must Be Atomic

Requests sharing a key can arrive at two API pods simultaneously. Code like this has a race condition:

~~~text
if key does not exist:
    createOrder()
    saveKey()
~~~

Both pods see the key absent and create two orders. Proper implementation requires a **unique constraint or atomic claim** at the authoritative datastore—never an in-JVM cache or lock.

Illustrative PostgreSQL table:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id         VARCHAR(80) NOT NULL,
    operation_id      VARCHAR(100) NOT NULL,
    idem_key          VARCHAR(120) NOT NULL,
    fingerprint_ver   INTEGER NOT NULL,
    request_hash      CHAR(64) NOT NULL,
    state             VARCHAR(20) NOT NULL,
    http_status       INTEGER,
    response_location TEXT,
    response_json     TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, operation_id, idem_key)
);
~~~

Primary key **(tenant_id, operation_id, idem_key)** mirrors the exact scope defined in Section 3. For finer user/account boundaries, expand the schema to match your policy.

Claiming via PostgreSQL SQL:

~~~sql
INSERT INTO idempotency_records (
    tenant_id, operation_id, idem_key,
    fingerprint_ver, request_hash, state, expires_at
) VALUES (
    :tenant, 'orders.create.v1', :key,
    1, :hash, 'IN_PROGRESS', NOW() + INTERVAL '48 hours'
)
ON CONFLICT (tenant_id, operation_id, idem_key)
DO NOTHING;
~~~

- If **1 row** is inserted, this request won execution ownership.
- If **0 rows** are inserted, the scope/key already exists: read the committed fingerprint/state and branch per Section 5.
- On database error/timeout, **never assume the claim succeeded**.

### Single Transaction for Order, Outbox, and Outcome

If order creation is a short synchronous transaction in the same database, group all three effects into **one transaction**:

~~~text
BEGIN TRANSACTION
  Claim key via unique insert.
  If key already exists: compare fingerprint/state; do not create order.

  If claim succeeded:
    INSERT order.
    INSERT OrderCreated outbox event.
    UPDATE idempotency_records
      SET state = COMPLETED,
          http_status = 201,
          response_location = ...,
          response_json = ...
COMMIT TRANSACTION
~~~

Thus **order, outbox, and response mapping commit or roll back atomically**. If the HTTP response drops post-commit, retries read the original result. Never write the order first and persist the idempotency record in a separate transaction.

Under **PostgreSQL READ COMMITTED**, a request contending on a unique key waits for the competing transaction to finish; when the claim inserts zero rows, the **subsequent SELECT** sees the committed record. On other isolation levels or databases, verify snapshot/locking semantics and transaction retry rules.

**IN_PROGRESS:** in a short single-transaction model, this state is usually invisible between commits. If long-running jobs require **committing the claim upfront**, add leases/owner tokens, timeouts, reconcilers, and fencing so two workers never run concurrently. Never apply the short-transaction pattern without recovery to multi-hour workflows.

### Systems Outside the Transaction

If order creation calls a payment gateway or dispatches webhooks, DB transactions cannot roll back external side effects. Use **transactional outboxes**, event IDs, partner idempotency, and reconciliation. Protect **one business effect**, not merely one row in `orders`.

## 7. Java: Computing Fingerprints Over Normalized Data

Example request DTO in Java 17+:

~~~java
public record CreateOrderRequest(
    @NotBlank String sku,
    @Min(1) int quantity,
    @NotBlank String shippingAddressId
) {}
~~~

The hash function below ignores raw JSON property order because it operates on a **parsed, validated DTO**. Canonicalization encodes each string in Base64url to eliminate delimiter ambiguities.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Locale;

public final class OrderFingerprint {
    private OrderFingerprint() {}

    private static String encode(String value) {
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(value.getBytes(StandardCharsets.UTF_8));
    }

    public static String calculate(CreateOrderRequest request) {
        String normalizedSku =
            request.sku().trim().toUpperCase(Locale.ROOT);

        String canonical = String.join("\n",
            "orders.create.fp.v1",
            encode(normalizedSku),
            Integer.toString(request.quantity()),
            encode(request.shippingAddressId()));

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
~~~

This sample is sound only if **`OrderService` persists SKUs using the exact same normalization rules**, and **every order-affecting input** appears in the canonical string. If adding coupons, currency, or delivery options, update the fingerprint and increment its version. For nested payloads, define and test a formal canonical serialization—never splice raw JSON strings.

Hashing aids compact comparison; it **does not encrypt content**. Low-entropy inputs remain vulnerable to guessing if leaked; restrict table read access, avoid carelessly logging raw payloads/hashes, and follow data-protection rules.

## 8. Spring: Separating HTTP, Claiming, and Transactions

### 8.1. Service (Abstraction Illustration)

~~~java
public record StoredAttempt(
    String fingerprint,
    String state,
    int status,
    String location,
    String responseJson
) {}

public record CreateOrderResult(
    int status,
    String location,
    String responseJson
) {}

@Service
public class CreateOrderService {
    private final IdempotencyStore attempts;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    // Constructor injection omitted.

    @Transactional
    public CreateOrderResult create(
            String authorizedTenant, String key,
            CreateOrderRequest request) {

        String operation = "orders.create.v1";
        String hash = OrderFingerprint.calculate(request);

        boolean claimed = attempts.claimIfAbsent(
            authorizedTenant, operation, key, hash, 1);

        if (!claimed) {
            StoredAttempt old = attempts.loadCommitted(
                authorizedTenant, operation, key);

            if (!old.fingerprint().equals(hash)) {
                throw new IdempotencyKeyReusedException();
            }
            if (!"COMPLETED".equals(old.state())) {
                throw new IdempotencyInProgressException();
            }
            return new CreateOrderResult(
                old.status(), old.location(), old.responseJson());
        }

        Order order = orders.insertAuthorized(
            authorizedTenant, request);
        outbox.insertOrderCreated(order.id());

        String location = "/api/v1/orders/" + order.id();
        String responseJson = serializeCreateResponse(order);

        attempts.markCompleted(
            authorizedTenant, operation, key,
            201, location, responseJson);

        return new CreateOrderResult(
            201, location, responseJson);
    }
}
~~~

**`IdempotencyStore`, `OrderRepository`, `OutboxRepository`, `Order`, and `serializeCreateResponse` are application-defined components**; this example focuses on the algorithm. `IdempotencyStore` must implement atomic claiming per Section 6 **in the exact same real transaction** as order and outbox writes—never three independent calls to separate databases with no shared transaction.

When a key already exists, check **`fingerprint_ver`** on the stored row to apply that version's algorithm. External-service effects require outboxes/workflows and downstream deduplication rather than relying on DB rollback.

### 8.2. Controller

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final CreateOrderService service;
    private final TenantAccess tenantAccess;

    // Constructor injection omitted.

    @PostMapping
    public ResponseEntity<String> create(
            @RequestHeader(
                value = "Idempotency-Key", required = false) String key,
            @Valid @RequestBody CreateOrderRequest request,
            Authentication authentication) {

        if (key == null || !key.matches("[A-Za-z0-9_-]{8,120}")) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Idempotency-Key is missing or malformed");
        }

        String tenant =
            tenantAccess.authorizedTenantId(authentication);
        CreateOrderResult result = service.create(tenant, key, request);

        return ResponseEntity.status(result.status())
            .location(URI.create(result.location()))
            .contentType(MediaType.APPLICATION_JSON)
            .cacheControl(CacheControl.noStore())
            .body(result.responseJson());
    }
}
~~~

This sample enforces a length-bounded key pattern; UUIDs work well too. In real projects, add Spring MVC/Security/Validation imports, JSON DTO configs, transactions, Problem Details, and rules rejecting **duplicate headers**. Never read tenants from unauthenticated inputs or treat keys as authorization tokens.

### 8.3. Two Distinct 409 Errors

~~~java
@RestControllerAdvice
public class IdempotencyErrorHandler {

    @ExceptionHandler(IdempotencyKeyReusedException.class)
    ResponseEntity<ProblemDetail> reused() {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "Key already used for a request with different content.");
        p.setType(URI.create(
            "https://api.example.com/problems/idempotency-key-reused"));
        p.setProperty("code", "IDEMPOTENCY_KEY_REUSED");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(p);
    }

    @ExceptionHandler(IdempotencyInProgressException.class)
    ResponseEntity<ProblemDetail> inProgress() {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "A request with this key is still being processed.");
        p.setType(URI.create(
            "https://api.example.com/problems/idempotency-in-progress"));
        p.setProperty("code", "IDEMPOTENCY_IN_PROGRESS");
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .header("Retry-After", "2")
            .body(p);
    }
}
~~~

In Spring Boot, verify serializer/exception handling emits **`application/problem+json`** while ensuring error payloads never leak stored fingerprints, prior request content, or other tenants' data. Two distinct **`code`** values tell clients **`IN_PROGRESS` can be retried per contract**, whereas **`KEY_REUSED` requires fixing intent/key** rather than blind retrying.

## 9. TTL, Timeouts, and Rolling Deployments

If the server retains records for **48 hours**, retries with the same key inside that window retrieve the outcome. Once records expire and get purged, the server **may no longer recognize the old command**; resending POST risks creating a duplicate order.

Size TTL based on offline client durations, job timeouts, retry windows, and duplication severity. Payments and refunds often need a **unique business reference** outliving the idempotency cache TTL.

Every failure mode needs a defined path:

| Incident | Handling |
| --- | --- |
| Order committed, HTTP response lost | Retry same scope/key retrieves committed outcome |
| Transaction rolled back pre-commit | Neither order nor false completed result written; safe to retry |
| Client sends old key post-TTL | Per contract; requires business reference/reconciliation if duplicates are unacceptable |
| `IN_PROGRESS` record lingers too long | Reconciler/lease/fencing; never delete casually while execution is unknown |
| Rolling deploy changes fingerprint algorithm | Use stored **`fingerprint_ver`** for existing keys |
| Stored result holds data user lost access to | Enforce current authorization before replaying |
| Client swaps key after timeout | May form a new intent; query status before creating |

**A 5xx after POST does not prove the DB did not commit.** The fault could occur while closing the socket or serializing the response. Clients should retry with the same key per policy or query the business reference/operation status when uncertain.

## 10. Testing Scope and Fingerprints Thoroughly

### 10.1. MockMvc: Same Key with Altered Quantity

~~~java
@Test
void sameKeyDifferentQuantityReturnsConflict() throws Exception {
    String key = "test-intent-0001";
    String first = """
        {"sku":"BOOK-42","quantity":2,"shippingAddressId":"addr-17"}
        """;
    String changed = """
        {"sku":"BOOK-42","quantity":3,"shippingAddressId":"addr-17"}
        """;

    MvcResult result = mockMvc.perform(post("/api/v1/orders")
            .header("Idempotency-Key", key)
            .contentType(MediaType.APPLICATION_JSON)
            .content(first))
        .andExpect(status().isCreated())
        .andExpect(header().exists("Location"))
        .andReturn();

    mockMvc.perform(post("/api/v1/orders")
            .header("Idempotency-Key", key)
            .contentType(MediaType.APPLICATION_JSON)
            .content(changed))
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.code")
            .value("IDEMPOTENCY_KEY_REUSED"));

    String uri = result.getResponse().getHeader("Location");

    mockMvc.perform(get(uri))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.quantity").value(2));
}
~~~

This test assumes a GET endpoint, test fixtures, and an authorized principal in that tenant. Always assert **database row counts** and **outbox events** too; merely reading the first order does not prove no extra order was inserted.

### 10.2. Test Matrix

| Scenario | Evidence |
| --- | --- |
| New key, valid request | 201 + Location + exactly one order/outbox |
| Same scope/key, reordered JSON fields | Replays same order, creates no duplicate |
| Same scope/key, changed quantity | 409 KEY_REUSED, creates no duplicate |
| Same scope/key, changed `shippingAddressId` | 409 KEY_REUSED |
| Same payload, **new key** | New intent; creates second order if business rules allow |
| Same key string, **different tenant** | No cross-tenant replay; authz and business uniqueness still apply |
| Same key string, **different operation** | Independent scopes per contract |
| Two concurrent requests, same key/payload | One commit; replay or valid in-progress response |
| Two concurrent requests, same key, different payloads | One wins; other rejected as mismatch |
| Commit succeeds, 201 response lost | Retry gets original Location, creates no duplicate |
| Failure pre-commit | Clean rollback |
| TTL expired or prolonged offline client | Follows policy; reconciliation works |
| Fingerprint version upgraded after deploy | Old keys still checked using stored version |
| Missing or duplicate `Idempotency-Key` headers | 400/validation per contract |
| Permissions revoked before retry | Never replays unauthorized data |

### 10.3. Concurrency Tests Require a Real Database

Use a PostgreSQL Testcontainer or equivalent real DB, firing **two requests sharing scope/key** from two threads synchronized by a barrier—ideally against **two API instances**. Assert:

~~~text
SELECT COUNT(*)
FROM idempotency_records
WHERE tenant_id = :tenant AND operation_id = :op
  AND idem_key = :key;

Expected: 1

SELECT COUNT(*) FROM orders WHERE create_intent_ref = :intent;
Expected: 1 (if table carries a business intent reference)

SELECT COUNT(*) FROM outbox WHERE event_key = :intent;
Expected: 1
~~~

If `orders` lacks `create_intent_ref`, cross-check order IDs linked to the idempotency record and verify no second order originated from the pair. Never stop at sequential **201 then 201 replay** tests: a check-then-insert bug passes every sequential test while creating duplicates under concurrent load.

## 11. OpenAPI and Client Guidance

Condensed OpenAPI 3.1 excerpt:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/v1/orders:
    post:
      operationId: createOrder
      summary: Create an order with Idempotency-Key
      description: >
        Use a fresh key per intent and preserve it on retries.
        Scope: authenticated tenant + orders.create.v1 + key.
        Same key and fingerprint once completed: replays 201.
        Same key with different business request: 409 KEY_REUSED.
        Illustrative retention: 48 hours.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 120
            pattern: '^[A-Za-z0-9_-]+$'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [sku, quantity, shippingAddressId]
              properties:
                sku: { type: string, minLength: 1 }
                quantity: { type: integer, minimum: 1 }
                shippingAddressId: { type: string, minLength: 1 }
      responses:
        '201':
          description: Created successfully or replayed stored creation outcome
          headers:
            Location:
              schema: { type: string, format: uri-reference }
          content:
            application/json:
              schema:
                type: object
                required: [id, sku, quantity, status]
                properties:
                  id: { type: string }
                  sku: { type: string }
                  quantity: { type: integer }
                  status: { type: string }
        '400':
          description: Invalid request or key
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '409':
          description: KEY_REUSED or IN_PROGRESS; distinguished by code
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type: { type: string, format: uri-reference }
                  status: { type: integer, const: 409 }
                  detail: { type: string }
                  code:
                    type: string
                    enum: [IDEMPOTENCY_KEY_REUSED, IDEMPOTENCY_IN_PROGRESS]
~~~

Add security schemes, 429/5xx responses, and real schemas before shipping. When clients retry on **IN_PROGRESS**, keep the **exact same key and payload**, use backoff and overall limits—never mint a new key just to "escape" a conflict. On `KEY_REUSED`, halt and inspect whether a **new intent** accidentally reused an old key.

## 12. Security and Monitoring Improper Reuse

Keys should carry high entropy, such as random UUIDs; **never embed passwords, emails, card numbers, tokens, or PII**. Keys do not replace authorization; verify permissions before querying/replaying outcomes.

Operationally, monitor replay counts, **KEY_REUSED** and **IN_PROGRESS** rates, processing latencies, records nearing TTL, and concurrent claim failures. A spike in **KEY_REUSED** can signal broken SDK key generation, frontend reuse across distinct purchases, rolling-deploy canonicalization drift, or abuse.

Never place raw keys/payloads in **metric labels**, which creates high cardinality and data leaks; for incident debugging logs, apply access controls, masking/HMAC, and retention limits. Because **`response_json`** stored in the database may contain customer data, secure and purge it per policy.

## 13. Hands-On Exercise: Idempotent Refunds

An API **POST /api/v1/refund-requests** accepts:

~~~json
{
  "paymentId": "pay-892",
  "amountMinor": 250000,
  "currency": "VND",
  "reasonCode": "DUPLICATE_PAYMENT"
}
~~~

Requirements: two service accounts in the same tenant may retry the same intent if authorized; altering `amountMinor` or `reasonCode` under the same key must be rejected; partner refund execution must never duplicate.

Complete the following:

1. Define scope: tenant/account, operation **`refunds.create.v1`**, key; explain why `paymentId` belongs in the fingerprint or scope.
2. Write a versioned canonical DTO and fingerprint covering currency, `amountMinor`, and every refund-affecting field.
3. Build a decision matrix for fresh key, same key/fingerprint, same key/different fingerprint, in-progress, and cross-tenant.
4. Write HTTP transcripts for initial success, valid retry, and mismatch. If refunds run asynchronously, explain when to use **202 Accepted** with an operation resource instead of 201.
5. Design unique constraints, transactions, outbox, payment-gateway idempotency, and reconciliation.
6. Write Spring controller/service, Problem Details, and at least **8 tests**: concurrent claim, changed amount, changed reason, cross-tenant, lost response, expired TTL, new fingerprint version rollout, and revoked permission.
7. Choose retention duration based on financial risk; define business references preventing post-TTL duplicates.

**Deliverables:** HTTP contract, scope/fingerprint spec, state diagram, Spring code, SQL schema, test matrix, and a short ADR covering durability, cost, and security.

## 14. Summary

An endpoint using `Idempotency-Key` is safe only when all three pillars hold:

- **Proper scope:** binds keys to authenticated business principals and operations.
- **Proper fingerprint:** replays only when the request carries identical meaning; catches and blocks altered requests.
- **Atomic commit:** ensures at most one business effect and one retrievable outcome on retry, even when initial responses are lost.

**Never equate "same key string" with "same intent".** Defining scopes, comparing fingerprints, and testing concurrency allow APIs to separate valid retries from improper reuse—preventing duplicates, dropped operations, and data leaks.
