# Preventing Duplicate Order Creation and Simulating Post-Commit Timeouts

In a REST API, a `POST /orders` operation can **succeed on the server** yet **appear to fail from the client's perspective**. For instance, the database already executed `COMMIT` for the order, but the network connection dropped before the browser received `201 Created`. If the client retries the exact same request and the server lacks deduplication, the system creates two orders for a single purchase intent.

This exercise belongs to the **Integrated Exercises** chapter of the **INTEGRATION_API_REST** module. You will build a Java/Spring API using semantically accurate resources/URIs and HTTP status codes, define an `Idempotency-Key` contract, persist data in PostgreSQL transactions, enforce tenant authorization, simulate timeouts **after commit**, and write tests proving the critical invariant: **multiple HTTP attempts may arrive, but only one committed business outcome exists**.

This is an end-to-end exercise. Code snippets emphasize invariants, contracts, and failure points. When applying to a real project, add imports, security configuration, fixtures, and domain types described below. Never run examples against real orders or live payments without testing.

## 1. Context and Problem Requirements

A store exposes an order-creation endpoint per tenant:

```http
POST /api/tenants/{tenantId}/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: order-req-20261118-001
Content-Type: application/json

{
  "customerId": "11111111-1111-4111-8111-111111111111",
  "items": [
    {"sku": "BOOK-JAVA", "quantity": 2},
    {"sku": "PEN-01", "quantity": 1}
  ]
}
```

**Initial creation result:**

```http
HTTP/1.1 201 Created
Location: /api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/orders/22222222-2222-4222-8222-222222222222
Content-Type: application/json

{
  "id": "22222222-2222-4222-8222-222222222222",
  "status": "CREATED"
}
```

**When the client retries with the same key, same identity, same tenant, and same payload**, the server must return the stored outcome of the previous operation **without INSERTing another order**. This exercise replays `201 Created`, `Location`, and the stored JSON body. An optional header such as `Idempotency-Replayed: true` can aid debugging, but must not be treated as proof of business correctness.

If the same key scope is reused with a different payload, the server returns `409 Conflict` and creates no new order.

### 1.1. Invariants to Protect

| ID | Invariant | How to prove |
|---|---|---|
| INV-01 | One order-creation intent has one committed business outcome | Unique constraint and DB query after retry |
| INV-02 | Order and idempotency result record are committed **atomically** | Fault before commit: both roll back |
| INV-03 | Post-commit timeout does not cause the server to recreate the order | Fault injection and replay with same key |
| INV-04 | Two parallel requests with the same key do not create two orders | Concurrent integration test |
| INV-05 | Same key with different payload never reuses old result | `409`, DB unchanged |
| INV-06 | Key and order of tenant A grant no read access to tenant B | Authorization test before lookup/replay |
| INV-07 | Every retry follows the same contract semantics | Preserves committed `status`, `Location`, and body |
| INV-08 | Ambiguous failure must not be assumed "not created" | Query operation or perform idempotent retry |

To test accurately, distinguish **HTTP request attempt**, **business operation**, **database transaction**, **commit**, and **response delivery**. They do not have a one-to-one mapping in all scenarios.

## 2. Why Does POST Need `Idempotency-Key`?

`GET` and `PUT` are idempotent under HTTP semantics when implemented per contract; `POST` generally carries no such guarantee. Two `POST /orders` calls with identical JSON could be two legitimate orders if a user intentionally buys twice. Thus the server must **never arbitrarily treat identical payloads as duplicates**.

`Idempotency-Key` is how a client states: "Requests carrying this key are attempts of **the same business intent**." The key must be generated when an operation starts and **kept unchanged across retries of that operation**. If the user genuinely wants a second order, the client uses a new key.

Uniqueness key definition in this exercise:

```text
(tenant_id, actor_subject, operation, idempotency_key)
```

Here `operation` is a stable identifier `orders.create.v1`, independent of instance or pod URLs. `actor_subject` comes from the authenticated identity, never trusting a client-asserted `X-User-Id`. Service-account integrations may key by `client_id` instead of user, provided the policy is documented and consistent across versions.

### 2.1. Cases That Must Not Be Merged

| Request | Tenant/actor/operation/key | Payload | Expected |
|---|---|---|---|
| A1: initial order | Same scope, `key-1` | P1 | Create order O1 |
| A2: retry of A1 | Same scope, `key-1` | P1 | Replay O1 |
| A3: improper key reuse | Same scope, `key-1` | P2 | `409 Conflict` |
| A4: genuinely new order | Same scope, `key-2` | P1 | Create order O2 |
| B1: tenant B uses `key-1` | Different tenant | P1 | Independent operation after authorization |
| C1: different actor uses `key-1` | Different actor, same tenant | P1 | Independent operation per this exercise after authorization |
| A5: retry after client timeout | Same scope, `key-1` | P1 | Replay O1 even though first response was lost |

Document the key scope explicitly. Some APIs scope keys by tenant + service client instead of per actor; changing scope across versions without migration can cause V1/V2 retries to produce duplicate effects.

### 2.2. Key Retention Window

This exercise assumes retaining idempotency records for **at least 24 hours** to cover typical retries. That is an illustrative choice, not a universal standard. For payments, critical orders, or long-offline clients, determine retention based on risk and contract.

Never purge keys too early and let old retries create new orders. When cleaning up expired records, decide whether business outcomes still retain a stable reference key for lookup and deduplication. Cleanup schedules must be tested and operated independently.

## 3. Timeline: Timeout Occurs After Commit

The primary failure mode to simulate is:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant API as Orders REST API
    participant DB as PostgreSQL
    C->>API: POST /orders + Idempotency-Key K
    API->>DB: BEGIN
    API->>DB: INSERT idempotency(K, PROCESSING)
    API->>DB: INSERT order O1 + order_items
    API->>DB: UPDATE idempotency(K, COMPLETED, 201, O1)
    API->>DB: COMMIT
    DB-->>API: Commit succeeded
    Note over API,C: Network drops / response delayed past deadline
    API--xC: 201 response lost
    C->>API: Retry POST /orders, same key K and old payload
    API->>DB: SELECT idempotency(K)
    DB-->>API: COMPLETED + stored response
    API-->>C: 201 Created, Location O1, same body
```

Fundamental truth: **network failures after commit happen outside the database transaction**. The DB cannot roll back just because the client stopped waiting; the client cannot infer "the server did nothing" from a timeout.

Conversely, if a crash happens **before commit**, both the order record and the idempotency record roll back together. A subsequent retry becomes the first creation, leaving still only one committed order.

### 3.1. Why Not Just Check for an Existing Order by Customer?

A customer may intentionally place multiple orders with the same items. Using `customerId + sku` as a unique key blocks legitimate purchases. Meanwhile, running `SELECT` to look up matching bodies and then `INSERT` if missing is a check-then-act race: two concurrent requests both see nothing and both insert.

Idempotency requires a **stable client-supplied operation identity** and a **database unique constraint** to guarantee concurrency safety.

## 4. Designing the API Contract Before Coding

### 4.1. Request

```http
POST /api/tenants/{tenantId}/orders
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: <opaque-client-generated-key>
```

Proposed rules for the exercise:

- `Idempotency-Key` is required on order creation; missing key returns `400 Bad Request`.
- Key length is 8–128 characters, restricted to a published ASCII subset (e.g., alphanumeric, `-`, `_`, `.`); must contain no personal data or secrets.
- Backend takes tenant from path, yet verifies the actor holds `orders:create` permission for that tenant.
- Payload is validated: valid `customerId` belonging to tenant, non-empty `items` up to 50 elements; `sku` and `quantity` within limits.
- All retries using **the same key** must carry equivalent business content under canonicalization rules; differing payload returns `409`.
- A completed key is replayable only within the published retention window.
- Server never trusts prior results from a key belonging to another tenant, actor, or operation.

### 4.2. Responses and Error Codes

| Situation | HTTP | Side effect |
|---|---|---|
| New order created successfully | `201 Created` + `Location` + order body | One order and one idempotency record |
| Retry of completed key+payload | Replay `201` + `Location` + stored body | No extra order/items |
| Same key, different payload | `409 Conflict` | Prior order untouched |
| Missing or invalid key | `400 Bad Request` | No order created |
| Invalid payload | `400` per sample contract | No business write |
| Unauthenticated | `401 Unauthorized` | No private query/replay |
| Missing tenant or customer permission | `403/404` per policy | No order created or leaked |
| Concurrent operation holding unique lock too long | Retryable error per policy (e.g., `503` + `Retry-After`) | No extra order created |
| DB failure before commit | `5xx` if server can still respond | Transaction rolls back |
| Client timeout after commit | Client receives no response | Order already exists; retry with same key replays |

This exercise replays `201`. Another API may choose `200` for replays, but must document and test it consistently without varying status per pod. When returning `Location`, the URI must point to an existing resource, and every `GET` still requires tenant/owner authorization.

### 4.3. Compact OpenAPI Spec

```yaml
openapi: 3.1.0
info:
  title: Orders API - Idempotent creation exercise
  version: "1.0"
paths:
  /api/tenants/{tenantId}/orders:
    post:
      summary: Create an order exactly once per idempotency operation
      operationId: createOrder
      security:
        - bearerAuth: []
      parameters:
        - name: tenantId
          in: path
          required: true
          schema:
            type: string
            format: uuid
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrderRequest"
      responses:
        "201":
          description: Created or replayed response for same operation
          headers:
            Location:
              description: URI of the created order
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderCreated"
        "400":
          description: Invalid key or request
        "401":
          description: Authentication required
        "403":
          description: Insufficient privileges
        "409":
          description: Key reused for different payload
        "503":
          description: Temporary unavailability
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
      properties:
        customerId:
          type: string
          format: uuid
        items:
          type: array
          minItems: 1
          maxItems: 50
          items:
            type: object
            required: [sku, quantity]
            properties:
              sku:
                type: string
              quantity:
                type: integer
                minimum: 1
    OrderCreated:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [CREATED]
```

OpenAPI only describes the contract's shape; **it cannot prove database transactions, concurrency safety, or idempotency**. Those must be tested separately.

## 5. PostgreSQL Schema and Atomic Boundary

We use three tables in a single database:

```sql
CREATE TABLE orders (
    id             uuid PRIMARY KEY,
    tenant_id      uuid NOT NULL,
    customer_id    uuid NOT NULL,
    status         text NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_order_status CHECK (status IN ('CREATED', 'CANCELLED'))
);

CREATE TABLE order_items (
    order_id       uuid NOT NULL REFERENCES orders(id),
    line_no        integer NOT NULL,
    sku            text NOT NULL,
    quantity       integer NOT NULL,
    PRIMARY KEY (order_id, line_no),
    CONSTRAINT ck_item_quantity CHECK (quantity > 0)
);

CREATE TABLE idempotency_records (
    tenant_id         uuid NOT NULL,
    actor_subject     text NOT NULL,
    operation         text NOT NULL,
    idem_key          text NOT NULL,
    request_hash      varchar(64) NOT NULL,
    state             text NOT NULL,
    order_id          uuid REFERENCES orders(id),
    response_status   integer,
    response_location text,
    response_body     text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    expires_at        timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, actor_subject, operation, idem_key),
    CONSTRAINT ck_idempotency_state
        CHECK (state IN ('PROCESSING', 'COMPLETED'))
);

CREATE INDEX idx_idempotency_expiry
    ON idempotency_records (expires_at);
```

**Critical design point:** the `PROCESSING` row, order, items, and `COMPLETED` response are all written **within the same transaction**. Thus `PROCESSING` is only an **uncommitted** intermediate state, never a state observable in the database after a successful transaction. If the process crashes before commit, everything rolls back together.

Do not mark `order_id NOT NULL` or `response_body NOT NULL` on `idempotency_records` when the code inserts `PROCESSING` first and updates to `COMPLETED` later in the same transaction. In a hardened system you can add state-dependent CHECK constraints to prevent committing an incomplete `PROCESSING` row; test those constraints with the write path.

This schema is minimal for the exercise. Production typically requires customer/tenant foreign keys, price snapshots, inventory validation, audit trails, security metadata, realistic indexes, and custom lifecycle rules. Creating an order **does not automatically mean** payment or inventory reservation succeeded.

### 5.1. The Most Important Unique Constraint

Primary key `(tenant_id, actor_subject, operation, idem_key)` ensures at most one record within the same scope. It acts as the synchronization point across **multiple threads, instances, and pods** sharing the database.

Never replace this with:

```java
if (!idempotencyRepository.existsByKey(key)) {
    orderRepository.save(newOrder);
}
```

Two requests concurrently reading "does not exist" can still both insert orders. A DB unique constraint is the final safeguard for concurrent execution.

## 6. SQL Processing Flow Without a Dual-Write Gap

Recommended `READ COMMITTED` transaction flow for PostgreSQL:

1. Validate request, authenticate actor, and check tenant/customer permissions.
2. Compute canonical payload hash using a fixed canonicalization scheme.
3. Attempt to **claim the key** via `INSERT ... ON CONFLICT DO NOTHING`.
4. If claim succeeds: INSERT order + items, build response, and UPDATE the record to `COMPLETED` in the **same transaction**, then COMMIT.
5. If claim fails: SELECT the committed record for that key, compare hashes, and either replay or return `409`.
6. The controller starts building and sending the HTTP response **only after the service transaction has finished**.

### 6.1. Claim the Key First

```sql
INSERT INTO idempotency_records (
    tenant_id,
    actor_subject,
    operation,
    idem_key,
    request_hash,
    state,
    expires_at
) VALUES (
    :tenantId,
    :actorSubject,
    'orders.create.v1',
    :idemKey,
    :requestHash,
    'PROCESSING',
    now() + interval '24 hours'
)
ON CONFLICT (tenant_id, actor_subject, operation, idem_key)
DO NOTHING;
```

If the INSERT succeeds, the current transaction **owns** the new operation. Only then may it create the order. On conflict, **do not create the order**; read the existing record instead.

In PostgreSQL, a unique conflict against an in-flight transaction holding the same key causes the second request to **wait for the first transaction to finish**. Under `READ COMMITTED` isolation, the subsequent separate SELECT statement sees the newly committed record thanks to its fresh statement snapshot. Do not assume identical visibility behavior if switching to `REPEATABLE READ`, another database engine, or merging into a single composite SQL statement.

### 6.2. Persist the Response Before COMMIT

```sql
INSERT INTO orders (id, tenant_id, customer_id, status)
VALUES (:orderId, :tenantId, :customerId, 'CREATED');

-- INSERT order_items in the same transaction.

UPDATE idempotency_records
SET state = 'COMPLETED',
    order_id = :orderId,
    response_status = 201,
    response_location = :location,
    response_body = :responseJson
WHERE tenant_id = :tenantId
  AND actor_subject = :actorSubject
  AND operation = 'orders.create.v1'
  AND idem_key = :idemKey
  AND state = 'PROCESSING';
```

Verify the UPDATE row count equals 1; otherwise throw an exception to roll back the transaction. **Never** commit the order first and insert the idempotency record in a second transaction. A crash between the two commits leaves an order with no idempotency trace, allowing retries to create another order.

**Why store the JSON body as text?** In this exercise we want stable replay of both the body and `Location` from the first successful attempt. Storing text avoids serialization drift across pods or app versions after the response committed. In real APIs, evaluate storage size, schema versioning, encryption, and sensitive data; avoid storing tokens or responses containing unnecessary secrets.

### 6.3. Avoiding Separately Committed `PROCESSING` Records

An alternative variant uses two transactions: INSERT `PROCESSING` and commit, then create the order and update to `COMPLETED`. That variant requires **leases, expiry, heartbeats, retry ownership, and a recovery state machine** to handle `PROCESSING` records stuck after crashes. This exercise **rejects** that variant: sharing one transaction ensures no durable `PROCESSING` row survives if order creation aborts before COMMIT.

Therefore, do not assume "seeing `PROCESSING` means a request is still running" in this design's production DB; seeing a committed `PROCESSING` row indicates an implementation bug or legacy data to treat as anomalous.

## 7. Java/Spring: DTOs, Policy, and Transactional Service

### 7.1. Request DTOs and Return Types

```java
public record OrderLineRequest(
        @NotBlank String sku,
        @Min(1) @Max(1000) int quantity
) {}

public record CreateOrderRequest(
        @NotNull UUID customerId,
        @NotEmpty @Size(max = 50)
        List<@Valid OrderLineRequest> items
) {}

public record OrderCreatedView(UUID id, String status) {}

public record StoredResponse(
        int status,
        String location,
        String jsonBody,
        boolean replayed
) {}
```

`@Valid` on the request body must be enabled in the controller, with Bean Validation dependencies/configuration present. This is an illustrative data contract without pricing/taxes/promotions. In a real implementation you may add price snapshots, still committed atomically with the order.

### 7.2. Fingerprints Must Be Stable Across Retries

Avoid hashing the **raw JSON bytes** of the HTTP body by default. Two equivalent requests may differ in whitespace or key order while carrying identical business meaning. Instead, hash the **validated and canonicalized DTO structure**:

```java
@Component
public class OrderFingerprint {
    private final ObjectMapper json;

    public OrderFingerprint(ObjectMapper json) {
        this.json = json;
    }

    public String sha256V1(CreateOrderRequest request) {
        try {
            // DTO/field order is fixed by schema v1.
            // Preserve item order since it is part of the sample contract.
            byte[] bytes = json.writeValueAsBytes(request);
            byte[] digest = MessageDigest
                    .getInstance("SHA-256")
                    .digest(bytes);
            return HexFormat.of().formatHex(digest);
        } catch (JsonProcessingException
                 | NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "Cannot fingerprint order request", ex);
        }
    }
}
```

In production, **freeze the V1 canonicalization rules**: property names and ordering, number formatting, Unicode normalization if applicable, omitted vs. null fields, whether array ordering is significant, and schema version. This example relies on stable Jackson record serialization under a **consistent serializer configuration**; if a deployment alters serializer settings or record fields, retries across versions may trigger spurious `409`s. Maintain golden-vector tests for fingerprints and ensure V1/V2 compatibility during mixed deployments.

You can use a dedicated `CanonicalOrderV1` DTO serialized with an explicit versioned layout instead of relying directly on the request record; the extension exercises ask you to explore this. Never use a key from the JSON body as a substitute for authenticated identity.

### 7.3. Complete Service Respecting Transaction Boundaries

The code below shows the core logic. `OrderAccessPolicy`, `OrderFingerprint`, and mappers are assumed implemented; add JDBC, Spring Transaction, Jackson, and Java imports per your project.

```java
@Service
public class OrderCommandService {
    private static final String OPERATION = "orders.create.v1";

    private final JdbcTemplate jdbc;
    private final ObjectMapper json;
    private final OrderFingerprint fingerprints;
    private final OrderAccessPolicy access;

    public OrderCommandService(
            JdbcTemplate jdbc,
            ObjectMapper json,
            OrderFingerprint fingerprints,
            OrderAccessPolicy access) {
        this.jdbc = jdbc;
        this.json = json;
        this.fingerprints = fingerprints;
        this.access = access;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public StoredResponse create(
            UUID tenantId,
            Authentication actor,
            String idemKey,
            CreateOrderRequest request) {

        // Verify identity, order-create permission, and customer belongs to tenant.
        access.requireCanCreateOrder(
                actor, tenantId, request.customerId());

        String subject = actor.getName();
        String hash = fingerprints.sha256V1(request);

        int claimed = jdbc.update("""
            INSERT INTO idempotency_records (
                tenant_id, actor_subject, operation, idem_key,
                request_hash, state, expires_at
            )
            VALUES (?, ?, ?, ?, ?, 'PROCESSING',
                    now() + interval '24 hours')
            ON CONFLICT (
                tenant_id, actor_subject, operation, idem_key
            ) DO NOTHING
            """,
            tenantId, subject, OPERATION, idemKey, hash);

        if (claimed == 0) {
            return replayExisting(tenantId, subject, idemKey, hash);
        }

        UUID orderId = UUID.randomUUID();

        jdbc.update("""
            INSERT INTO orders (id, tenant_id, customer_id, status)
            VALUES (?, ?, ?, 'CREATED')
            """,
            orderId, tenantId, request.customerId());

        for (int i = 0; i < request.items().size(); i++) {
            OrderLineRequest line = request.items().get(i);
            jdbc.update("""
                INSERT INTO order_items (order_id, line_no, sku, quantity)
                VALUES (?, ?, ?, ?)
                """, orderId, i, line.sku(), line.quantity());
        }

        String location = "/api/tenants/"
                + tenantId + "/orders/" + orderId;
        String responseJson = toJson(
                new OrderCreatedView(orderId, "CREATED"));

        int completed = jdbc.update("""
            UPDATE idempotency_records
            SET state = 'COMPLETED',
                order_id = ?,
                response_status = 201,
                response_location = ?,
                response_body = ?
            WHERE tenant_id = ?
              AND actor_subject = ?
              AND operation = ?
              AND idem_key = ?
              AND state = 'PROCESSING'
            """,
            orderId, location, responseJson,
            tenantId, subject, OPERATION, idemKey);

        if (completed != 1) {
            throw new IllegalStateException(
                "Idempotency completion must update one row");
        }

        return new StoredResponse(
                201, location, responseJson, false);
        // Spring transaction proxy COMMITs before returning to controller.
    }

    private StoredResponse replayExisting(
            UUID tenantId, String subject,
            String idemKey, String requestedHash) {

        List<StoredRecord> found = jdbc.query("""
            SELECT request_hash, state,
                   response_status, response_location, response_body
            FROM idempotency_records
            WHERE tenant_id = ?
              AND actor_subject = ?
              AND operation = ?
              AND idem_key = ?
            """,
            (rs, rowNum) -> new StoredRecord(
                    rs.getString("request_hash"),
                    rs.getString("state"),
                    rs.getInt("response_status"),
                    rs.getString("response_location"),
                    rs.getString("response_body")),
            tenantId, subject, OPERATION, idemKey);

        if (found.size() != 1) {
            // Unexpected state: never recreate the order.
            throw new IllegalStateException(
                "Idempotency record not visible");
        }

        StoredRecord prior = found.get(0);
        if (!prior.requestHash().equals(requestedHash)) {
            throw new ResponseStatusException(
                HttpStatus.CONFLICT,
                "Idempotency-Key reused with different payload");
        }
        if (!"COMPLETED".equals(prior.state())
                || prior.location() == null
                || prior.body() == null) {
            throw new IllegalStateException(
                "Incomplete committed idempotency record");
        }

        return new StoredResponse(
                prior.responseStatus(),
                prior.location(),
                prior.body(),
                true);
    }

    private String toJson(OrderCreatedView result) {
        try {
            return json.writeValueAsString(result);
        } catch (JsonProcessingException ex) {
            // Runtime exception triggers default transaction rollback.
            throw new IllegalStateException(
                "Cannot serialize response", ex);
        }
    }

    private record StoredRecord(
        String requestHash,
        String state,
        int responseStatus,
        String location,
        String body
    ) {}
}
```

Guarantees to understand:

- `@Transactional` is on a **public method of a Spring bean** called from another bean (the controller) so the transaction proxy applies; avoid self-invocation like `this.create(...)`.
- When inserting the idempotency record conflicts, the service **does not** create an order; it reads the committed record and replays the response or returns `409`.
- `INSERT ... ON CONFLICT DO NOTHING` avoids throwing a unique-violation error that would abort the PostgreSQL transaction, allowing the code to continue into the replay branch.
- The sequence INSERT key → order → items → UPDATE completed runs inside one transaction, committing the order and response together.
- `IllegalStateException` (unchecked) causes Spring to roll back by default; never merely log the exception and proceed to return `201`.
- The `201` response in the controller is built **after the proxy call returns**, meaning commit succeeded. If commit fails, the controller must not emit a success response.
- The example specifies `READ COMMITTED` because the conflict/replay branch needs the subsequent SELECT to see the record committed by a competing transaction.
- Replays do not re-run business mutations, yet **still verify actor/tenant/customer permissions before reading the result**.

This code does not handle connection lock timeouts, serialization failures, request cancellation, idempotency cleanup, metrics, or full production auditing. Those are covered in the operations and testing sections. If creating an order must also invoke an external payment/shipping API, do not make HTTP calls inside this DB transaction: use a transactional outbox and a separate state machine.

### 7.4. Controller Returning the Committed Result

```java
@RestController
@RequestMapping("/api/tenants/{tenantId}/orders")
public class OrderController {
    private final OrderCommandService service;
    private final AfterCommitResponseGate responseGate;

    public OrderController(
            OrderCommandService service,
            AfterCommitResponseGate responseGate) {
        this.service = service;
        this.responseGate = responseGate;
    }

    @PostMapping
    public ResponseEntity<String> create(
            @PathVariable UUID tenantId,
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest body,
            Authentication authentication) {

        if (!key.matches("[A-Za-z0-9._-]{8,128}")) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid Idempotency-Key");
        }

        StoredResponse result =
                service.create(tenantId, authentication, key, body);

        // TEST HOOK: invoked AFTER the service transaction committed.
        // Production implementation is a no-op. Never use a client-controlled
        // header to toggle fault injection.
        responseGate.beforeResponse(key);

        return ResponseEntity.status(result.status())
                .header(HttpHeaders.LOCATION, result.location())
                .contentType(MediaType.APPLICATION_JSON)
                .body(result.jsonBody());
    }
}
```

`AfterCommitResponseGate` is explained in section 9. In production this dependency can be omitted altogether; here it provides an explicit test point. If cross-origin browser clients need to read `Location`, configure CORS `Access-Control-Expose-Headers: Location` on **real responses**, though CORS does not replace idempotency.

**Mandatory authorization checks:** `OrderAccessPolicy` must validate the principal and tenant membership. A valid `Idempotency-Key` must never let user A retrieve another user's or tenant's response. `GET /orders/{id}` must also check owner/tenant independently rather than relying on UUIDs being hard to guess.

## 8. Why Does This Implementation Survive Concurrency?

Suppose requests R1 and R2 hit two pods at the same time:

```mermaid
sequenceDiagram
    autonumber
    participant R1 as Pod A / R1
    participant R2 as Pod B / R2
    participant DB as PostgreSQL
    R1->>DB: BEGIN; INSERT idem K
    DB-->>R1: claimed=1, uncommitted unique key
    R2->>DB: BEGIN; INSERT idem K ON CONFLICT DO NOTHING
    Note over R2,DB: May wait for R1's transaction outcome
    R1->>DB: INSERT order O1 + items; UPDATE idem COMPLETED
    R1->>DB: COMMIT
    DB-->>R2: claimed=0
    R2->>DB: SELECT idem K
    DB-->>R2: O1 + status 201 + Location + body
    R1-->>R1: Return response O1
    R2-->>R2: Replay response O1
```

Outcome:

```text
HTTP attempts:            2
Business operation key:   1
Orders committed:         1
Idempotency rows:         1
R1/R2 result:             same order ID and Location
```

If R1 rolls back instead of committing, R2 can claim the key and execute the operation, still committing at most one order transaction.

**No guarantee that both requests immediately receive `201`.** If R1 holds its transaction very long, R2 waiting on the unique lock may hit a statement timeout. In that case the service should return an appropriate transient error (when possible) so the client retries with the same key after backoff; never create a new order under a different key as a workaround.

## 9. Deterministically Simulating a POST-Commit Timeout

This is the core of the lab. We do **not** want to simulate a timeout before the server receives the request, as that fails to verify the dangerous scenario.

### 9.1. Where to Inject the Fault

After `service.create(...)` returns to the controller, the Spring transaction proxy has returned, meaning commit succeeded. Blocking **just before the controller returns `ResponseEntity`** simulates the server persisting to the DB while the client times out waiting.

```text
Controller
  |
  +-- orderCommandService.create(...)
  |       BEGIN
  |       INSERT idem + order + items
  |       UPDATE idem COMPLETED
  |       COMMIT
  |
  +-- AFTER_COMMIT_RESPONSE_GATE  <--- hold response here
  |
  +-- return HTTP 201
```

**Note:** holding the response in a test hook does not fully emulate a closed TCP socket, yet it accurately reproduces the essential condition: **the client times out after the transaction has committed, does not know the outcome, and must retry**. To test real packet loss/RST, place a fault-injecting HTTP proxy in the test environment and cut the connection only after confirming DB commit.

### 9.2. Interface and Production Implementation

```java
public interface AfterCommitResponseGate {
    void beforeResponse(String idemKey);
}

@Component
@Profile("!integration-fault")
public class NoopAfterCommitResponseGate
        implements AfterCommitResponseGate {
    @Override
    public void beforeResponse(String idemKey) {
        // No-op in production.
    }
}
```

Under the test-only `integration-fault` profile, provide a bean that holds the **first** request for a designated key. In production, omit the hook if unneeded to minimize risk surface; never let callers trigger it via query parameters or public headers.

### 9.3. Test-Only Gate Using Latches

```java
@Component
@Profile("integration-fault")
public class TestAfterCommitResponseGate
        implements AfterCommitResponseGate {

    private final AtomicBoolean first = new AtomicBoolean(true);
    private final CountDownLatch entered = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);

    @Override
    public void beforeResponse(String idemKey) {
        if (!"timeout-after-commit-001".equals(idemKey)) {
            return;
        }
        if (!first.compareAndSet(true, false)) {
            return; // Retries pass through unblocked.
        }

        entered.countDown();

        try {
            // TEST-only gate; never use in real systems.
            if (!release.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Test gate timed out");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Test gate interrupted", ex);
        }
    }

    public boolean awaitEntered() throws InterruptedException {
        return entered.await(5, TimeUnit.SECONDS);
    }

    public void releaseFirstResponse() {
        release.countDown();
    }
}
```

Tests run with `@ActiveProfiles("integration-fault")` and must have **enough HTTP worker threads** so the blocked first request does not starve the retry request. Configure a short client timeout (a few hundred milliseconds) and hold the gate longer. In integration tests with multiple methods, use distinct keys/fixtures or safely reset the bean/latches between tests, as `first` and latches hold state.

**Never simulate timeouts by sleeping inside `@Transactional`**: delaying before COMMIT only tests a timeout while the transaction is unfinished, not a **post-commit** timeout. That defeats the exercise's purpose.

### 9.4. Timeout Test Scenario with a Real HTTP Client

An integration test boots Spring Boot on a random port (`webEnvironment = RANDOM_PORT`) and uses an HTTP client with a **short request timeout**. Sequential steps:

1. Send `POST /orders` with key `timeout-after-commit-001`; the controller invokes the service and the DB commits.
2. The test gate signals entry and blocks before the server sends the response.
3. The client hits its deadline (e.g., 250 ms) and times out; the test **does not** conclude the transaction failed.
4. Query the DB from an independent transaction/connection: `orders=1`, `idempotency=1`, state `COMPLETED`, response contains `Location`.
5. Send the **second** request with the same tenant, actor, key, and payload without waiting for the first response; the gate lets the retry proceed.
6. The second attempt receives `201` with the stored order ID/`Location`.
7. Release the first response to free the server thread; if the client already closed the socket, the late write may fail at transport level without changing the DB.
8. Re-query the DB: order count is still 1 and there are no duplicate `order_items`.

Using Java's `HttpClient`:

```java
HttpClient client = HttpClient.newHttpClient();

HttpRequest firstRequest = HttpRequest.newBuilder()
    .uri(URI.create(baseUrl + "/api/tenants/" + tenantId + "/orders"))
    .timeout(Duration.ofMillis(250))
    .header("Authorization", "Bearer " + testToken)
    .header("Idempotency-Key", "timeout-after-commit-001")
    .header("Content-Type", "application/json")
    .POST(HttpRequest.BodyPublishers.ofString(requestJson))
    .build();

assertThrows(HttpTimeoutException.class, () ->
    client.send(firstRequest, HttpResponse.BodyHandlers.ofString())
);

// Once the test verifies DB commit, retry with the same key and
// a longer timeout. The first request is held by the gate, not
// holding a DB transaction.
```

This is a **condensed** snippet, not the full test fixture. Note that `HttpTimeoutException` may have specific subclasses depending on the timeout type, and under high load a 250 ms deadline can be flaky. Use a latch signaling "commit completed" and enough timeout headroom to distinguish environment lag from injected faults; never treat this test as a performance benchmark.

### 9.5. Alternative Branch: Dropping the Socket After Commit

To emulate real network behavior more closely, put a test reverse proxy between client and server and configure it to **block/drop the response** once the test detects DB commit. HTTP/TCP fault-injection proxies can simulate dropped responses or TCP RSTs. Avoid cutting the connection before COMMIT, as that may simply trigger rollback or early cancellation.

What matters is not the specific tool, but **proving the order of events**:

```text
COMMIT succeeds
    ↓
Response delayed/dropped
    ↓
Client observes timeout
    ↓
Retry with same key
    ↓
Replay, no second order
```

## 10. Required Integration Tests

### 10.1. Initial Outcome and Stable Replay

Use `@SpringBootTest` and `@AutoConfigureMockMvc` to exercise security filters, controllers, and the database. The example assumes fixtures seeded valid tenant A/customer, the service is configured, and `jwt()` constructs a test principal:

```java
@SpringBootTest
@AutoConfigureMockMvc
class CreateOrderIdempotencyIT {
    private static final String TENANT_A =
        "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private RequestPostProcessor alice() {
        return jwt()
            .jwt(token -> token.subject("alice"))
            .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders:create"));
    }

    private String payload() {
        return """
            {
              "customerId":
                "11111111-1111-4111-8111-111111111111",
              "items":[
                {"sku":"BOOK-JAVA","quantity":2},
                {"sku":"PEN-01","quantity":1}
              ]
            }
            """;
    }

    @Test
    void retrySameKeyReturnsSameOrder() throws Exception {
        String key = "order-regression-001";

        MvcResult first = mvc.perform(
            post("/api/tenants/{tenant}/orders", TENANT_A)
                .with(alice())
                .header("Idempotency-Key", key)
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload()))
            .andExpect(status().isCreated())
            .andExpect(header().exists("Location"))
            .andReturn();

        MvcResult replay = mvc.perform(
            post("/api/tenants/{tenant}/orders", TENANT_A)
                .with(alice())
                .header("Idempotency-Key", key)
                .contentType(MediaType.APPLICATION_JSON)
                .content(payload()))
            .andExpect(status().isCreated())
            .andReturn();

        assertThat(replay.getResponse().getHeader("Location"))
            .isEqualTo(first.getResponse().getHeader("Location"));
        assertThat(replay.getResponse().getContentAsString())
            .isEqualTo(first.getResponse().getContentAsString());

        Integer count = jdbc.queryForObject("""
            SELECT count(*)
            FROM idempotency_records
            WHERE tenant_id = ?
              AND actor_subject = ?
              AND operation = ?
              AND idem_key = ?
            """,
            Integer.class,
            UUID.fromString(TENANT_A),
            "alice",
            "orders.create.v1",
            key);

        assertThat(count).isEqualTo(1);
        // Also query the order_id stored in the idempotency record
        // and verify exactly one matching order exists.
    }
}
```

This is an **integration test skeleton requiring proper fixtures and imports**. Do not annotate the test with `@Transactional` if you intend to verify the service transaction committed and can be observed by another connection. With mock JWTs, Spring Security Test's `jwt()` simulates authentication; add separate tests verifying real bearer-token signatures, issuer, audience, and expiry.

### 10.2. Same Key, Different Payload

```java
@Test
void rejectsSameKeyWithDifferentPayload() throws Exception {
    String key = "order-regression-002";

    mvc.perform(post("/api/tenants/{t}/orders", TENANT_A)
            .with(alice())
            .header("Idempotency-Key", key)
            .contentType(MediaType.APPLICATION_JSON)
            .content(payload()))
        .andExpect(status().isCreated());

    String changed = payload().replace(
            "\"quantity\":2", "\"quantity\":3");

    mvc.perform(post("/api/tenants/{t}/orders", TENANT_A)
            .with(alice())
            .header("Idempotency-Key", key)
            .contentType(MediaType.APPLICATION_JSON)
            .content(changed))
        .andExpect(status().isConflict());

    // The DB must contain only one order for this operation key.
}
```

This test assumes `payload()` contains the exact substring replaced; in production tests, use DTO builders to avoid brittle string replacement. Also assert that order/item rows did not mutate, not just the HTTP status.

### 10.3. Two Concurrent Requests

Two sequential requests are not enough. Build a concurrency test with two clients and a `CountDownLatch` starting gate:

```java
ExecutorService pool = Executors.newFixedThreadPool(2);
CountDownLatch start = new CountDownLatch(1);

Callable<HttpResponse<String>> operation = () -> {
    start.await();
    return httpClient.send(
        buildPost(baseUrl, tenantA, token, "parallel-key-001", body),
        HttpResponse.BodyHandlers.ofString());
};

Future<HttpResponse<String>> a = pool.submit(operation);
Future<HttpResponse<String>> b = pool.submit(operation);
start.countDown();

HttpResponse<String> ra = a.get(10, TimeUnit.SECONDS);
HttpResponse<String> rb = b.get(10, TimeUnit.SECONDS);

assertThat(ra.statusCode()).isEqualTo(201);
assertThat(rb.statusCode()).isEqualTo(201);
assertThat(ra.headers().firstValue("Location"))
    .isEqualTo(rb.headers().firstValue("Location"));
assertThat(ra.body()).isEqualTo(rb.body());

pool.shutdownNow();
```

`httpClient`, `buildPost(...)`, `baseUrl`, `tenantA`, `token`, and `body` are test fixture/helpers; this skeleton focuses on concurrency. Afterward, query the database to verify only one order committed. Running against a real database such as PostgreSQL/Testcontainers gives genuine validation of unique locks and `ON CONFLICT` behavior.

If lock contention causes timeouts, tune test deadlines and wait policies rather than allowing two orders. In high-traffic production systems, distributed per-key locks can reduce DB contention, while the DB unique constraint remains the final safeguard.

### 10.4. Simulating Rollback Before Commit

Inject a fault in the repository or a SQL statement inside the transaction before `COMMIT`, e.g., causing an `order_items` insert to violate a constraint. Expected flow:

```text
POST with key K → database exception
    ↓
Entire transaction rolls back
    ↓
No idempotency record K committed
No order K committed
    ↓
Fix test fault cause
    ↓
Retry key K → creates one valid order O1
```

Never swallow exceptions inside `@Transactional`, as that may cause partial commits depending on exception type and transaction manager. When a required step fails, propagate the error so the whole business operation rolls back. If recording an audit entry is mandatory per policy, keep audit and order in the same atomic boundary or use a clearly designed durable model.

### 10.5. Simulating Timeout After Commit

Passing this test requires **more than** the client timing out. You must verify:

| Check | Expected |
|---|---|
| Gate entered | Service transaction returned after commit |
| First request | Client times out or loses response |
| DB after timeout | Exactly one order, all items, and one COMPLETED idempotency record |
| Retry with same key/payload | Receives same `201`, `Location`, and body |
| DB after retry | No new order or items |
| Request with same key, different payload after timeout | `409`, no extra writes |
| Trace/logs | Distinguishes two HTTP attempts from one business operation |
| Requests across two instances (if extended) | Uses shared DB record, not in-memory locks |

Never place `Thread.sleep(...)` **before commit** and claim you tested a post-commit timeout. That is a common testing mistake.

## 11. Security, Data, and HTTP Semantics Checklist

Deduplication cannot be separated from security:

| Topic | Requirement |
|---|---|
| Tenant isolation | Data and keys carry `tenant_id`; check actor membership on every request |
| Actor identity | Take `actor_subject` from server-side authentication, not self-declared bodies/headers |
| Customer authorization | `customerId` must belong to the tenant and actor must have permission to order for that customer |
| Key validation | Reject oversized keys, control chars, secrets/PII; never interpolate keys into SQL strings |
| Fingerprint | Built from canonical payload; never store raw tokens/sensitive bodies |
| Response replay | Never leak another actor's or tenant's result even with an identical key |
| Scope/function authorization | Enforce `orders:create`, roles, and object/tenant permissions |
| GET order | Always authorize; `Location` is not a public URL |
| Input/price validation | Never trust prices, taxes, or inventory sent from a browser |
| CORS | Expose `Location` via `Access-Control-Expose-Headers` for cross-origin browser reads |
| Rate limiting | Bound requests and retries to prevent users/attackers from locking DB resources |
| Error mapping | Never return SQL exceptions, stack traces, or unauthorized business identifiers |

A key may appear in diagnostic logs only after validation and when permitted by data policy; never put high-cardinality keys into metric labels. Emit a trace/request ID per **attempt** and an operation ID linking attempts belonging to the same business action.

### 11.1. Consistency of Pricing, Inventory, and Payments

This exercise guarantees **one order created in a single database**; it does not promise external inventory or payments are automatically exactly-once. If creating an order requires calling a payment provider, never hold the DB transaction open over HTTP; write an **outbox** or durable payment intent in the same transaction, then let a worker call the provider with a stable key and reconcile `UNKNOWN` outcomes.

Never automatically create a second order to "recover" from a payment timeout. Sagas/compensation may be required for externally completed steps.

## 12. Observability and Operations

Design metrics and logs to separate HTTP failures from business outcomes:

| Signal | Meaning |
|---|---|
| `orders_create_attempts_total` | Total POST requests, including retries |
| `orders_created_total` | Total orders actually committed for the first time |
| `idempotency_replays_total` | Count of stored response replays |
| `idempotency_payload_conflicts_total` | Count of same-key/different-payload rejections |
| `idempotency_lock_wait_seconds` | Time spent waiting on unique conflicts/contention |
| `orders_create_transaction_duration_seconds` | Duration DB transaction is held |
| `orders_create_client_timeouts_total` | Client/gateway timeout telemetry where available |
| `orders_create_5xx_total` | Server errors, which do not automatically imply rollback |
| `idempotency_cleanup_backlog` | Expired records awaiting retention cleanup |

A request can increment `attempts_total` without incrementing `orders_created_total` during replays. Emit business metrics **after commit** or derive counts durably from the DB so rolled-back transactions are not counted as successes; pre-commit metrics reflect attempts only, not confirmed business outcomes.

Structured log example:

```json
{
  "event": "orders.create.replayed",
  "tenant_ref": "tenant-a",
  "operation_ref": "op-7c1e",
  "http_attempt_id": "req-2",
  "order_ref": "ord-103",
  "result": "REPLAYED",
  "trace_id": "c64dc96e0a884b7dbaf179ec0823f85a"
}
```

Use safe references and appropriate log access controls; never log bearer tokens, payment details, customer info, or raw request bodies. An `ORDER_CREATED` audit event reflects **one** committed business change; two HTTP attempts can have separate access logs.

## 13. Common Design Mistakes

| Mistake | What can go wrong | Fix |
|---|---|---|
| Creating order then saving key in a separate transaction | Crash between commits → retry creates another order | Write order and idempotency result in the same transaction |
| Using only `synchronized`/in-memory maps | Other pods lack key state; restarts lose state | Unique constraint + shared database |
| `SELECT` first, then `INSERT` | Race: two requests both see no key | Atomic `INSERT ... ON CONFLICT` / unique constraint |
| Using payload hash as the unique key | Two legitimate identical orders get merged | Client-supplied per-operation key |
| Not comparing payloads on key collision | Same key can return the wrong command's order | Hash canonical payload; return `409` on mismatch |
| Hashing raw JSON bytes | Whitespace or field-order differences trigger false conflicts | Canonicalize DTO and version the rule |
| Hash changes across deploys | Retries from V1 to V2 fail recognition | Keep fingerprint contract stable with golden-vector tests |
| Storing only order ID and rebuilding response dynamically | Replay returns different status/body/Location than contract | Store replay response data in the same transaction |
| Committing `PROCESSING` separately without recovery | Crashes leave keys permanently stuck | Single transaction as here, or proper leases/recovery |
| Changing to a new key on timeout before retrying | Creates two orders for one intent | Retry with same key, or GET/reconcile first |
| Testing timeouts before COMMIT | Does not verify post-commit failures | Place gate **after** transactional service returns |
| Testing on H2 and assuming PostgreSQL lock semantics | Misses real `ON CONFLICT`/snapshot behavior | Use Testcontainers/real PostgreSQL |
| Skipping tenant checks in the replay branch | Leaks data via known keys | Authorize before lookup/replay |
| Running 1 sequential test and claiming concurrency safety | Misses races across threads/pods | Concurrent requests + DB constraint |
| Purging keys while retries may still arrive | Old operation creates a duplicate order | Guarded retention/cleanup and runbook |

## 14. Extension Exercises

### Exercise A — Complete the Implementation

Building on the schema and `OrderCommandService`, implement `OrderAccessPolicy`, request validation, an `application/problem+json` error handler, and `GET /api/tenants/{tenantId}/orders/{id}`. Write a test verifying another tenant cannot view an order even if they know `Location`. Confirm `Idempotency-Key` cannot bypass authorization.

### Exercise B — Golden Vectors for Fingerprints

Create two JSON payloads differing in whitespace and property order with identical business data, plus one with changed `quantity`. Verify the two equivalent payloads yield the same canonical SHA-256 and the modified one differs. Simulate running V1/V2 serializer/canonicalization on the same fixture to prove mixed-version replays are safe.

### Exercise C — Concurrent Load of 100 Requests

Send 100 `POST` requests with the same key across multiple threads/pods for one tenant/actor/payload. Measure `201`/transient errors, unique-lock wait latency, committed orders, and replays. Safety requires **no more than one order per operation**; not every concurrent request must succeed instantaneously if contention timeouts occur.

### Exercise D — Storing Responses for Async Results

Replace `POST /orders` with a `202 Accepted` flow using an outbox to hand work to a worker. Design idempotency records bound to the **order request** with `ACCEPTED/PROCESSING/COMPLETED/FAILED/UNKNOWN` states, stating whether replayed responses may change per contract. Ensure the worker has its own idempotency so external actions never execute twice.

### Exercise E — Proper Client Retry Logic

Write a Java `HttpClient` calling `POST /orders` with a once-generated key. On `HttpTimeoutException`, keep key and payload and perform bounded retries with exponential backoff + jitter, or query the resource status if the ID is known. Never retry infinitely or mint a new key after each timeout. Test the client against a proxy configured to drop the first response.

## 15. Practice Acceptance Criteria

| Group | PASS criteria |
|---|---|
| **HTTP contract** | `POST` at right path, key/body validation, `201 Location`, `400/401/403/409` per contract |
| **Atomicity** | Order, items, and idempotency response commit in one transaction; pre-commit fault rolls back all |
| **Deduplication** | Retrying key/payload returns same response without INSERTing a new order |
| **Concurrency** | Two or more concurrent requests with the same key never create two orders; enforced by real PostgreSQL unique constraint |
| **After-commit timeout** | Test proves COMMIT happens before client timeout and subsequent retry replays |
| **Mismatch** | Reused key with different payload returns `409` without mutating data |
| **Tenant security** | Actor/tenant/customer verified on both initial request and replay; zero cross-tenant leakage |
| **Observability** | HTTP attempts can be correlated to a single business operation/commit |
| **Resilience** | Lock timeouts and transient errors never produce duplicate side effects |
| **Documentation** | OpenAPI, error cases, key TTL, retry semantics, and limitations explained |

### 15.1. Execution Checklist in Order

- [ ] Create PostgreSQL schema with unique key on tenant + actor + operation + idempotency key.
- [ ] Implement validation and authorization before business/replay logic.
- [ ] Implement canonical request fingerprint with a stable V1 contract.
- [ ] Implement atomic claim + order/item inserts + response update in **one transaction**.
- [ ] Test initial request `201`, identical replay, and new key creating a new order.
- [ ] Test reused key + different payload returning `409` with unchanged DB.
- [ ] Run concurrency tests against PostgreSQL and verify order count via SQL.
- [ ] Place test response gate **after commit**; test HTTP client timeout and retry.
- [ ] Test pre-commit rollback followed by safe retry.
- [ ] Test cross-tenant/actor isolation, authorization, and key validation.
- [ ] Verify logs/metrics distinguish attempts, replays, and business commits.
- [ ] Verify no tokens/PII appear in keys, fingerprint logs, or response caches.
- [ ] Define retention/cleanup policy before production rollout.

**Conclusion:** An **HTTP timeout does not tell you whether an operation committed**. To be safe, an API needs a clearly scoped idempotency key, a stable payload fingerprint, a database unique constraint, and an atomic transaction storing **the order + replay response** together. This exercise is complete only once you have simulated **commit succeeded → response lost → client retries → still one order**, not merely when sequential retries return `201`.
