# Idempotency Keys When Multiple Duplicate Requests Arrive Concurrently

## 1. Why Must Idempotency Be Tested Under Concurrent Load?

A customer clicks **Place Order**. The `POST /api/orders` request drops due to flaky networking. The browser retries; the mobile app also resends; the API gateway may even route two attempts to two different instances. Three requests carrying the same `Idempotency-Key` arrive almost simultaneously:

```text
Request A ────> Application node 1 ────> PostgreSQL
Request B ────> Application node 2 ────> PostgreSQL
Request C ────> Application node 1 ────> PostgreSQL

All:
  tenant = tenant-7
  operation = CREATE_ORDER
  Idempotency-Key = checkout-9f3b
  payload = {productId: ..., quantity: 2}
```

If all three create an order, the user may be charged three times, inventory reserved three times, and Kafka receive three events. A `GET` endpoint returning 200 repeatedly does not represent that risk.

**API idempotency** is the property that calling **the same logical operation** multiple times creates no extra side effects beyond the contract, and generally lets retry requests receive a consistent result. An **idempotency key** is a client- or system-generated identifier tying attempts to the same logical operation. A key does **not** automatically make an endpoint idempotent: the server must define the scope, validate the payload, persist state, and apply concurrency control atomically.

In the **Concurrency and Resources** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, we learn to design integration tests verifying real interactions across API, service, database, messaging, and external dependencies, practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to run reliably in CI. This lesson focuses on **multiple duplicate requests arriving concurrently**, not just retrying two requests sequentially.

### Learning Objectives

After this lesson, you should be able to:

1. Distinguish **sequential** duplicates from **concurrent** duplicates, and understand why both test styles have distinct value.
2. Scope keys by tenant/user, operation, payload, and expiration TTL.
3. Distinguish replaying the same payload from reusing a key with a different payload.
4. Design atomic claims using PostgreSQL unique constraints and transactions, avoiding `check-then-insert`.
5. Determine outcomes for the first request, an in-flight concurrent request, and requests arriving after completion.
6. Explain isolation levels, row locks, unique indexes, transaction rollbacks, deadlocks, and timeouts.
7. Handle crashes, lost responses, and **outcome unknown** situations without creating duplicates.
8. Extend idempotency across HTTP providers, outbox/inbox, Kafka consumers, and multiple application nodes.
9. Use JUnit concurrency barriers, a real Spring Boot HTTP server, and PostgreSQL Testcontainers to prove a single business effect.
10. Design checklists/CI tests verifying correctness instead of merely counting `201` responses.

## 2. Concurrency Is Not Sequential Retry

### 2.1. Sequential Retry

```text
T0  Client sends A, key=K
T1  Server commits order O1 and stores result
T2  Client sends B, key=K
T3  Server replays stored response for O1
```

This path is relatively straightforward: B reads the already-persisted result. Even if an implementation lacks atomic locking, a sequential test may still pass.

### 2.2. Two Racing Requests

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S1 as App node 1
    participant S2 as App node 2
    participant D as PostgreSQL
    A->>S1: POST /orders, key K
    B->>S2: POST /orders, key K
    S1->>D: SELECT key K exists?
    D-->>S1: No
    S2->>D: SELECT key K exists?
    D-->>S2: No
    S1->>D: INSERT order O1
    S2->>D: INSERT order O2
    Note over D: Without constraints/atomic claim, both may commit
```

If a test sends A, waits for completion, and only then sends B, it **never proves** `check-then-insert` is protected against races.

### 2.3. Three Phenomena to Distinguish

| Phenomenon | Example | Requirement |
|---|---|---|
| Duplicate delivery | Gateway/queue delivers the same request/event twice | Only one business effect |
| Retry after uncertain response | DB committed, yet response to client was lost | Return prior operation's result; do not create a new one |
| Two distinct operations | Customer intentionally places two separate orders | Must have **two keys** or distinct business identities; do not deduplicate erroneously |

Idempotency is not a mechanism to block every request that looks similar. The same user placing two orders with identical SKU/quantity across **two intentional clicks** can still be two valid operations if they use different keys.

## 3. HTTP Contract: Which Requests Count as Duplicates?

Suppose endpoint:

```http
POST /api/orders HTTP/1.1
Authorization: Bearer <user-token>
Idempotency-Key: 4bd2e9b1-7a0c-4ba2-94e5-6dd5cf481b28
Content-Type: application/json

{"productId":"53d10be5-ef7c-4d62-96fb-87f775fc3881","quantity":2}
```

A clear contract typically includes rules such as:

- Client uses a fresh key for each **logical order creation**.
- Retries after timeouts/network drops reuse the **old key**, never generating a new key.
- Server resolves tenant/customer from authenticated identity.
- Keys are valid only within the defined tenant + operation scope.
- Same scope/key and same logical payload → create no additional business effect.
- Same scope/key yet different payload → `409 Conflict` or equivalent contract error.
- Request missing/invalid key → `400 Bad Request` if the endpoint requires a key.
- Key currently in progress → bounded wait, return `409`/`425`/`202`, or another response per published contract.
- Request after completion → can replay original status/body, e.g., `201` and the same `orderId`, or return an equivalent response per API contract.

**Note:** there is no single status code mandatory across all idempotency implementations. `201` on replay, `200` on re-read, `409` while in progress, or `202` for async jobs can all be reasonable if defined and tested consistently.

### “Same Result” Must Be Defined Precisely

There are at least three levels:

1. **Business-effect idempotency:** only one order/charge.
2. **Result idempotency:** all attempts see the same `orderId` and business state.
3. **Response replay:** status code, body, and replay-safe headers match the original response per policy.

Do not assert all headers match byte-for-byte: `Date`, `Request-Id`, or tracing headers can differ across attempts. Only store and replay contract-level response fields; avoid storing `Set-Cookie` or authorization headers that must not be reused.

## 4. Key Scope and Security Boundaries

A client-supplied key **is not a credential** and must not be used to identify the tenant. Scope must be enforced server-side.

A sound data key:

```text
(tenant_id, operation_name, idempotency_key)
```

Example:

| Tenant | Operation | Key | Outcome |
|---|---|---|---|
| A | CREATE_ORDER | K1 | Order OA |
| A | CREATE_ORDER | K1 | Duplicate of OA |
| A | CANCEL_ORDER | K1 | Different action if contract namespaces keys per operation |
| B | CREATE_ORDER | K1 | Tenant B's separate key |
| A | CREATE_ORDER | K2 | New order |

### 4.1. Scope Decisions to Align On

- Tenant, account, authenticated user, or merchant?
- API path+method or stable use-case name (e.g., `CREATE_ORDER`)?
- Can a key be reused across different API versions?
- Is one user allowed to retry another user's operation within the same tenant?
- How long does the key TTL last, and is creating a new operation after TTL safe?
- Is a business operation ID needed beyond the TTL?

**Never trust a self-declared `X-Tenant-Id` from the internet.** Controllers may accept headers in a test profile, yet production must derive tenant from authenticated/authorized context and validate access rights. If tenant A's idempotency response leaks to tenant B, that is an authorization breach even if the database holds only one order.

### 4.2. Validating Input Keys

Keys should have a max length, character set/encoding, and entropy per contract. Bounding size prevents abuse; use prepared statements instead of concatenating keys into SQL or Redis commands; avoid logging raw keys publicly if they allow sensitive correlation.

Random UUIDs are a popular choice, though not mandatory. The server must work properly even if two clients happen to submit the **same key string**, because uniqueness cannot rely solely on assuming clients never collide.

## 5. Payload Fingerprint: Same Key, Different Request Must Be Detected

If A sends `quantity=2` and B reuses the same key with `quantity=8`, the server must not silently return A's result as if B's request were processed.

One approach is storing `SHA-256` of the **canonicalized logical payload**:

```text
fingerprint = SHA-256(
  operation identifier
  + canonical business fields
  + agreed contract version
)
```

Tenant scope lives in the unique key; tenant can also be included in the fingerprint for defense-in-depth. Do not hash raw JSON and treat two objects with reordered properties as different operations:

```json
{"productId":"P1","quantity":2}
{"quantity":2,"productId":"P1"}
```

These two JSON objects mean the same thing when property order is insignificant per schema.

### Illustrative Canonicalization Function in Java

```java
record CreateOrderRequest(UUID productId, int quantity) {}

static byte[] fingerprint(CreateOrderRequest body) {
    String canonical = "CREATE_ORDER:v1\n"
        + body.productId().toString().toLowerCase(Locale.ROOT)
        + "\n" + body.quantity();

    try {
        return MessageDigest.getInstance("SHA-256")
            .digest(canonical.getBytes(StandardCharsets.UTF_8));
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 unavailable", ex);
    }
}
```

Apply the canonical model after validation. If the domain involves currency, decimals, optional fields, timezones, Unicode normalization, or ordered lists, define canonical serialization explicitly. Omit random metadata like request timestamps from the hash if they are not part of the logical operation. You can compare fingerprint bytes with `MessageDigest.isEqual(...)`, though fingerprints are **not** secrets; canonicalization and authorization checks matter most.

### Payload Matching Does Not Replace Authentication

Two different users sending the same payload and key does not mean they are authorized to read the shared response. Authenticate and verify tenant/user scope **before** looking up idempotency results; object ownership and authorization still apply.

## 6. State Machine of an Idempotency Record

A common design uses these states:

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> IN_PROGRESS: atomic claim
    IN_PROGRESS --> COMPLETED: business effect committed
    IN_PROGRESS --> RETRYABLE_FAILURE: no effect / safe retry
    IN_PROGRESS --> OUTCOME_UNKNOWN: external effect uncertain
    RETRYABLE_FAILURE --> IN_PROGRESS: permitted retry
    OUTCOME_UNKNOWN --> COMPLETED: reconcile found success
    OUTCOME_UNKNOWN --> RETRYABLE_FAILURE: reconcile proves no effect
    COMPLETED --> [*]: retention policy
```

This is a **general model**, not a requirement for every system to persist all states.

| State | Meaning | Behavior on Duplicate Key |
|---|---|---|
| ABSENT | No operation yet | Can claim |
| IN_PROGRESS | A worker/transaction is processing | Bounded wait or report in-progress |
| COMPLETED | Business outcome durably recorded | Replay response/result |
| RETRYABLE_FAILURE | Safe failure, guaranteed no effect occurred | Safe to retry with same key |
| OUTCOME_UNKNOWN | Unknown whether external side effect occurred | Reconcile before re-emitting |
| TERMINAL_FAILURE | Permanently rejected per contract | Replay/map error deterministically |

**Important:** if claim and mutation happen in the **same DB transaction**, an uncommitted `IN_PROGRESS` row is invisible to other transactions; contenders wait on the unique-index conflict and only observe `COMPLETED` post-commit. Conversely, when the claim commits first for an async worker, `IN_PROGRESS` is a durable persisted state requiring its own lease/timeout/recovery. Do not mix the two models.

## 7. Anti-Pattern: Check-Then-Act (Check First, Write Later)

Deceptively plausible code:

```java
if (!repository.existsByTenantAndKey(tenantId, key)) {
    Order order = repository.save(new Order(...));
    repository.saveIdempotencyResult(tenantId, key, order.id());
    return order;
}
return repository.findExistingResult(tenantId, key);
```

**Race:** two transactions both read `exists=false` before either inserts. Both create an order and then race to save the result. Unless the order table enforces business uniqueness, two orders may already exist. Using `synchronized` on a Spring bean fails when running multiple JVMs or when keys route to different nodes.

### Protective Approaches

1. **Database unique constraint** on the proper scope + atomic transaction.
2. Insert-on-conflict/atomic upsert with clear semantics, handling duplicates in the transaction.
3. PostgreSQL row lock/advisory lock with proper namespacing and safe lifecycle if truly necessary.
4. Durable job/claim state with fencing tokens for long/async workflows.
5. Distributed locks where genuinely appropriate, without replacing unique business constraints since locks can expire or drop during partitions.

**Design recommendation:** anchor the invariant in the authoritative persistent store (e.g., a PostgreSQL unique constraint). Application-level checks are optimizations/early rejections, never the sole safety barrier.

## 8. PostgreSQL Schema: Unique Scope, Payload, and Response

This example handles **PostgreSQL-only CREATE_ORDER**, with no external payment HTTP calls inside the transaction.

```sql
CREATE TABLE idempotency_request (
    tenant_id UUID NOT NULL,
    operation VARCHAR(64) NOT NULL,
    idem_key VARCHAR(128) NOT NULL,
    payload_sha256 BYTEA NOT NULL,
    state VARCHAR(24) NOT NULL
        CHECK (state IN ('IN_PROGRESS', 'COMPLETED')),
    response_status INTEGER,
    response_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, operation, idem_key),
    CONSTRAINT idempotency_result_consistent CHECK (
        (state = 'IN_PROGRESS'
            AND response_status IS NULL AND response_json IS NULL)
        OR
        (state = 'COMPLETED'
            AND response_status IS NOT NULL AND response_json IS NOT NULL)
    )
);

CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    idem_key VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, idem_key)
);

CREATE INDEX idx_idempotency_expires_at
    ON idempotency_request(expires_at);
```

Assumption: `CREATE_ORDER` has one order per key, so `UNIQUE (tenant_id, idem_key)` acts as an extra guard on `orders`. If one tenant shares keys across multiple operations, the business table must add the discriminator or enforce separate business uniqueness.

### Invariants to Assert

- At most one idempotency row per `(tenant, operation, key)`.
- At most one corresponding order within the business scope.
- `COMPLETED` always pairs with stored response fields; no completed record with null results.
- If the transaction rolls back, both the order and idempotency record roll back together.
- Tenant A's rows are never returned under tenant B's identity.
- Indexes support lookups and retention cleanup without locking the table for long durations.

### Why Store Response JSONB?

So the server can return the **exact same order ID and result** after a client loses the response. Depending on the API, storing only the resource ID and rebuilding the response from current state is possible, though it may not replay the exact initial snapshot. Document the choice in the contract and test both.

## 9. Atomic Claim with INSERT ... ON CONFLICT DO NOTHING

In PostgreSQL, a DB-local operation can place **claim, insert order, and save response** inside the **same transaction**:

```sql
BEGIN;

INSERT INTO idempotency_request (
    tenant_id, operation, idem_key,
    payload_sha256, state, expires_at
)
VALUES (
    :tenant, 'CREATE_ORDER', :key,
    :hash, 'IN_PROGRESS',
    CURRENT_TIMESTAMP + INTERVAL '24 hours'
)
ON CONFLICT (tenant_id, operation, idem_key) DO NOTHING;

-- If INSERT succeeded:
INSERT INTO orders (
    order_id, tenant_id, product_id, quantity, idem_key
)
VALUES (:orderId, :tenant, :productId, :quantity, :key);

UPDATE idempotency_request
SET state = 'COMPLETED',
    response_status = 201,
    response_json = jsonb_build_object(
        'orderId', CAST(:orderId AS TEXT), 'status', 'CREATED'
    ),
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant
  AND operation = 'CREATE_ORDER'
  AND idem_key = :key;

COMMIT;
```

If `INSERT ... ON CONFLICT DO NOTHING` affects **0 rows**, the transaction reads the stored row, compares the fingerprint, and returns the existing result instead of inserting a new order. Never assume `ON CONFLICT` alone guarantees every business effect: you still must put the **mutation in the same transaction**, check row counts, and skip mutation on the duplicate branch.

### How Does PostgreSQL Resolve the Race?

Two transactions insert the same unique key concurrently:

1. Transaction A inserts key K and holds its transaction uncommitted.
2. Transaction B attempts to insert K. PostgreSQL unique-index conflict handling coordinates/waits while the conflict is unresolved.
3. If A commits, B fails to claim (0 rows); under `READ COMMITTED`, a fresh SELECT reads A's committed result.
4. If A rolls back, B can become the first request to claim K and process it.
5. If B waits too long, client/API must handle timeouts/retries per contract; never remove the uniqueness guard.

**Condition:** code runs under an appropriate isolation level—here **READ COMMITTED**; under REPEATABLE READ/SERIALIZABLE, snapshots and serialization failures need a different transaction retry strategy. Never assume every DBMS or isolation level shares PostgreSQL's semantics.

### Never Call External Services Inside a Long Transaction

This pattern fits short DB operations. Calling a 30-second Payment HTTP endpoint between `BEGIN...COMMIT` holds connections/locks too long, degrades throughput, and still cannot atomically roll back the payment. For external effects, use **durable claim state + outbox/worker/provider idempotency** covered later.

## 10. Spring Service Example: Only One Request Inserts the Order

The example below covers a **DB-local** use case using `JdbcTemplate` and a `@Transactional` boundary through a Spring proxy. Snippets assume project imports and application wiring.

```java
public record CreateOrderRequest(
    UUID productId,
    int quantity
) {}

public record IdempotentResult(
    int status,
    String responseJson,
    boolean replayed
) {}

record StoredIdempotency(
    byte[] fingerprint,
    String state,
    int status,
    String responseJson
) {}
```

Service:

```java
@Service
public class CreateOrderService {

    private static final String OPERATION = "CREATE_ORDER";
    private final JdbcTemplate jdbc;

    public CreateOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED)
    public IdempotentResult create(
            UUID tenantId,
            String key,
            CreateOrderRequest request) {

        byte[] hash = RequestFingerprint.of(request);

        int claimed = jdbc.update(
            """
            INSERT INTO idempotency_request (
              tenant_id, operation, idem_key,
              payload_sha256, state, expires_at
            ) VALUES (?, ?, ?, ?, 'IN_PROGRESS',
                      CURRENT_TIMESTAMP + INTERVAL '24 hours')
            ON CONFLICT (tenant_id, operation, idem_key)
                DO NOTHING
            """,
            tenantId, OPERATION, key, hash
        );

        if (claimed == 0) {
            StoredIdempotency old = jdbc.queryForObject(
                """
                SELECT payload_sha256, state,
                       response_status, response_json::text
                FROM idempotency_request
                WHERE tenant_id = ? AND operation = ?
                  AND idem_key = ?
                """,
                (rs, row) -> new StoredIdempotency(
                    rs.getBytes("payload_sha256"),
                    rs.getString("state"),
                    rs.getInt("response_status"),
                    rs.getString("response_json")
                ),
                tenantId, OPERATION, key
            );

            if (!MessageDigest.isEqual(
                    old.fingerprint(), hash)) {
                throw new IdempotencyConflictException();
            }

            if (!"COMPLETED".equals(old.state())) {
                throw new OperationInProgressException();
            }

            return new IdempotentResult(
                old.status(), old.responseJson(), true
            );
        }

        UUID orderId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO orders (
                order_id, tenant_id, product_id,
                quantity, idem_key
            ) VALUES (?, ?, ?, ?, ?)
            """,
            orderId, tenantId,
            request.productId(), request.quantity(), key
        );

        jdbc.update(
            """
            UPDATE idempotency_request
               SET state = 'COMPLETED',
                   response_status = 201,
                   response_json = jsonb_build_object(
                       'orderId', ?::text,
                       'status', 'CREATED'
                   ),
                   updated_at = CURRENT_TIMESTAMP
             WHERE tenant_id = ? AND operation = ?
               AND idem_key = ?
            """,
            orderId.toString(),
            tenantId, OPERATION, key
        );

        String json = jdbc.queryForObject(
            """
            SELECT response_json::text
            FROM idempotency_request
            WHERE tenant_id = ? AND operation = ?
              AND idem_key = ?
            """,
            String.class,
            tenantId, OPERATION, key
        );

        return new IdempotentResult(201, json, false);
    }
}
```

Fingerprint helper:

```java
final class RequestFingerprint {

    private RequestFingerprint() {}

    static byte[] of(CreateOrderRequest request) {
        String canonical = "CREATE_ORDER:v1\n"
            + request.productId().toString()
            + "\n" + request.quantity();

        try {
            return MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }
}
```

### Assumptions to Understand Before Copying

- The project already provides `DataSource`, `JdbcTemplate`, `PlatformTransactionManager`, migrations, and validation.
- `CreateOrderService.create` is called **through the Spring proxy** so `@Transactional` applies; self-invocation does not start a new transaction.
- No external HTTP/Kafka calls occur inside this transaction.
- Code assumes `READ COMMITTED` and the schema/constraints from Section 8.
- `IdempotencyConflictException`/`OperationInProgressException` are domain exceptions needing definitions and response mapping.
- Key, tenant, and request body are validated before calling the service.
- `RequestFingerprint` covers only the two key fields of the current DTO; extending the schema requires updating canonicalization/versioning.
- Transaction commit happens when the service proxy returns successfully. The HTTP controller returns 201 only after the call completes; if commit fails, exceptions must map properly.
- `ON CONFLICT` can wait on concurrent transactions; configure appropriate transaction/DB lock timeouts and retryable error mapping if requests must fail fast.
- Never use a fake test `DataSource` to infer PostgreSQL unique-index behavior.

### Why Not Catch DataIntegrityViolationException and SELECT Immediately?

Another pattern uses a plain INSERT and catches duplicate-key exceptions. However, in PostgreSQL, a SQL error typically puts the transaction into a failed/rollback-only state; continuing with SELECTs inside the same transaction is unsafe without a savepoint or new transaction. `ON CONFLICT DO NOTHING` traverses the expected duplicate path **without raising a SQL error**. If using an exception branch, use a separate boundary to roll back first and then read in a new transaction.

## 11. HTTP Controller: Defining Transparent Response Replay

In the controller, the tenant must come from the authenticated security context, e.g., `AuthenticatedTenant.currentId()` (an application abstraction):

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final CreateOrderService service;
    private final AuthenticatedTenant tenants;

    OrderController(
            CreateOrderService service,
            AuthenticatedTenant tenants) {
        this.service = service;
        this.tenants = tenants;
    }

    @PostMapping
    ResponseEntity<String> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request) {

        UUID tenantId = tenants.currentId();
        IdempotentResult result =
            service.create(tenantId, key, request);

        return ResponseEntity.status(result.status())
            .header(
                "Idempotency-Replayed",
                Boolean.toString(result.replayed())
            )
            .contentType(MediaType.APPLICATION_JSON)
            .body(result.responseJson());
    }
}
```

`AuthenticatedTenant` is an illustrative interface/adapter, **not** a built-in Spring Security class. Production must read tenant from a verified principal/token and enforce authorization, never trusting client-supplied headers.

Example exception mapping:

```java
@RestControllerAdvice
class IdempotencyErrorAdvice {

    @ExceptionHandler(IdempotencyConflictException.class)
    ResponseEntity<Map<String, String>> conflict() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(Map.of("code", "IDEMPOTENCY_KEY_REUSED"));
    }

    @ExceptionHandler(OperationInProgressException.class)
    ResponseEntity<Map<String, String>> inProgress() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .header("Retry-After", "1")
            .body(Map.of("code", "REQUEST_IN_PROGRESS"));
    }
}
```

Exception classes/imports are omitted for brevity; this illustrates the application code boundary, not a standalone buildable project. With `INSERT ... ON CONFLICT` inside one transaction, duplicates usually block until the first transaction finishes and then replay `COMPLETED`; persisting `IN_PROGRESS` separately primarily applies to the claim-commit-before-work model in Section 13.

## 12. Isolation, Locking, and Resource Contention

### 12.1. Transaction Isolation Does Not Replace Unique Constraints

`READ COMMITTED` allows two transactions to both read “key absent” before inserting. `SERIALIZABLE` detects certain anomalies and forces retries, yet the application must still handle serialization failures cleanly; never drop unique business invariants by relying on isolation levels alone.

A PostgreSQL unique constraint protects key scope even when two application nodes insert simultaneously; it serves as a shared synchronization point across processes.

### 12.2. Row Locks Only Lock Existing Rows

`SELECT ... FOR UPDATE` on a key row that **does not exist yet** does not automatically act as a mutex for that key in PostgreSQL the way many assume. Both requests can still observe zero rows. Claim rows via unique insert/upsert, properly namespaced advisory locks, or another locking scheme tied to a stable identifier.

### 12.3. Bounded Blocking

If the first request holds its transaction too long, other requests wait on the unique conflict, tying up HTTP threads and DB connections. Bound:

- HTTP request timeouts and servlet thread pools.
- Database statement/lock timeouts or cancellation.
- Concurrent requests per key/tenant.
- Maximum transaction duration.
- Retry policies returning pending status instead of waiting indefinitely.
- Pool occupancy and blocked-statement metrics.

**Never make correctness depend on wait times.** If request B times out before A commits, B must be allowed to retry with the same key later; never switch to a new key “to go faster”.

### 12.4. Isolation During Parallel Testing

If one test shares a key with another test, they can accidentally conflict, producing false greens or false reds. Generate a distinct `UUID` per test, while ensuring **requests within the same test** intentionally share **that exact UUID**.

## 13. Long Workflows: Durable Reservation + Worker + Outbox

A single transaction wrapping all DB business updates fits short operations. For payments, shipping, Kafka, and slow remote calls, split them:

```mermaid
flowchart TD
    A["POST /orders, key K"] --> B["Atomic INSERT claim\nK + fingerprint"]
    B --> C{"Claim winner?"}
    C -->|"No"| D{"Stored state?"}
    D -->|"COMPLETED"| R["Replay stored result"]
    D -->|"IN_PROGRESS"| P["Return pending / bounded wait"]
    D -->|"Different payload"| X["409 key conflict"]
    C -->|"Yes"| E["Persist job + outbox\ncommit local transaction"]
    E --> F["Worker processes command"]
    F --> G["Remote provider with\nidempotency key K"]
    G --> H["Store durable outcome"]
    H --> I["Mark COMPLETED\nrespond or status endpoint"]
```

### Two Transactions, Two Responsibilities

**Claim transaction** persists (`tenant, operation, key, fingerprint, job_id, state=IN_PROGRESS, lease/fencing token`) and the command intent/outbox, then commits quickly.

**Work transaction(s)** execute local business effects and external steps per design, save results, and mark `COMPLETED` once conditions are met. Remote POSTs never run inside the claim transaction holding DB locks.

In this model, duplicate requests can observe real `IN_PROGRESS`. You can return `202 Accepted` with `operationId`/`Location` or `409` with `Retry-After` per contract. Once `COMPLETED`, return the same business result.

### Never Leave `IN_PROGRESS` Indefinitely

If a worker dies after claiming, state can get stuck. Include:

- `claimed_at`, `lease_until`, `attempt`, and worker ID.
- Heartbeat/lease renewal for long work.
- Recovery scanner or queue redelivery after lease expiry.
- **Fencing token**/version so an old worker cannot finalize a claim already taken over by a new worker.
- Reconciliation for remote unknown outcomes.
- Alerts/terminal states if unresolvable automatically.

Never let worker B take over simply because node B's wall clock is ahead; use DB/server time and guarded updates.

## 14. Lease Expiry and Fencing: Two Workers Can Be Alive Simultaneously

Suppose worker A claims operation K with version 3. It calls the provider and then suffers a GC pause. The lease expires, and worker B takes over with version 4. Worker A wakes up.

If code checks only `key=K`, A can write `COMPLETED` and overwrite B's result even though A lost authority.

### Guarded State Transition

Example:

```sql
UPDATE idempotency_job
SET state = 'COMPLETED',
    result_json = CAST(:result AS JSONB),
    completed_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant
  AND operation = :operation
  AND idem_key = :key
  AND state = 'IN_PROGRESS'
  AND lease_version = :expectedLeaseVersion;
```

Succeeds only if row count = 1. If 0, worker A must stop/reconcile without overwriting. If the external provider lacks fencing, two remote attempts might still occur; **provider-side idempotency keys** or reconciliation provide the extra layer of defense.

### Limits of Distributed Locks

A Redis lock with TTL does not protect you if a worker pauses long and resumes past its lease. Fencing/unique business constraints are still required. Locks can cut down duplicate work, yet **never replace** database correctness and provider idempotency.

## 15. TTL, Retention, and Key Reuse

Idempotency records do not necessarily have to live forever, yet deleting keys too early lets a late retry create a new order.

| Time Component | Question |
|---|---|
| Client retry window | How long might clients/gateways retry? |
| Queue redelivery window | How late might Kafka/SQS/RabbitMQ redeliver events? |
| Business settlement window | How late might payments/bookings confirm? |
| Idempotency key TTL | How long does the server retain results? |
| Business unique ID retention | How long does order/transaction identity persist? |
| Audit/compliance policy | What retention/deletion rules apply? |

### Safe Policies

- Document TTL and behavior when an expired key arrives.
- Never delete an `IN_PROGRESS` or `OUTCOME_UNKNOWN` record solely because time elapsed.
- Prune `COMPLETED` rows in batches to avoid locks and I/O spikes.
- Once TTL expires, business IDs/unique constraints or provider idempotency may still be needed to prevent duplicate effects.
- If keys are reusable after TTL, that constitutes **a new operation** per contract, yet APIs must avoid turning late retries into double charges.
- Never rely on cache eviction as the sole gate permitting a new charge.

### Cache-Aside Pitfall

Redis `SETNX` can atomically claim a key in Redis, yet PostgreSQL transactions do not share Redis atomicity. If Redis crashes/loses data after DB commit, the cache key disappears and retries can create a second order. Redis can serve as an optimization, while the source of truth/business idempotency needs durable persistence or reconciliation.

## 16. Crash Windows: Claim, Mutation, and Response

| Crash Point | DB-Local Atomic Transaction | Async External Workflow |
|---|---|---|
| Before claim | No effect | No job |
| After claim, before business work | Transaction rolls back; key uncommitted | Durable IN_PROGRESS; worker/recovery must resume |
| After business mutation, before DB commit | Same transaction rolls back key + order | If external provider processed: outcome unknown |
| After DB commit, before sending HTTP response | Order + response durable; retry replays | Completed state re-read or job awaiting reconcile |
| After remote provider success, before saving result | N/A if DB-only | Must query provider/retry same key; avoid double charge |
| After outbox publish, before marking published | If outbox exists, may republish | Consumer inbox/idempotency blocks duplicates |
| After lease timeout, old worker returns | N/A if no lease | Guarded fenced update prevents finalizing stale work |
| After 201 response, before event delivery | Order already exists | Outbox relay continues without creating a new order |

**Lesson:** “transaction committed yet client timed out” is a completely valid case and must have tests. The client not knowing the outcome does not mean the server didn't execute it.

### 16.1. Rollback Must Not Leave a Partially Successful Claim

With a single DB transaction:

```text
BEGIN
  INSERT idempotency_request (IN_PROGRESS)
  INSERT orders
  ERROR before UPDATE result
ROLLBACK

Expected:
  no idempotency_request
  no orders
```

If the claim lived in a separate transaction, state needs `RETRYABLE_FAILURE`/lease recovery rather than leaving an orphaned `IN_PROGRESS`. Tests must state explicitly which model is in use.

## 17. Should an HTTP 500 Status Be Cached/Replayed?

No single rule fits all APIs.

- **Validation rejections** before claim (e.g., negative quantity) can return `400` without storing the key; document this.
- **Permanent business rejections** (e.g., out-of-stock) can be stored as terminal results if retries must see the same outcome, or allowed to retry once conditions change—per contract.
- **Transient 503** prior to any side effect should generally allow retrying with the same key.
- **Unknown outcome** after calling a provider must not be prematurely treated as “definitely failed”; reconcile instead.
- **Internal 500** occurring after DB commit yet before response must recover using the stored success result, never returning 500 forever just because the previous attempt timed out.

If replaying error statuses, ensure error results commit **transactionally consistent with effects** and never accidentally turn transient failures into permanent ones.

### Replayed Responses May Contain Sensitive Data

Never store plain card data, access tokens, session cookies, passwords, or unnecessary raw PII. When persisting JSONB responses, define encryption/access/retention; return stored results only if the requester still has access rights. A cancelled/revoked order might need different response semantics from the initial snapshot—define this explicitly.

## 18. Payments and External APIs: Idempotency Must Cross Provider Boundaries

If checkout calls a payment provider, a unique order in PostgreSQL alone is insufficient: you can end up with one order and two charges.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant D as PostgreSQL
    participant P as Payment Provider
    C->>O: POST order (key K)
    O->>D: Claim K + job/outbox
    D-->>O: Commit
    O->>P: Authorize (provider key K:authorize)
    P-->>O: Authorization accepted
    Note over O,P: Network response may be lost
    C->>O: Retry POST order (key K)
    O->>D: Read existing K
    D-->>O: IN_PROGRESS or outcome unknown
    O->>P: Query/retry same provider key
    P-->>O: Existing authorization reference
    O->>D: Record durable result
    O-->>C: Same order/authorization result
```

### Provider Contract Checks

- Does the provider truly support `Idempotency-Key` or operation references?
- What are the key's scope, TTL, and collision behaviors?
- What error returns for same key with a different payload?
- After a timeout post-provider-commit, can you query by key?
- Does the provider return 409 in-progress, 200 replay, or something else?
- Can the provider succeed while a callback arrives late?
- Are authorize, capture, and refund/void separated with distinct keys?

WireMock only simulates **the semantics we configure**. A fake HTTP server does not grant idempotency to the app. Tests must maintain a request journal and fake provider state keyed by operation to prove no double charge/deduction occurred.

### Never Hold Database Locks Across Long HTTP Requests

Commit claim/job/outbox first, let a worker send the remote request, and persist the result afterward. DB unique constraints guard the logical operation; provider idempotency guards remote effects. If an external service has no idempotency API, you need reconciliation and business-specific compensation; never claim absolute exactly-once.

## 19. Idempotency at the Kafka Consumer: Inbox and Broker Offsets

An API may create one order, yet the outbox relay publishes `OrderCreated` twice (crashing after broker ACK before marking published). Consumers need their own idempotency.

### Inbox Pattern

```sql
CREATE TABLE consumed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Inside **one PostgreSQL transaction**:

```text
BEGIN
  INSERT INTO consumed_event(consumer_name, event_id)
    VALUES (:consumer, :eventId)
    ON CONFLICT DO NOTHING;
  IF inserted == 1:
      APPLY business projection/stock change;
      INSERT result outbox if needed;
COMMIT
Kafka acknowledgment / commit offset AFTER successful DB commit
```

Kafka offset commit **is distinct from** business-effect commit. After DB commit and before offset commit, a record may replay; the inbox stops double effects. Committing offsets before DB commit risks losing processing on crash. Do not treat `listener received 2 events` as a failure if the business effect occurred once per at-least-once semantics.

### Kafka Keys Are Not Idempotency Keys

- Kafka record keys govern routing/partitioning.
- Kafka offsets identify record positions in a partition.
- EventId is the business event identity for deduplication.
- HTTP Idempotency-Key identifies a user operation.

They can correlate via `operationId`/`sagaId`/`eventId`, yet may have different scopes. Never use offset as the sole dedup key: the same event can be republished at a new offset.

## 20. JUnit Integration Test: Real PostgreSQL and Concurrent Requests

A unit test calling a mock repository does not prove unique-index races. Here, **PostgreSQL Testcontainers** is essential. H2 or a `ConcurrentHashMap` has different locking/transaction semantics.

### 20.1. Spring Boot and Testcontainers Skeleton

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class ConcurrentIdempotencyIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("concurrency_it");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;

    // Tests shown below; Flyway/Liquibase must create tables first.
}
```

A real application requires the controller/service/schema from earlier sections, an authenticated user/tenant fixture, and an HTTP client. Using `RANDOM_PORT` exercises TCP, Servlet, transaction manager, and real PostgreSQL instead of just calling a Java method. **This skeleton is not a self-building project** without imports, config, security fixtures, and migrations.

### 20.2. Sending 16 Duplicate Requests Over a Start Barrier

Example with `java.net.http.HttpClient` and `ExecutorService`:

```java
@Test
void sameKeyInConcurrentRequests_createsOneOrder()
        throws Exception {

    String key = UUID.randomUUID().toString();
    UUID tenant = testAuthenticatedTenantId();
    String body = """
        {"productId":"53d10be5-ef7c-4d62-96fb-87f775fc3881",
         "quantity":2}
        """;

    int concurrency = 16;
    CountDownLatch ready = new CountDownLatch(concurrency);
    CountDownLatch start = new CountDownLatch(1);

    ExecutorService pool =
        Executors.newFixedThreadPool(concurrency);

    HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .build();

    try {
        List<Future<HttpResponse<String>>> futures =
            new ArrayList<>();

        for (int i = 0; i < concurrency; i++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                if (!start.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("start barrier timeout");
                }

                HttpRequest request = HttpRequest.newBuilder(
                        URI.create(
                            "http://localhost:" + port + "/api/orders"
                        )
                    )
                    .header("Content-Type", "application/json")
                    .header("Idempotency-Key", key)
                    .header("Authorization", testAuthorizationHeader())
                    .POST(
                        HttpRequest.BodyPublishers.ofString(body)
                    )
                    .build();

                return http.send(
                    request,
                    HttpResponse.BodyHandlers.ofString()
                );
            }));
        }

        assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
        start.countDown();

        List<HttpResponse<String>> replies = new ArrayList<>();
        for (Future<HttpResponse<String>> future : futures) {
            replies.add(future.get(20, TimeUnit.SECONDS));
        }

        assertThat(replies)
            .allSatisfy(reply ->
                assertThat(reply.statusCode()).isEqualTo(201)
            );

        assertThat(replies.stream()
            .map(HttpResponse::body)
            .distinct()
            .count()
        ).isEqualTo(1);

        Long orders = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM orders
            WHERE tenant_id = ? AND idem_key = ?
            """,
            Long.class, tenant, key
        );

        assertThat(orders).isEqualTo(1L);
    } finally {
        start.countDown();
        pool.shutdownNow();
    }
}
```

**Required test fixtures:** `testAuthenticatedTenantId()` and `testAuthorizationHeader()` are test-suite helpers that must yield valid identities pointing to the same tenant. Never spoof `X-Tenant` in production. Ensure enough connections/HTTP threads and proper timeouts. Query row counts scoped to **this test's** tenant+key; never count the entire table in parallel suites.

### 20.3. Right Conclusions from This Test

- 16 requests are **launched nearly simultaneously**; the start barrier creates contention pressure.
- All receive responses matching the contract with identical business results.
- PostgreSQL contains only one order for the key.

However, the scheduler could still run the first request fast enough before the other 15 enter the service. This test has value, yet **does not guarantee reproducing a race at the exact statement**. To prove the atomic boundary against `check-then-insert`, use a barrier/hook test as shown next.

## 21. Deterministic Race Test: Holding the First Transaction Right After Claim

A strong concurrency test controls the **meeting point**, not relying on `Thread.sleep(50)`.

### Scenario

```text
A enters CreateOrderService.
A INSERT key K succeeds but transaction is uncommitted.
A signals "claimed K" and waits on test-only latch.

B enters CreateOrderService with same K on another thread.
B attempts INSERT key K (unique index sees uncommitted conflict).
B must not create a second order.

Test releases A.
A inserts order + stored response, commits.
B's claim returns 0, reads existing result.

Assert:
  both calls resolve under bounded deadline,
  one order row and one completed key,
  same response payload,
  no deadlock/DB connection leakage.
```

### Where Should the Test Seam Live?

You can inject an interface like `AfterIdempotencyClaimHook`, whose production bean is a no-op and whose test bean awaits a `CountDownLatch` **after the claim INSERT, before business mutation**. This is **test-only instrumentation**; it does not alter the uniqueness algorithm. Ensure the hook never runs in production profiles and always releases in `finally` to avoid hanging CI.

A pseudo-interface:

```java
interface AfterIdempotencyClaimHook {
    void afterClaim(String key);
}

@Component
@Profile("!idempotency-race-test")
class NoOpClaimHook implements AfterIdempotencyClaimHook {
    @Override
    public void afterClaim(String key) {}
}

// Test-profile bean signals claimedLatch, awaits releaseLatch.
```

Never implement the hook by releasing the DB connection and resuming work in a separate transaction, as that changes the exact boundary under test. The hook sits **inside the first transaction**; thus the test needs a connection pool large enough for both A and B, otherwise B just waits for a connection without ever hitting the unique index.

### A Forbidden Inference

If A is paused and B times out before A is released, you cannot conclude “B was properly blocked by the unique constraint” from the timeout alone. Use instrumentation/DB traces confirming B actually reached the claim step, or release A and verify B takes the duplicate path without creating extra effects. Use bounded barriers and meaningful event probes.

## 22. Negative Tests: Same Key with Different Payload, Tenant, Operation

### Test A — Duplicate Key, Different Payload

```text
Given: tenant A, key K, quantity=2 is COMPLETED.
When:  tenant A sends key K with quantity=3.
Then:  409 IDEMPOTENCY_KEY_REUSED.
And:   Old order unchanged, no new order created.
```

Run both **sequentially** and **concurrently**: A sends quantity=2 and B sends quantity=3 with the same K nearly simultaneously. If A wins, B must conflict; if B wins, A conflicts. The test must not assume which wins unless the test explicitly controls claim order.

### Test B — Different Tenant, Same Key

```text
Given: authenticated tenants A and B, same string K.
When:  each tenant sends CREATE_ORDER with K.
Then:  A and B scopes remain isolated per contract.
And:   tenant B cannot read tenant A's response/order.
```

This tests **authorization + idempotency isolation**, not solely database uniqueness.

### Test C — Same Key for a Different Operation

If scope includes operation, `CREATE_ORDER/K` and `CANCEL_ORDER/K` may be two distinct actions. If policy mandates a global key per tenant, return conflict instead of silently reusing; never infer this just from the URI.

### Test D — Missing or Garbage Key

Check 400, length validation, content type, header casing per HTTP semantics, and ensure no DB write occurs. Never interpolate raw user-provided keys into SQL strings or sensitive logs.

### Test E — Retry After Lost Response

```text
Given: first request commits order O1, response deliberately dropped.
When: client retries same key and payload.
Then: server returns O1, no O2.
And: no additional payment/outbox effect beyond policy.
```

Use network fault injection or a test seam **after DB commit, before sending response**. Simply mocking the controller to throw an exception before the service does not prove this case.

## 23. Crashes, Rollbacks, and Partial External Side Effects

An important reliability test intentionally triggers a failure right **after claiming the key** yet **before committing the order**:

```text
A begins transaction.
A INSERT idempotency_request IN_PROGRESS.
A INSERT orders.
Test hook throws RuntimeException before stored response.
Transaction rolls back.

Expected:
  no order row,
  no idempotency row,
  retry with same key can become winner and succeed.
```

If the use case issues an **external payment authorization** before failing, a DB rollback does not cancel the payment. Tests must confirm remote outcomes require reconciliation, provider idempotency, and corresponding Saga/compensating actions. Never label an external side-effect flow “atomic DB idempotency” just because the local transaction rolled back cleanly.

### A Hazardous Concurrent Scenario

- Worker A claimed, sent payment, and paused.
- Lease expired; worker B took over.
- B sent payment again.
- A returned and overwrote the old response.

The solution requires **two layers**: provider idempotency to avoid duplicate charges and DB fencing/versioning to block stale workers from finalizing. Tests checking only `orders` row counts will miss double charges unless they inspect the provider ledger/journal.

## 24. Single-Flight, Caches, and Resources Under Load

**Single-flight** means multiple requests waiting on the same key share one work execution, typically via an in-process future/map. It reduces load yet does not provide durable idempotency across nodes.

| Mechanism | Benefit | Limitation |
|---|---|---|
| Local `ConcurrentHashMap<Key, Future>` | Cuts duplicate work within one JVM | Not shared across restarts/instances |
| Redis `SET NX` | Fast cross-node coordination | Redis expiry/DB dual-write gap; needs fencing |
| PostgreSQL unique constraint | Durable atomic key claim | Blocking/connection occupancy must be managed |
| Durable job + queue | Long-running ops without holding HTTP/DB locks | Complex lease/retry/state machine |
| Provider idempotency | Prevents duplicate remote effects per provider contract | Depends on provider scope/TTL/behavior |
| Business unique constraint | Long-term domain invariant guard | Does not replay HTTP responses automatically |

### Avoiding Turning a Duplicate Storm Into Connection Pool Exhaustion

If 1,000 duplicates with key K all block waiting on the first DB transaction, the pool can run out of connections and slow down other operations. Optimizations include:

- Returning `202`/pending per contract once the claim commits.
- Local single-flight to coalesce requests within an instance.
- Per-tenant/key rate limiting and bounded queues.
- Short DB claim transactions and async workers with durable outboxes.
- Timeouts/bulkheads instructing retries with the same key.
- Metrics for blocked duplicate counts, pool waits, and response latencies.

**Prioritize correctness before optimization.** Even with both cache and DB, cache misses/races must still funnel through the unique constraint as the ultimate source of truth.

## 25. Multi-Node and Multi-Region Consistency Limits

### Two Application Nodes Sharing One PostgreSQL Writer

A unique index on a single PostgreSQL writer typically provides a **linearization point** for local transaction claims: only one transaction succeeds in claiming within that database. Tests do not have to funnel all traffic through one node, and should test routing across two nodes when real deployments scale horizontally.

### Multi-Region Active-Active

If each region uses its own local database with asynchronous replication, both regions can **simultaneously claim the same key** before seeing each other's records. Per-DB idempotency is not global idempotency.

Design options:

1. Route the same key to a stable owning region/writer.
2. Use a strongly consistent shared claim store if global uniqueness is required.
3. Accept eventual collisions with explicit reconciliation/compensation.
4. Use global business identities at the provider/ledger as the final guardrail.
5. Document consistency boundaries and split-brain failure behaviors.

**Never claim** a single-node Testcontainers test proves global exactly-once across two regions.

### Database Failover

Even with a single primary writer, failover replication lag can affect whether recovery sees a committed claim record depending on durability/RPO. If requirements are strict, add separate failover/replication consistency tests; a single-instance PostgreSQL container is insufficient evidence.

## 26. Observing Idempotency in Logs and Metrics

To debug a duplicate incident, correlate across boundaries:

| Signal | Used to Verify |
|---|---|
| `tenantId` + operation + hashed key | Separate scopes without exposing raw keys |
| `requestId` | Distinguish HTTP attempts |
| `operationId` | Identify logical operations |
| `payloadFingerprint` | Detect key reuse mismatches |
| `claimOutcome` | WON, DUPLICATE, CONFLICT, IN_PROGRESS |
| `transactionOutcome` | COMMITTED, ROLLED_BACK, UNKNOWN |
| `orderId`/`paymentRef` | Link to real business entities |
| `outboxEventId`/`Kafka eventId` | Track publishing/replays |
| `leaseVersion` | Fence stale workers |
| `replayedResponse` | Identify cached/stored results |
| `dbLockWaitMs` | Spot hot-key contention |
| `duplicateSuppressedTotal` | Count attempts creating no new effect |

### Suggested Metrics

- Idempotency claim success/duplicate/conflict counts.
- In-progress age and stale claim counts.
- Wait time / DB lock contention / HTTP timeout counts.
- Ratio of replayed responses vs newly executed requests.
- Duplicate business-effect incidents (must stay 0 per invariant).
- Provider idempotency conflicts and unknown outcomes.
- Queue/backlog drain and outbox retry counts.
- PostgreSQL connection pool occupancy and transaction durations.

Never write full payment bodies, access tokens, or raw `Idempotency-Key` values to logs/public errors unnecessarily. Hash keys for correlation; stored DB responses may contain PII, so restrict access and retention.

## 27. Test Isolation and CI: Avoiding False Greens and False Reds

A stable concurrency test needs:

- Dedicated test data: `tenantId`, `key`, `orderId`/`requestId` created per scenario.
- Concurrent attempts **sharing the exact key and payload** when testing duplicates.
- PostgreSQL Testcontainers with real migrations and real unique constraints.
- Never use H2 to draw conclusions about PostgreSQL conflict waiting.
- Sufficient connection pool and server threads so requests genuinely reach the same boundary.
- Simultaneous start barrier, plus a test hook if forcing a race at claim time.
- Bounded futures/timeouts and `finally` releasing latches and shutting down executors.
- Never delete orders/idempotency rows while requests are still running.
- Auth fixtures sharing the same tenant for duplicate cases and distinct tenants for isolation cases.
- Never rely on `@Transactional` on JUnit to roll back HTTP `RANDOM_PORT` server transactions.
- Query the DB via an independent connection after HTTP response/service commit.
- If Kafka is involved, await outbox/consumer terminal states before cleanup.
- Expect retries/deadlocks/serialization failures per the isolation contract.
- Prevent `@DirtiesContext` or other test classes from altering shared config unexpectedly.
- Verify JUnit XML reports actually executed `*IT`; a green build skipping tests is not a PASS.

### Diagnostics When a Test Fails

| Symptom | Hypothesis | Probe |
|---|---|---|
| Two orders with same key | Missing/mis-scoped unique constraint; mutation before claim | Schema, SQL order, rows per tenant/key |
| One order yet two charges | Missing provider idempotency | Provider request journal, authorization refs |
| Duplicate request returns 500 | Conflict SQL exception aborted transaction | SQLSTATE, ON CONFLICT, TX boundaries |
| Request B hangs long | A holds transaction/unique-index lock | Pg locks, pool waits, transaction duration |
| Different payload gets replayed | Missing fingerprint check or bad canonicalization | Stored hash, operation fields |
| User B sees user A's result | Wrong tenant/authz scope | Principal, WHERE tenant clause, API response |
| Key stuck IN_PROGRESS after crash | Missing lease/recovery scanner | Claim age, fencing version |
| Retry creates another order after TTL | Premature cleanup, missing business guard | TTL, requestId/order uniqueness |
| Race test passes sometimes, fails sometimes | Requests didn't actually overlap | Barrier/hook, DB query traces |
| H2 passes, PostgreSQL fails | Driver/isolation/SQL semantics differ | Real Testcontainers, migrations |
| Kafka event emitted twice | At-least-once outbox relay | EventId and consumer inbox dedup |
| HTTP 201 yet DB lacks row | Responded before commit / wrong async contract | TX boundary, DB readback |

## 28. Practice Exercise: Concurrent Order Placement with the Same Key

**Context:** API `POST /api/orders` requires `Idempotency-Key`, authenticated tenant, product, and quantity. PostgreSQL stores `orders` and `idempotency_request`. `OrderCreated` may publish via transactional outbox. The payment provider is an HTTP stub supporting idempotency by `operationId`.

### Task A — Retry After Completion

**Given:** tenant T, key K, payload P.

**When:** POST P/K once successfully; resend P/K.

**Then:** same orderId/response per contract; PostgreSQL holds one order, outbox event created once.

### Task B — 16 Concurrent Requests

**Given:** same T/K/P, start barrier, and sufficient pool capacity.

**When:** 16 HTTP requests launch together via `RANDOM_PORT`.

**Then:** all outcomes match the contract (replay or pending followed by same-key retry), yielding only one order. If the contract specifies synchronous replay, assertions can require all statuses 201 and identical bodies. Never assume requests finish in submission order.

### Task C — Forcing Race at Atomic Claim

**Given:** request A inserted the claim uncommitted; a hook holds A.

**When:** B tries to claim the same K on another connection.

**Then:** B creates no second order; release A, both resolve cleanly; no deadlock and pool does not stay exhausted beyond deadline.

### Task D — Same Key, Different Payload

**Given:** K is claimed/completed with P1.

**When:** send K/P2 with a different quantity.

**Then:** 409 conflict per contract; never falsely replay as if P2 succeeded and create no new side effect.

### Task E — Lost Response and Crash

**Given:** order O1 and stored response committed.

**When:** response to client drops; client retries K/P.

**Then:** still returns O1, creates no O2. Next inject failure before DB commit; both claim and order roll back, allowing retry to legitimately become winner.

### Task F — External Payment

**Given:** provider stub returns response timeout **after creating** authorization A1.

**When:** worker/caller retries the same logical operation.

**Then:** provider records only one authorization; app reconciles by same key, yielding one order and no double charge. DB uniqueness alone is insufficient; verify the provider ledger/journal.

### Task G — TTL and Stale Claim

**Given:** COMPLETED key K and an IN_PROGRESS key K2 past its lease.

**When:** cleanup/recovery scanner runs.

**Then:** K is not deleted before the retention contract; K2 is handled by a worker with valid fencing, old worker cannot finalize stale results; zero duplicate effects.

### Evidence Sheet

| Boundary | Expected | Probe |
|---|---|---|
| HTTP/API | Retry contract/status/body | Real HTTP responses, replay header |
| Authentication | Proper tenant/user scope | Auth principal + cross-tenant test |
| Atomic claim | One winner | PostgreSQL unique key + insert count |
| Local transaction | Order/result commit or roll back together | JDBC readback |
| Concurrency | Requests genuinely overlap | Barrier + test-only claim hook |
| Result replay | Same orderId for same key/payload | Stored response + HTTP body |
| Payload mismatch | 409, no effect | Fingerprint + unchanged DB |
| External provider | No double charge | HTTP request journal, ledger/idempotency |
| Kafka/outbox | Single event effect | Outbox/eventId/inbox/offset per scope |
| Crash/recovery | Neither stuck nor wrongly recreated | DB job state, lease/fencing version |
| CI | Tests executed, resources clean | JUnit XML, cleanup assertions |

**Passing criteria:** at least one concurrent JUnit integration test via real HTTP + PostgreSQL Testcontainers, one same-key/different-payload case, and one rollback/retry or lost-response case; if the endpoint calls providers or produces Kafka events, measure external-to-DB side effects as well.

## 29. Pre-Merge Review Checklist

- [ ] Logical operation and key scope defined by tenant/user + operation?
- [ ] Key validated, never treated as a credential, tenant never read from untrusted headers?
- [ ] Same key/payload yields consistent result without repeating side effects?
- [ ] Same key/different payload returns conflict per contract?
- [ ] Client retries preserve the exact key across timeouts/network drops?
- [ ] Tests distinguish sequential retries from genuinely concurrent duplicate requests?
- [ ] Claims enforce proper PostgreSQL unique constraints, not merely check-then-act?
- [ ] If using row locks, understood that non-existent keys are not locked?
- [ ] DB mutations and stored responses share a transaction in DB-local patterns?
- [ ] Understood `@Transactional` proxy, isolation, and PostgreSQL `ON CONFLICT` semantics?
- [ ] Bounded timeouts/waits present; never hold DB locks across slow remote calls?
- [ ] Stored responses contain only replay-safe data with access controls enforced?
- [ ] Fingerprints canonicalized consistently regardless of JSON field order?
- [ ] Async claims support leases, retries, fencing, and reconciliation for stale workers?
- [ ] Key TTL and cleanup avoid letting late retries create contract-violating duplicates?
- [ ] External side effects have provider-side idempotency/reconciliation?
- [ ] Outbox/inbox and Kafka consumers prevent duplicate events/business effects?
- [ ] All failure branches classify outcomes cleanly: terminal, retryable, or outcome unknown?
- [ ] Tests include start barriers and test seams to force claim races when needed?
- [ ] Real PostgreSQL Testcontainers, migrations, and constraints applied?
- [ ] HTTP `RANDOM_PORT` tests never rely on JUnit rollbacks to clean up server transactions?
- [ ] Test data, tenants, keys, Kafka topics/groups, and provider states isolated?
- [ ] No cleanup runs while concurrent requests/consumer jobs are still active?
- [ ] Verified business effect counts, not solely HTTP statuses?
- [ ] Tests cause no deadlocks, resource leaks, or retry storms in CI?
- [ ] JUnit/Gradle/Maven actually execute required integration tests without silent skips?

## 30. Self-Check Questions

**1. Why is a sequential retry test insufficient to prove concurrent idempotency?** Because two requests can both pass check-then-act before either writes the key.

**2. Does an idempotency key automatically prevent duplicates?** No. You need scope, atomic claims, transactions, and result storage.

**3. Why put a unique constraint in the DB?** It establishes a synchronization boundary across threads and multiple nodes sharing the DB.

**4. Is `synchronized` on a service bean sufficient across 3 JVMs?** No. That mutex only applies inside one process/instance.

**5. Does PostgreSQL `SELECT FOR UPDATE` on a non-existent key lock that key?** Not as commonly assumed; use a unique claim insert or dedicated locking mechanism.

**6. How must same key with different payload be handled?** Return a conflict per contract after comparing fingerprints, rather than replaying it as equivalent.

**7. Why can hashing raw JSON cause false mismatches?** JSON properties can change order without changing data meaning.

**8. If a client loses the response after DB commit, does retrying create a new order?** No. The server reads and returns the stored result for that key.

**9. Do two tenants using the same key string always conflict?** No if scope includes tenant; authorization must still be enforced.

**10. Why doesn't `@Transactional` on a controller/test protect an HTTP provider?** The provider has its own transactions and resources, outside the local DB transaction.

**11. Is catching a duplicate SQL error inside a PostgreSQL transaction and immediately SELECTing always safe?** No. The transaction may be failed/rollback-only; use `ON CONFLICT` or a fresh boundary.

**12. Why bound transaction duration when many duplicates arrive?** They can queue on the unique-index lock and exhaust connections/threads.

**13. Is `IN_PROGRESS` always visible in PostgreSQL when claim and order share a transaction?** No. Uncommitted rows are invisible; duplicates wait for commit and then see `COMPLETED`.

**14. Why do async claims require leases/fencing?** Dead/paused workers can trigger takeover by another worker; stale workers must not overwrite results.

**15. Is key TTL expiration automatically safe for creating a new order on replay?** No. Late retries can cause duplicates; retention/business uniqueness policies are needed.

**16. Does Redis `SETNX` replace a PostgreSQL unique order guard?** No if Redis and PostgreSQL do not commit atomically and caches/locks can be lost.

**17. Is one order with two payments fully API-idempotent?** No. External-to-DB side effects must be guarded too.

**18. Can Kafka group offsets replace an inbox `eventId`?** No. Events can be replayed/republished at new offsets.

**19. Do 16 requests starting on one latch guarantee colliding inside the DB?** Not strictly. A test-only barrier after claim is needed to reproduce the race deterministically.

**20. What is the core question of an idempotency integration test?** **When multiple attempts for the same operation arrive concurrently, does the system deterministically pick a single winner, protect all side effects, and return the right result after errors/retries?**

**Conclusion:** Idempotency keys under concurrent duplicate requests are a **synchronization and transaction problem**, not merely caching results by key string. PostgreSQL unique constraints and atomic claims can guarantee a single local business effect in one transaction; payload fingerprints and tenant scoping prevent bad replays; bounded waits, leases/fencing, and response retention enable recovery when connections drop or workers die. Across payments, Kafka, and external dependencies, extend protection with provider idempotency, outbox/inbox, and reconciliation. Integration tests using real HTTP, JUnit concurrency barriers, Spring TestContext, and PostgreSQL Testcontainers must verify **both response states and post-commit side effects** so you can be confident the system creates no duplicates even when requests arrive simultaneously across multiple application nodes.
