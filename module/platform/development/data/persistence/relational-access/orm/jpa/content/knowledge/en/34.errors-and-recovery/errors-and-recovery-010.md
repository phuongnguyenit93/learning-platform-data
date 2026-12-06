# Designing Retries Around Idempotency and Business State in JPA

In Java applications using JPA, errors can arise from `OptimisticLockException`, deadlocks, lock timeouts, database failovers, lost connections, or an HTTP request resent after a client failed to receive a response. Such *transient failures* are sometimes worth retrying. Yet poorly designed retries cause severe bugs: **creating duplicate orders, deducting inventory twice, double-charging payments, sending duplicate emails, or writing an obsolete business state**.

This article **"Designing Retries Around Idempotency and Business State"** belongs to the **Errors and Recovery** chapter of the **Data Persistence Relational Access ORM JPA** module. The focus is coordinating:

- **Idempotency:** resending the same logical request does not repeat unintended business side effects.
- **Business state machine:** tracking whether an operation succeeded, is in progress, is waiting to retry, failed permanently, or has an uncertain outcome.
- **Transaction and retry boundaries:** each attempt uses a valid transaction/persistence context; on failure, roll back before retrying.
- **Crash recovery:** unique constraints, outbox/inbox, retry backoff, third-party idempotency keys, and reconciliation.

> **Principle:** Never retry solely because an exception occurred. Determine upfront **what already happened**, **what may not have happened**, and **whether current business state allows re-execution**.

---

## 1. Opening Scenario: Timeout After Creating an Order

Client sends:

```http
POST /orders
Idempotency-Key: 7ac2c3e6-a463-4e49-9c4f-a8a31ca9db40
Content-Type: application/json

{
  "productId": 20,
  "quantity": 2
}
```

Server executes:

```text
BEGIN TRANSACTION
  INSERT purchase_orders(id=100, ...)
  UPDATE products SET stock = stock - 2
COMMIT
```

Yet the HTTP connection drops **after commit, before the client receives the response**. The client sees a timeout and resends the request.

If every service invocation creates a new Order:

```text
Attempt 1: Order#100, stock -2, COMMIT
Attempt 2: Order#101, stock -2, COMMIT
```

The client wanted **one** order, yet the system created **two**. A timeout does not prove the DB transaction rolled back; this is a critical failure window that retry design must cover.

## 2. What Is Idempotency?

In mathematics, an idempotent transformation satisfies:

\[
f(f(x)) = f(x)
\]

In applications, view it through the **observable effect of the same business intent**, not "the Java method only runs once."

| Operation | If called twice | Idempotent in the common sense? |
|---|---|---|
| `SET order.status = CANCELLED` | Final status remains CANCELLED | Possibly, if no repeated side effects emit |
| `stock = stock - 2` | Total deducted is 4 | No |
| `CREATE Order` with newly generated ID | Two Orders | No |
| `charge(100_000)` without a key | Two charges | No |
| Return stored result by idempotency key | Same business result | Achievable |
| `DELETE resource` | Resource ultimately absent | Possibly by state; response status may differ |

**An SQL statement that looks data-idempotent may not be side-effect-idempotent**: updating a status could emit a Kafka event each time or trigger a counter increment.

## 3. Expressing "Exactly Once" Carefully

A message can be delivered twice; a worker can run validations multiple times; a database can roll back one attempt and commit the next.

Pragmatic goal:

- **At-least-once delivery** is acceptable.
- **Business effects** are protected from duplication via unique keys, CAS, and state machines.
- Events and consumers deduplicate.
- Third parties are called using idempotency keys or result reconciliation.
- After crashes, the system resumes from committed state.

No single `@Retryable` or `@Transactional` annotation turns HTTP, DB, and message brokers into a magic end-to-end exactly-once system.

## 4. Distinguishing Retry, Duplicate, and New Command

**Retry:** same intent, same idempotency key; e.g., user clicked "Place Order" once yet the network timed out.

**Duplicate delivery:** the same message/event redelivered by a broker due to a lost ACK.

**New command:** the user genuinely wants to place a second identical order.

If deduplication relied solely on the body:

```json
{"productId":20,"quantity":2}
```

two legitimate orders with identical items would be wrongly merged. Conversely, if a client retries using a **new key**, both attempts appear as two independent intents.

Hence, idempotency keys belong to the **command contract**, not merely a hash of payload data.

## 5. How Should Idempotency Keys Be Scoped?

A reference identity:

```text
tenantId
+ operationType
+ idempotencyKey
```

Example:

```text
tenant=acme
operation=CreateOrder
idempotencyKey=7ac2c3e6-a463-4e49-9c4f-a8a31ca9db40
```

Requirements:

- Clients generate a new key for each new intent.
- Clients retain the exact same key when retrying an existing intent.
- Servers scope keys by tenant/principal and operation appropriately.
- Keys never replace authentication or authorization.
- Servers reject key reuse with a different request payload.
- Enforce key length limits, rate limits, and retention policies.

A random UUID is a practical choice; the exact format should be specified in the API contract.

## 6. How Keys Differ from Other IDs

| ID type | Purpose |
|---|---|
| Idempotency key | Identifies one logical command |
| Entity ID `orderId` | Identifies one Order |
| Provider payment reference | Identifies an effect at a payment gateway |
| Message/event ID | Deduplicates a delivery |
| `@Version` | Detects stale updates on an entity |
| Correlation/trace ID | Tracks logs across services |

`@Version` does not prevent creating two Orders with different IDs. An event ID alone does not prevent two payment attempts with identical business meaning.

## 7. Checking Request Fingerprints

If the same key arrives with a different body, the server must reject it per policy rather than altering the meaning of the registered operation.

Example:

```text
K → CreateOrder(product=20, quantity=2)
K → CreateOrder(product=20, quantity=5)
```

That is a **key reuse conflict**, not a valid retry.

You can store the SHA-256 of a *canonicalized request*:

```java
byte[] canonical = canonicalEncoder.encode(command);
byte[] digest = MessageDigest
    .getInstance("SHA-256")
    .digest(canonical);
String hash = HexFormat.of().formatHex(digest);
```

`canonicalEncoder` is an illustrative abstraction. Define rules for JSON field ordering, Unicode normalization, decimal numbers, defaults, operation/API versions, and business-significant fields. Never hash raw JSON bytes if client serialization varies for identical semantics.

## 8. TTL / Retention Affects Correctness

A sample policy:

```text
CreateOrder key retention:
  72 hours after terminal result

Same key within retention:
  replay result / pending

After retention:
  dedupe based on that key is no longer guaranteed
```

These numbers are examples, not universal standards. Retention must exceed the longest expected retry window across clients, queue redeliveries, outages, and business risk.

For Payments, business uniqueness and provider references may need longer retention than an HTTP idempotency table's TTL. Purging keys too soon allows late retries of old operations to create duplicate effects.

---

## 9. Why Is Business State Needed?

A unique key prevents duplicating one request record, yet does not tell you:

- Was the Order already created and committed?
- Is a worker currently processing it?
- Is there an external payment gateway call with an uncertain outcome?
- Can we retry immediately or must we wait?
- Was the failure permanent?
- On client retry, what response should be returned?

That is why idempotency must pair with an **operation state machine**.

## 10. Idempotency Operation State Machine

A reference model:

```text
RECEIVED
IN_PROGRESS
SUCCEEDED
RETRY_WAIT
FAILED_FINAL
NEEDS_RECONCILIATION
```

| State | Meaning | What should a duplicate request do? |
|---|---|---|
| `RECEIVED` | Registered, not yet claimed | Claim / return pending per policy |
| `IN_PROGRESS` | An attempt is actively executing | Do not run concurrently, return pending |
| `SUCCEEDED` | Effects committed, result stored | Replay stored result |
| `RETRY_WAIT` | Transient error, waiting for next attempt | Return pending / `Retry-After` |
| `FAILED_FINAL` | Terminal business error | Replay terminal outcome |
| `NEEDS_RECONCILIATION` | External or commit outcome uncertain | Query authoritative state |

State names may vary. What matters is defining **business meaning and allowed transitions** explicitly.

## 11. State Diagram

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: register key
    RECEIVED --> IN_PROGRESS: claim
    IN_PROGRESS --> SUCCEEDED: committed effect
    IN_PROGRESS --> RETRY_WAIT: transient failure
    IN_PROGRESS --> FAILED_FINAL: definitive business failure
    IN_PROGRESS --> NEEDS_RECONCILIATION: unknown effect
    RETRY_WAIT --> IN_PROGRESS: due and claimed
    NEEDS_RECONCILIATION --> SUCCEEDED: confirmed success
    NEEDS_RECONCILIATION --> RETRY_WAIT: confirmed safe to retry
    NEEDS_RECONCILIATION --> FAILED_FINAL: definitive failure
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
```

Never let a duplicate request transition terminal `SUCCEEDED` back to `IN_PROGRESS`. Reversing a business action like a refund is a **new command**, never a retry of the `CreatePayment` command.

## 12. Operation Status Differs from Order Status

Example:

```text
IdempotencyOperation.status = SUCCEEDED
PurchaseOrder.status = PENDING_PAYMENT
PaymentAttempt.status = PROCESSING
```

This is completely valid when `CreateOrder` is defined as "order created successfully," not "payment collected successfully."

Each state machine owns its own meaning:

- Request registry: how far has this logical command progressed?
- Order: business lifecycle state of the order.
- PaymentAttempt: gateway integration state.
- Outbox: whether the message was published.

Never collapse all of them into a single `processed` boolean.

## 13. Retriable Does Not Mean Unapplied

A timeout error can happen **after the effect already succeeded**.

Example:

```text
Gateway receives charge
Gateway charges successfully
Gateway returns response
Network drops response
Worker gets timeout
```

The worker does not know whether it succeeded or failed. The proper state is `UNKNOWN`/`NEEDS_RECONCILIATION`, not assuming `FAILED_RETRYABLE` and sending a brand-new charge.

**Retry classification must account for effect certainty**, not just the exception type.

## 14. Terminal Errors from Domain Policy

Examples:

- Invalid input.
- Unauthorized.
- Order already `CANCELLED`.
- Payment definitively declined by provider.
- Product not purchasable per contract.
- Idempotency key reused with a different request.

These errors are normally not cured by exponential backoff. For the same command, store `FAILED_FINAL` and replay the failure. If the user fixes inputs or options, that is a **new command with a new key**.

## 15. Common Transient Errors

Examples:

- Deadlocks.
- Serialization failures.
- Optimistic lock conflicts, **when current business state still allows re-evaluation**.
- Lock timeouts.
- Temporary database connection loss.
- HTTP 503/429 from dependencies whose contracts permit retries.
- Temporary broker unavailability.

Even here, retrying is safe only when the operation is idempotent or wrapped in proper deduplication/transaction guards.

---

## 16. Designing the `idempotency_operations` Table

Reference DDL:

```sql
CREATE TABLE idempotency_operations (
    id VARCHAR(36) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    operation_type VARCHAR(80) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    result_http_status INTEGER,
    result_json TEXT,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP,
    lease_owner VARCHAR(128),
    lease_expires_at TIMESTAMP,
    fencing_token BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    CONSTRAINT uq_idempotency_scope UNIQUE (
        tenant_id, operation_type, idempotency_key
    ),
    CONSTRAINT ck_idempotency_status CHECK (
        status IN (
            'RECEIVED', 'IN_PROGRESS', 'SUCCEEDED',
            'RETRY_WAIT', 'FAILED_FINAL', 'NEEDS_RECONCILIATION'
        )
    )
);
```

This is an illustrative schema; add indexes for due jobs and retention cleanup. Because `result_json` may hold sensitive data, apply appropriate authorization, encryption, and retention.

## 17. Why Must UNIQUE Live in the DB?

A race-prone pattern:

```java
if (repo.findByKey(key).isEmpty()) {
    repo.save(new Operation(key));
}
```

Two threads both see K missing and both INSERT. Java `findByKey()` alone cannot protect uniqueness across concurrent transactions.

A **DB UNIQUE constraint** arbitrates who owns the operation record. The application handles winner/duplicate paths from committed state.

## 18. Duplicate INSERTs Can Fail the Transaction

Trying to INSERT a duplicate unique key can trigger a DB constraint exception and put the JPA transaction into rollback-only.

Avoid:

```java
@Transactional
public Result process() {
    try {
        insertIdempotencyRecord();
    } catch (DataIntegrityViolationException duplicate) {
        return repository.readExistingResult(); // May run inside broken tx.
    }
}
```

Roll back the failed transaction first and **read inside a new transaction**, or use a database-specific atomic upsert with explicit semantics.

If the winning transaction is still uncommitted, the duplicate path may have to wait or return pending; never treat key existence alone as proof the request succeeded.

## 19. PostgreSQL `ON CONFLICT`

DB-specific example:

```sql
INSERT INTO idempotency_operations (
    id, tenant_id, operation_type, idempotency_key,
    request_hash, status, created_at, updated_at
)
VALUES (
    :id, :tenant, 'CreateOrder', :key,
    :hash, 'RECEIVED', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
)
ON CONFLICT (tenant_id, operation_type, idempotency_key)
DO NOTHING;
```

When affected rows = 0, read the existing operation and **compare `request_hash`**. Never assume `DO NOTHING` means the duplicate request is valid.

`ON CONFLICT` is PostgreSQL-specific, not portable JPQL. SQL Server, MySQL, and Oracle have distinct upsert syntax and concurrency behaviors that must be tested.

## 20. Fingerprint Mismatches Must Be Rejected

Pseudo-code:

```java
Operation existing = repository.findByScope(
    tenantId, operationType, idempotencyKey
).orElseThrow();

if (!existing.getRequestHash().equals(requestHash)) {
    throw new IdempotencyKeyReuseException();
}

return resolveByStatus(existing);
```

`resolveByStatus()` replays `SUCCEEDED`, returns pending for `IN_PROGRESS`, or routes to reconciliation if unknown.

Never let the same key switch payloads, even if the prior operation sits in `RETRY_WAIT`.

## 21. Stored Results Are Part of the Contract

Once the server commits `CreateOrder`, store enough data so duplicate requests receive **the same business result**, such as Order ID, Location, and HTTP status code.

```json
{
  "operationId": "op-100",
  "status": "SUCCEEDED",
  "httpStatus": 201,
  "response": {
    "orderId": 100,
    "state": "CONFIRMED"
  }
}
```

You do not necessarily have to store every response header; define API policies, security, and serialization versioning explicitly.

---

## 22. Model A: Operations Within a Single Database

When the entire business operation resides in one DB resource, a single transaction can commit:

```text
BEGIN
  INSERT idempotency record with UNIQUE key
  UPDATE products to reserve stock
  INSERT purchase_orders
  UPDATE idempotency record to SUCCEEDED + stored response
COMMIT
```

If the transaction rolls back, all effects roll back together. If commit succeeds yet the HTTP response drops, client retries read the stored operation result and **never create a second order**.

This model is generally simpler than workflows calling external systems.

## 23. Atomic Stock Decrement

```sql
UPDATE products
SET stock = stock - :quantity,
    version = version + 1
WHERE id = :product_id
  AND tenant_id = :tenant_id
  AND stock >= :quantity
  AND :quantity > 0;
```

The service must inspect affected rows:

- 1 row: stock reserved in the transaction.
- 0 rows: insufficient stock, missing product, wrong tenant, or invalid quantity.
- Rollback: stock reservation rolls back.

Never read `stock=5` and let two transactions unconditionally execute `SET stock=3`. When using `@Version` in JPA, native SQL writers must also maintain the version contract.

## 24. Domain Methods Guard State Transitions

Entity:

```java
public enum OrderStatus {
    NEW, CONFIRMED, CANCELLED
}
```

```java
public void confirm() {
    if (status != OrderStatus.NEW) {
        throw new IllegalStateException(
            "Only NEW orders can be confirmed"
        );
    }
    status = OrderStatus.CONFIRMED;
}
```

On a retry with the same key after success, do not call `confirm()` again; return the stored result.

If a **new key** requests confirming an already `CONFIRMED` Order, domain policy decides between idempotent success or conflict. If the Order is already `CANCELLED`, never force it back to `CONFIRMED` merely because an earlier retry classifier saw `OptimisticLockException`.

## 25. `@Version` Does Not Prevent Duplicate Order Creation

```java
@Version
private Long version;
```

protects write-write conflicts on **one specific entity**.

If request A creates `Order#100` and request B creates `Order#101`, they have different IDs, so no optimistic conflict occurs between them.

Idempotency keys / unique business references are required to prevent duplicate CREATE effects. `@Version` and idempotency solve different problems.

## 26. Minimal JPA Operation Entity

```java
@Entity
@Table(
    name = "idempotency_operations",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_idempotency_scope",
        columnNames = {
            "tenant_id", "operation_type", "idempotency_key"
        }
    )
)
public class IdempotencyOperation {

    @Id
    private String id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "operation_type", nullable = false)
    private String operationType;

    @Column(name = "idempotency_key", nullable = false)
    private String key;

    @Column(name = "request_hash", nullable = false)
    private String requestHash;

    @Enumerated(EnumType.STRING)
    private OperationStatus status;

    @Column(name = "result_http_status")
    private Integer resultStatus;

    @Lob
    @Column(name = "result_json")
    private String resultJson;

    @Version
    private Long version;

    protected IdempotencyOperation() {}

    public void succeed(int httpStatus, String json) {
        if (status != OperationStatus.RECEIVED
                && status != OperationStatus.IN_PROGRESS) {
            throw new IllegalStateException("Invalid state");
        }
        status = OperationStatus.SUCCEEDED;
        resultStatus = httpStatus;
        resultJson = json;
    }
}
```

```java
public enum OperationStatus {
    RECEIVED, IN_PROGRESS, SUCCEEDED,
    RETRY_WAIT, FAILED_FINAL, NEEDS_RECONCILIATION
}
```

**Abbreviated example:** when pairing with the schema in section 16, add mappings/initialization for timestamps, `attempt_count`, `fencing_token`, and lease fields before running in production. The snippet illustrates the JPA state machine placement, not a complete buildable project.

## 27. Single-Transaction Application Service

Pseudo-code:

```java
@Transactional
public CreateOrderResult createOrder(
        String tenantId,
        String key,
        CreateOrderCommand command) {

    String hash = requestHasher.hash(command);

    IdempotencyOperation op =
        operationFactory.newReceived(
            tenantId, "CreateOrder", key, hash
        );
    em.persist(op);

    int reserved = productRepository.reserveAtomically(
        tenantId,
        command.productId(),
        command.quantity()
    );

    if (reserved != 1) {
        throw new InsufficientStockException();
    }

    PurchaseOrder order = PurchaseOrder.create(command);
    em.persist(order);
    em.flush(); // If DB-generated ID is needed.

    CreateOrderResult result =
        new CreateOrderResult(order.getId(), "CONFIRMED");

    op.succeed(201, jsonWriter.write(result));
    return result;
}
```

Repositories, factories, and DTOs/exceptions are **illustrative abstractions**. Production code must define tenant authorization, entity mappings, transaction managers, and outboxes explicitly.

Key points:

- Operation record, stock update, Order, and stored result **commit in the same transaction**.
- UNIQUE conflicts must be resolved at the proper transaction boundary.
- Clients receive success only after the transaction interceptor completes commit.
- Never call payment gateways, email clients, or brokers directly inside the transaction expecting them to roll back with the DB.

## 28. Creating a Result Object Does Not Mean Committed

In Spring:

```java
@Transactional
public Result create() {
    repository.save(...);
    return Result.success();
}
```

The method body can return before the Spring interceptor flushes/commits. Commit can still fail after `return`.

Therefore:

- Never log "committed success" before the transaction finishes.
- Never emit external events prior to commit.
- If commit succeeds yet the HTTP response drops, the stored idempotency result supports replay.
- If the commit outcome is uncertain, query authoritative DB state by idempotency key.

## 29. Duplicate Key Race Between Two Transactions

```text
A: INSERT key=K
B: INSERT key=K → waits or hits duplicate
A: COMMIT
B: duplicate conflict
B: ROLLBACK
B: fresh transaction SELECT operation(K)
B: check hash + state
B: replay result / pending
```

If B keeps running SELECT inside a transaction aborted by a constraint exception, it can hit follow-up errors or roll back at the end. Keep duplicate resolution outside the failed transaction.

## 30. Spring Facade and Transactional Attempts

A pattern with clear boundaries:

```java
@Service
public class OrderFacade {
    private final OrderAttemptService attempts;
    private final IdempotencyReader reader;

    public OrderFacade(
            OrderAttemptService attempts,
            IdempotencyReader reader) {
        this.attempts = attempts;
        this.reader = reader;
    }

    public CreateOrderResult create(
            String tenant,
            String key,
            CreateOrderCommand command) {
        try {
            return attempts.execute(tenant, key, command);
        } catch (DuplicateIdempotencyKeyException ex) {
            return reader.resolveExisting(
                tenant, key, command
            );
        }
    }
}
```

`attempts.execute()` lives in a separate bean with `@Transactional`. `reader.resolveExisting()` runs inside a **new/valid read transaction** comparing fingerprints and state.

In real Spring apps, violations may be wrapped as `DataIntegrityViolationException`; never catch every DB constraint error assuming it is a duplicate idempotency key. Classify the constraint accurately, or use atomic upserts instead of exception-driven control flow.

---

## 31. Model B: Workflows Calling External Services

When charging via a payment gateway, JPA `@Transactional` **does not enlist HTTP calls in the database transaction**.

Anti-pattern:

```java
@Transactional
public void pay(Order order) {
    em.persist(new PaymentAttempt(...));
    gateway.charge(order.amount()); // External effect.
    order.markPaid();
}
```

If the gateway charge succeeds yet DB commit fails, retrying can charge twice.

Separate **DB state registration**, **external calls**, **result reconciliation**, and **business confirmation**.

## 32. Designing Payment Flows with Explicit State

```text
T1 (DB):
    Create PaymentAttempt(PENDING, providerKey=stable)
    Create OutboxMessage(ChargeRequested)
    COMMIT

Worker:
    Claim PaymentAttempt
    Call gateway with same providerKey
    Receive result or timeout

T2 (DB):
    Store PaymentAttempt outcome
    If confirmed success: update Order to PAID
    Store OutboxMessage(PaymentSucceeded)
    COMMIT
```

If the worker crashes, outbox/job records remain so the workflow can resume. If the provider times out, never mint a new provider key.

## 33. `PaymentAttempt` State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: create
    PENDING --> PROCESSING: claim
    PROCESSING --> SUCCEEDED: provider confirmed charge
    PROCESSING --> DECLINED: definitive decline
    PROCESSING --> UNKNOWN: timeout or ambiguous result
    UNKNOWN --> SUCCEEDED: reconcile confirms charge
    UNKNOWN --> DECLINED: reconcile confirms decline
    UNKNOWN --> PROCESSING: safe same-key retry
    PROCESSING --> RETRY_WAIT: safe transient failure
    RETRY_WAIT --> PROCESSING: due retry
```

**`UNKNOWN` differs from `FAILED`.** A gateway timeout does not mean the charge failed to go through.

## 34. Provider Idempotency Keys Must Be Stable

Example:

```http
POST /charges
Idempotency-Key: payment-attempt-8d67...
Content-Type: application/json

{
  "amount": 150000,
  "currency": "VND",
  "paymentMethodToken": "..."
}
```

Verify the payment provider's contract:

- Which endpoints support idempotency keys?
- How are keys scoped per merchant/account?
- How long is retention?
- How is same key with a different request handled?
- Does timeout followed by retrying the same key return the prior result, or can it create a new effect?
- Is there a lookup API by merchant reference / provider transaction ID?

Never assume all gateways share identical policies.

## 35. Timeouts Do Not Tell You Whether the Charge Happened

```mermaid
sequenceDiagram
    participant W as Worker
    participant G as Payment Gateway
    participant DB as Local Database
    W->>G: Charge(reference=K)
    G->>G: Charge succeeds
    G--xW: Response lost / timeout
    W->>DB: Mark UNKNOWN
    W->>G: Lookup result by reference K
    G-->>W: Already succeeded
    W->>DB: Commit SUCCEEDED, no second charge
```

If the gateway lacks a reliable lookup API, define a reconciliation / manual review policy. **Never send a new charge with a new key merely because of a timeout.**

## 36. Two Layers of Idempotency Must Work Together

**API layer:**

```text
(tenant, CreatePayment, client idempotency key)
→ one PaymentAttempt/resource
```

**Gateway layer:**

```text
PaymentAttempt.providerReference
→ one provider charge effect per contract
```

API deduplication alone will not prevent a worker from sending two gateway charges if each retry generates a different provider key.

A unique gateway key alone will not stop the API from creating two `PaymentAttempt` rows with two references for the same client command.

## 37. Uncertain Commit Outcomes

A database client sends COMMIT and loses connection before receiving ACK. The DB may or may not have committed.

Never reason:

```text
commit() threw exception
⇒ definitely rolled back
⇒ just create a new payment
```

Look up the committed operation/business resource by key inside a fresh transaction. For external gateways, inspect provider results. When still unverified, remain in `NEEDS_RECONCILIATION` rather than causing double effects.

## 38. Transactional Outbox

```text
BEGIN DB TRANSACTION
    UPDATE Order / PaymentAttempt
    INSERT OutboxMessage
COMMIT

Outbox publisher:
    Read committed messages
    Publish to broker
    Mark delivered / retry
```

An outbox closes the "DB committed then process crashed before publishing" window. Yet the publisher can still duplicate deliveries if it crashes after publishing and before marking delivered.

Therefore consumers need idempotency/inboxes.

## 39. Inbox and Message Deduplication

Illustrative schema:

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(80) NOT NULL,
    message_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
```

For a **local DB effect**, the consumer can run in one transaction:

1. INSERT message ID marker.
2. Execute business DML.
3. COMMIT both marker and effect.

If redelivered, the unique constraint blocks repeated effects.

When a consumer calls an **external provider**, the local DB marker is not atomic with the provider; stable provider idempotency keys and reconciliation remain required.

## 40. Message ID Differs from Business Operation ID

Brokers can redeliver the same message ID. Producers can also accidentally emit two events with different IDs for **the same `PaymentAttempt`**.

Deduplicate across levels:

- Message ID: duplicate delivery.
- Business operation ID: duplicate intent/effect.
- External provider reference: duplicate remote charge.
- Unique DB constraints/versions: concurrent write safety.

No single ID eliminates all classes of duplication.

## 41. Out-of-Order Events and State Transitions

Suppose events arrive out of order:

```text
PaymentSucceeded(attempt=321, version=3)
PaymentProcessing(attempt=321, version=2)
```

If a consumer blindly overwrites status from the latest received event, state can **regress** from `SUCCEEDED` to `PROCESSING`.

Enforce event sequence/versions, allowed-transition guards, and authoritative lookups. Terminal states must never be overwritten by older events.

---

## 42. Retry Only Suitable Errors

| Scenario | Retriable? | Notes |
|---|---|---|
| Deadlock | Usually yes | Fresh transaction, backoff |
| Serialization failure | Usually yes | Reload/recompute entire unit of work |
| Optimistic conflict | Domain-dependent | Reload and revalidate |
| Lock timeout | Possibly | Check DB/transaction state |
| Temporary DB outage | Possibly | Commit outcome may be unknown |
| HTTP 429 | Possibly | Respect `Retry-After` |
| HTTP 503 | Possibly | Backoff / circuit breaker |
| Invalid payload | No | Fix request |
| Authorization 403 | No | Never solved by retrying |
| Order `CANCELLED` | Do not auto-retry | Business conflict |
| Insufficient stock | Do not auto-retry | Business outcome |
| Same key / different hash | No | Reject key reuse |
| Duplicate idempotency key | Do not create new effect | Resolve existing |
| Timeout during charge | No blind retry | Reconcile / same provider key |
| SQL syntax / schema mismatch | No | Fix code / migration |

An exception class alone does not determine retry eligibility; evaluate operation type, current state, and effects that may already have occurred.

## 43. Retryability Is a Property of the Operation

An `IOException` may be safe to retry on a `GET` read, yet unsafe on a `POST` charge lacking an idempotency key.

An `OptimisticLockException` may be retriable when updating a note, yet if the Order was `CANCELLED` by another transaction, `ConfirmOrder` must terminate with a business conflict.

Classifiers should consider:

```text
error category
+ operation type
+ current business state
+ applied/unknown effects
+ idempotency contract
+ attempt budget
```

## 44. Retries Must Use a Fresh Transaction

After `OptimisticLockException`, deadlock, or flush failure, the transaction may be rollback-only or the persistence context unsafe.

Wrong:

```java
@Transactional
public void change() {
    try {
        updateEntity();
        em.flush();
    } catch (OptimisticLockException ex) {
        em.clear();
        updateEntity(); // Still inside the broken transaction.
    }
}
```

Right concept:

```text
Attempt 1:
    BEGIN T1 → load → update → fail
    ROLLBACK T1
    Dispose failed EntityManager/persistence context

Attempt 2:
    BEGIN T2 → reload → revalidate → update
    COMMIT T2
```

`em.clear()` does not clear rollback-only markers. **Never sleep or retry inside a failed transaction.**

## 45. Spring Retry and `@Transactional` Must Have Clear Boundaries

An attempt service:

```java
@Service
public class OrderAttemptService {

    @Transactional
    public void confirmOnce(Long id) {
        PurchaseOrder order =
            repository.findById(id).orElseThrow();
        order.confirm();
        entityManager.flush();
    }
}
```

A facade **with no enclosing transaction**:

```java
@Service
public class OrderRetryFacade {

    private final OrderAttemptService attempts;

    public OrderRetryFacade(OrderAttemptService attempts) {
        this.attempts = attempts;
    }

    public void confirmWithRetry(Long id) {
        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                attempts.confirmOnce(id);
                return;
            } catch (OptimisticLockingFailureException ex) {
                if (attempt == 3) {
                    throw ex;
                }
                backoff(attempt);
            }
        }
    }
}
```

Dependencies and helper methods are illustrative; production code requires interrupt handling, error classification, business state checks, and metrics.

Crucially, each call to proxied `confirmOnce()` runs as its own separate transaction attempt when no outer transaction encloses it.

## 46. `@Retryable` Does Not Automatically Guarantee a Fresh Transaction

Spring Retry allows:

```java
@Retryable(
    retryFor = OptimisticLockingFailureException.class,
    maxAttempts = 3
)
@Transactional
public void updateOrder() {
    // ...
}
```

Yet you must verify:

- AOP ordering between retry advice and transaction advice.
- Whether the retry interceptor wraps outside or inside the transaction.
- Whether an outer `@Transactional(REQUIRED)` exists.
- Whether `this` self-invocation bypasses proxies.
- Whether exceptions surface after the method body at commit.
- Whether side effects are idempotent.
- Whether backoff executes outside the transaction.

When uncertain, a non-transactional retry coordinator calling a separate transactional attempt service is far easier to review and test.

## 47. `REQUIRED` and `UnexpectedRollbackException`

Outer `@Transactional` calls inner `@Transactional(REQUIRED)`.

If inner throws a `RuntimeException` across transactional advice, it can mark the **shared transaction** rollback-only. Outer catching and retrying inside the same transaction still cannot commit.

Symptom: `UnexpectedRollbackException` at outer commit.

Never try to "clear rollback-only." Finish the old transaction and retry in a fresh transaction if the command remains valid.

## 48. Trade-Offs of `REQUIRES_NEW`

`Propagation.REQUIRES_NEW` can open an independent transaction when invoked through a Spring proxy:

- Inner can commit even when outer rolls back.
- Can demand additional DB connection/resource capacity.
- If outer holds locks, inner may block on them.
- Does not make external HTTP calls atomic with the DB.
- Does not eliminate the need for idempotency.

Never abuse `REQUIRES_NEW` as a trick to "heal a broken transaction."

## 49. Retries and JPA `@Version`

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @Version
    private Long version;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    public void confirm() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                "Cannot confirm this state"
            );
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

When transaction T1 uses version 7 while T2 already committed version 8, T1 hits an optimistic lock conflict.

Retrying T1 must **reload state** and re-decide. If already `CONFIRMED` by the same idempotency operation, replay the result; if `CANCELLED`, never force it to `CONFIRMED`.

## 50. Pessimistic Locking and Retries

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
```

On lock timeout or deadlock:

- Roll back the attempt.
- Start a new transaction.
- Maintain consistent lock ordering.
- Use bounded backoff.
- Do not retry domain conflicts.
- Do not keep transactions open while sleeping.

Adding locks does not replace business idempotency keys. Locks only serialize operations touching the same resource per DB semantics.

---

## 51. Exponential Backoff

A basic strategy:

\[
d_n = \min(d_{\max}, d_0 \cdot 2^{n-1})
\]

With a 200 ms initial delay and 3200 ms cap:

| Retry # | Delay |
|---|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1600 ms |
| 5+ | 3200 ms |

Never grow unboundedly. Add `maxAttempts` and a total elapsed deadline (*retry budget/deadline*).

## 52. Jitter Prevents Retry Storms

If 1,000 clients receive 503 simultaneously, retrying identically at 200/400/800 ms concentrates load spikes.

*Full jitter* picks a random delay within:

\[
\operatorname{delay}_n \sim U\left(0, \min(d_{\max}, d_0 2^{n-1})\right)
\]

Java utility example:

```java
static long jitterMillis(
        int retryIndex, long baseMs, long capMs) {
    if (retryIndex < 1 || baseMs <= 0 || capMs <= 0
            || capMs == Long.MAX_VALUE) {
        throw new IllegalArgumentException();
    }

    long upper = Math.min(baseMs, capMs);

    for (int n = 1; n < retryIndex; n++) {
        if (upper >= capMs / 2) {
            upper = capMs;
            break;
        }
        upper = Math.min(upper * 2, capMs);
    }

    return ThreadLocalRandom.current().nextLong(upper + 1);
}
```

This is illustrative; production code needs imports, thread-interruption handling, and appropriate scheduling. For batch jobs, persist `nextAttemptAt` rather than blocking worker threads in long sleeps.

## 53. `Retry-After` and Deadlines

Providers may return:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
```

Clients should honor the header and retry budget when permitted by contract. `Retry-After` may be seconds or an HTTP-date.

If an operation has a 5-second deadline yet the provider asks to wait 30 seconds, return pending or schedule async processing rather than tying up HTTP threads or DB locks.

## 54. Example Retry Policy

```text
ConfirmOrder:
  maxAttempts: 4
  maxElapsed: 10 seconds
  baseDelay: 100 milliseconds
  maxDelay: 2000 milliseconds
  jitter: full
  retryable:
    - deadlock
    - serialization failure
    - optimistic conflict if state still NEW
  terminal:
    - unauthorized
    - invalid transition
    - invalid input
```

Numbers are illustrative. Tune them to SLAs, DB capacity, queue backlogs, downstream rate limits, and business criticality.

## 55. Circuit Breakers and Bulkheads

Retries can overload a system further when a dependency stays broken.

Consider:

- Circuit breakers limiting calls to unstable dependencies.
- Bulkheads capping concurrent attempts.
- Rate limiting.
- Backpressure / bounded queues.
- Bounded exponential backoff with jitter.
- Alerts when retry exhaustion rises.
- Never holding DB connections/locks while waiting on external APIs.

Not every retry needs to run synchronously inside an HTTP request.

---

## 56. Multiple Workers and Leases

An `IN_PROGRESS` operation may suffer a worker crash.

A model:

```text
status=IN_PROGRESS
leaseOwner=worker-12
leaseExpiresAt=...
fencingToken=5
```

Once the lease expires, another worker can claim and resume it.

**Lease expiration does not prove the old worker did not perform an external side effect.** It only indicates processing ownership needs reconsideration.

## 57. Claiming Operations with CAS

Illustrative SQL:

```sql
UPDATE idempotency_operations
SET status = 'IN_PROGRESS',
    lease_owner = :worker,
    lease_expires_at = :new_expiry,
    fencing_token = fencing_token + 1,
    attempt_count = attempt_count + 1,
    updated_at = :now
WHERE id = :id
  AND (
       status = 'RECEIVED'
       OR (
           status = 'RETRY_WAIT'
           AND next_attempt_at <= :now
       )
       OR (
           status = 'IN_PROGRESS'
           AND lease_expires_at < :now
       )
  );
```

If affected rows = 0, the worker **did not win the claim**. Never SELECT and update Java state without CAS, since two workers can read simultaneously.

After claiming, read the current fencing token from the DB under appropriate transaction/isolation rules.

## 58. Fencing Tokens Block Stale Workers

```text
A claims token=5
A pauses
A's lease expires
B claims token=6
B finalizes
A wakes up and tries finalizing with token=5
```

A conditional update:

```sql
UPDATE idempotency_operations
SET status = 'SUCCEEDED',
    result_json = :result,
    updated_at = :now
WHERE id = :id
  AND status = 'IN_PROGRESS'
  AND lease_owner = :worker
  AND fencing_token = :token;
```

A holding token 5 cannot overwrite the result once B bumped the token to 6. This protects **local DB state** provided all writers respect CAS.

Yet DB fencing tokens cannot recall a remote charge A already sent; external APIs still need stable idempotency keys or downstream fencing support.

## 59. Lease Expiration Is Not a Failed Attempt

A may have charged successfully and crashed before writing to the DB, or may still be awaiting a response.

When worker B resumes:

1. Read current operation/attempt.
2. Check the stable provider reference.
3. Reconcile the provider outcome.
4. If confirmed succeeded, finalize local state.
5. If confirmed not applied, retry the safe step.
6. If unknown, remain in `NEEDS_RECONCILIATION` and wait/escalate per policy.

Never recharge with a new reference merely because a lease expired.

## 60. Message Retries and Poison Events

If a message fails permanently due to invalid schema or unknown event types, endless retries fill the queue.

You need:

- Separation of transient errors from poison messages.
- Attempt caps.
- Dead-letter / quarantine states.
- Alerts and manual repair/replay workflows.
- Idempotency on replays.
- Never turn a DLQ status automatically into business `CANCELLED` without an explicit business policy.

Message delivery state and business operation state are two separate concepts.

---

## 61. HTTP Responses for Duplicate Requests

An API can define:

| Operation state | Suggested response |
|---|---|
| New request, completed synchronously | `201 Created` / `200 OK` |
| `SUCCEEDED` duplicate | Replay stored `201`/`200` and business result |
| `IN_PROGRESS` | `202 Accepted` + status endpoint |
| `RETRY_WAIT` | `202 Accepted` + `Retry-After` |
| Same key, different fingerprint | `409 Conflict` |
| `FAILED_FINAL` | Replay terminal error per contract |
| `NEEDS_RECONCILIATION` | `202`/pending or controlled error |
| Past retention | Follow documented new-request policy |

These status codes are **design suggestions**, not rigid HTTP/JPA rules. What matters is avoiding duplicate effects and letting clients know whether to poll or start a new business action.

## 62. Example `202 Pending`

```http
HTTP/1.1 202 Accepted
Location: /operations/op-100
Retry-After: 3
Content-Type: application/json

{
  "operationId": "op-100",
  "status": "IN_PROGRESS"
}
```

The client should poll at an appropriate interval without generating a new idempotency key while the server has no result yet.

## 63. Replaying Success

First call:

```http
HTTP/1.1 201 Created
Location: /orders/100

{
  "orderId": 100,
  "status": "CONFIRMED"
}
```

Retry with same key:

```http
HTTP/1.1 201 Created
Location: /orders/100

{
  "orderId": 100,
  "status": "CONFIRMED"
}
```

Some APIs return 200 on replay or attach custom headers. Contracts must stay consistent on business results and state, not necessarily byte-for-byte identical headers.

## 64. Authorization During Replays

Keys are not authorization bearer tokens.

A user knowing tenant A's key K must never read A's stored Order result if the user belongs to tenant B.

Every duplicate request requires:

- Authentication.
- Tenant/principal authorization.
- Operation scoping.
- Fingerprint comparison.
- Rate limiting.
- Response redaction/permissions.
- Avoiding leaking another tenant's resource existence in conflict messages.

## 65. Client Retry Policy

Clients should:

1. Generate the key before the first request.
2. Retry the same intent with the old key.
3. Keep the key unchanged on timeouts with uncertain effects.
4. Respect `Retry-After` and backoff.
5. Enforce max attempts and deadlines.
6. Poll status when the server returns 202.
7. Never retry permanent 4xx / business rejections.
8. Generate a new key only for a new command/intent.
9. Emit telemetry/correlation IDs to assist customer support.

Idempotency is a **client-server cooperative contract**, not just a backend table.

---

## 66. Sagas and Compensation

If Order was created and Payment charge succeeded, yet shipment booking fails, you cannot roll back the committed DB transaction expecting the charge to vanish.

Workflow can proceed as:

```text
Order CONFIRMED
Payment SUCCEEDED
Shipment FAILED
  ↓
RefundRequested
  ↓
Refund SUCCEEDED
Order CANCELLED / REFUNDED
```

**Refund is a new business command**, needing its own idempotency key, provider reference, and state machine.

Never "rewrite history" by DELETEing a successful Payment record. Preserve the audit trail and compensating records.

## 67. Do Not Use JPA Callbacks to Emit External Events

Wrong:

```java
@PostPersist
void afterInsert() {
    paymentGateway.charge(...);
}
```

`@PostPersist` runs after the database INSERT in the JPA lifecycle, **not after commit**. The transaction can roll back after the callback runs.

Similarly `@PostUpdate` and `@PostRemove` do not prove commit.

Move external effects to outboxes/workers or transaction-safe workflows. Reserve callbacks for local metadata like `createdAt` and `updatedAt` where appropriate.

## 68. Bulk SQL Also Needs Idempotency

A batch statement:

```sql
UPDATE quotas
SET remaining = remaining - 1
WHERE id = :quota;
```

will decrement again if re-run after a crash. Batches are not automatically idempotent merely because they use raw SQL.

Use a logical job-operation ID and an atomic marker/unique rule in the same transaction, or craft an idempotent statement with explicit business preconditions.

## 69. Transaction Isolation Does Not Replace Command Deduplication

`SERIALIZABLE` or pessimistic locking mitigates certain concurrency anomalies, yet cannot recognize that two HTTP requests with matching bodies share **the same intent**.

You still need:

- Idempotency keys.
- Business unique constraints.
- Domain state transitions.
- Outbox/external idempotency.
- Retrying serialization failures in a fresh transaction.

## 70. Retrying Terminal Operations Differs from Retrying Pending Operations

If an operation is `SUCCEEDED`, return the stored result; never open a new attempt.

If `FAILED_FINAL`, replay the failure or return terminal status per contract.

If `IN_PROGRESS`, wait/poll; never double-claim while the lease holds.

If `RETRY_WAIT`, claim only after `nextAttemptAt` while budget remains.

If `UNKNOWN`, reconcile first.

Enforce these conditions via DB transitions/CAS or transaction protocols, not Java `if`-checks on stale objects.

---

## 71. Observability

An operation log can capture:

```json
{
  "operationId": "op-100",
  "command": "CreateOrder",
  "tenantId": "acme",
  "attempt": 3,
  "stateBefore": "RETRY_WAIT",
  "stateAfter": "SUCCEEDED",
  "errorCategory": "DEADLOCK",
  "transactionOutcome": "COMMITTED",
  "correlationId": "trace-123"
}
```

Never log raw payment tokens, credentials, or full sensitive payloads.

Useful metrics:

- Retry attempts / success after retry.
- Idempotency duplicate hit rate.
- Fingerprint mismatches.
- Deadlocks / optimistic conflicts.
- Retry exhaustion count.
- `IN_PROGRESS` age / lease reclaim counts.
- `UNKNOWN` reconciliation backlog.
- Outbox/inbox lag.
- Provider errors / rate limits.
- Double-effect incidents.
- Business completion latency.

## 72. Distinguishing Attempt Success from Business Completion

| Observation | Interpretation |
|---|---|
| Attempt returned | Method/worker attempt returned |
| Transaction committed | DB unit of work committed |
| API response delivered | Client received the response |
| Business operation completed | Domain effects and external dependencies reached terminal goal |

A DB transaction may commit Order `PENDING_PAYMENT` while payment is still underway. A gateway charge may succeed while the DB does not know yet, requiring reconciliation. Never collapse all of them into one boolean `success`.

## 73. Runbook for Stuck Operations

When a record sits in `IN_PROGRESS` too long:

1. Check the current lease and fencing token.
2. Check worker heartbeats and last attempt.
3. Read the business aggregate status.
4. Inspect inbox/outbox message IDs.
5. For external providers, query by stable reference.
6. Classify as succeeded, definitely failed, retriable, or unknown.
7. If retrying, claim via CAS with a new token.
8. Audit manual repair actions.
9. Never trigger a new effect while the old effect's status is uncertain.
10. Verify terminal outcomes and alerts.

Manual "Retry" buttons must also stay safe if an operator clicks multiple times.

---

## 74. Integration Test 1: Sequential Same Key

Execute `CreateOrder` K/H once, commit, then call again with the same K/H.

Verify:

- Same `orderId`/result.
- One Order.
- Stock decremented only once.
- One logical outbox event.
- Zero duplicate payment/notification effects.

Re-read the database in a fresh persistence context; do not just assert mock invocation counts.

## 75. Test 2: Concurrent Duplicate Requests

Two requests with the same key K run concurrently, coordinated via `CountDownLatch`/barriers.

Verify:

- The UNIQUE constraint blocks creating two operation records.
- No two Orders exist for the same logical command.
- The duplicate request reads the prior result or receives pending per contract.
- No queries run inside an aborted transaction after a constraint exception.
- Run against the target database/dialect.

## 76. Test 3: Same Key, Different Payload

```text
Request A: key=K, quantity=2
Request B: key=K, quantity=5
```

Verify B is rejected for key reuse while A's result and effects remain unchanged. Also test JSON canonicalization, field ordering, number formatting, and tenant scoping.

## 77. Test 4: Response Lost After Commit

Inject a failure **after DB commit, before the HTTP client receives the response**.

Client retries with the same K.

Expect the server to return stored `Order#100` without creating a second Order or decrementing stock twice.

This is one of the most critical idempotency tests.

## 78. Test 5: Rollback Before Commit

Inject an exception after INSERT Order / UPDATE Stock yet before COMMIT.

With an all-DB atomic pattern, Order, Stock, and result rows roll back together.

Retrying the same K can re-execute per policy. Zero external email/payment effects may have fired early.

If registration and execution use separate transactions, verify the state record transitions back to `RECEIVED`/`RETRY_WAIT` properly.

## 79. Test 6: Optimistic Conflict

T1 and T2 load Order at the same old version. T2 commits first. T1 receives an optimistic conflict.

Verify:

- T1 rolls back.
- A fresh transaction/persistence context starts.
- Fresh state reloads.
- Allowed transition is revalidated.
- Retry succeeds only when business rules allow.
- No double-published outbox events.

## 80. Test 7: Gateway Succeeds Yet DB Fails

Gateway charge succeeds; transaction saving `PaymentAttempt` outcome rolls back.

When the worker resumes:

- Uses the same provider key.
- Looks up / reconciles with the provider.
- Does not charge again with a new reference.
- Finalizes local state / idempotent outbox.
- If outcome remains unknown, stays in `UNKNOWN` rather than assuming failure.

## 81. Test 8: Lease Expiration

A with token=5 pauses; B claims token=6 and finalizes; then A wakes up.

Verify stale A cannot write state with its old token, and provider effects stay deduplicated via the stable idempotency key.

## 82. Test 9: Duplicate / Out-of-Order Events

Send the same event twice, then send an older-sequence event after a newer-sequence event.

Verify inbox deduplication, transition guards, and that `SUCCEEDED` never regresses to `PROCESSING`.

## 83. Test 10: Retry Exhaustion

Continuously inject a transient error.

Verify:

- Max attempts/budget are respected.
- Backoff respects caps and jitter policies.
- DB locks are not held while waiting.
- The operation transitions to a state reflecting exhaustion/needs review.
- Metrics/alerts fire.
- Manual retries are audited and idempotent.

## 84. Test 11: Terminal Business Rejection

Provider returns a definitive decline or Order is already `CANCELLED`.

Expect no automatic retry like 503. API returns the proper domain outcome; a new payment method or order command uses a new operation/key.

## 85. Test 12: Multi-Tenancy

Tenants A and B both submit key K; when scoped per tenant, they are two independent operations.

Verify A cannot read B's stored result, no false hash collisions occur, cache keys include tenant/operation, and replays always enforce authorization.

---

## 86. Common Errors Table

| Symptom | Cause | Handling direction |
|---|---|---|
| Timeout creates two orders | Idempotency key not stored | Unique key + replay |
| Two requests with same key both INSERT | Check-then-insert race | DB UNIQUE / upsert |
| Same key with different body runs anyway | Fingerprint not compared | 409 / reject |
| Duplicate exception then query in same tx | DB/JPA tx already rollback-only | Roll back, query in new tx |
| Optimistic retry keeps failing | Reusing failed persistence context | Fresh tx + reload |
| Retry charges twice | Provider key changed | Stable key + reconciliation |
| Gateway timeout treated as rollback | Unknown effect | `NEEDS_RECONCILIATION` |
| Commit exception assumed definitely failed | May have committed | Query authoritative state |
| `IN_PROGRESS` never finishes | Worker crashed without recovery | Leases / monitoring |
| Two workers both finalize | Missing CAS/fencing | Fencing tokens |
| Old worker still charges after lease | Local fencing does not protect remote | Provider idempotency |
| `@Version` yet two Payments created | Two entities with different IDs | Business unique keys |
| Inner `REQUIRED` fails, outer retries | Shared tx rollback-only | Retry outside transaction |
| `@Retryable` fails to start fresh tx | Advice ordering / self-invocation | Facade + attempt service |
| Backoff holds locks too long | Sleeping inside transaction | Schedule outside transaction |
| 1,000 retries hit at the exact same ms | No jitter | Randomized backoff |
| 429 retried immediately | Ignored `Retry-After` | Honor header/budget |
| Terminal failure retried endlessly | Missing classifier / state machine | `FAILED_FINAL` |
| Late event regresses state | Missing transition/version guard | Version / CAS |
| Outbox sends duplicate messages | At-least-once delivery | Inbox / idempotent consumer |
| Message deduplicated yet payment duplicated | Business effect used separate key | `PaymentAttempt`/provider key |
| Keys expire too early | Short retention | Align policy with retry window |
| Duplicate key leaks tenant data | Wrong scope/auth | Tenant-scoped authorization |
| Manual retry charges again | Unknown state not reconciled | Controlled repair |
| Tests pass yet production duplicates | Happy-path testing only | Fault injection / concurrency tests |
| DLQ treated as `CANCELLED` | Mixing technical and business states | Separate state machines |

---

## 87. Exercise 1: Two Identical Orders

A customer intentionally places two Orders for the same product and quantity.

**Question:** Should the server deduplicate by payload?

**Answer:** No. Two distinct intents can share identical payloads. The client uses two different keys for two legitimate orders.

## 88. Exercise 2: Timeout After Commit

The server creates `Order#100` and commits, yet the response drops. The client retries with the same key.

**Answer:** Replay the stored result for `Order#100`. Never create another Order.

## 89. Exercise 3: Duplicate Key in PostgreSQL

B hits a unique violation and immediately SELECTs the existing record inside the old transaction.

**Answer:** The transaction may be aborted/rollback-only. Roll back and read in a fresh transaction, or use an atomic upsert.

## 90. Exercise 4: Optimistic Conflict

A developer catches `OptimisticLockException`, calls `em.clear()`, and retries inside the same `@Transactional`.

**Answer:** Unsafe. `clear` does not reset rollback-only; use a fresh tx and persistence context, reload, and revalidate.

## 91. Exercise 5: Gateway `UNKNOWN`

Gateway times out on a charge request; the worker wants to send a new request with a fresh key.

**Answer:** No. Query the provider and keep the stable idempotency reference; unknown outcomes must be reconciled.

## 92. Exercise 6: Stale Worker

A with `token=5` expires its lease; B with `token=6` finalizes; A resumes.

**Answer:** CAS/fencing blocks A from writing stale state. External effects still need idempotency.

## 93. Exercise 7: Outbox Duplicate

The publisher emits an event, crashes before database ACK, restarts, and sends again.

**Answer:** Consumers deduplicate by event ID/inbox and business operation ID; at-least-once publishing does not automatically yield exactly-once effects.

## 94. Exercise 8: 409 Because Order Is `CANCELLED`

`ConfirmOrder` returns a conflict because the Order was already `CANCELLED`.

**Answer:** Do not retry with backoff as if it were a deadlock. This is a domain rejection; a new command is needed if business rules permit.

## 95. Exercise 9: Stock Decrement

A worker retries `stock = stock - 2` after a timeout without an operation marker.

**Answer:** Can deduct twice. Use a unique operation record in the same DB transaction or an atomic conditional effect tied to the idempotency identity.

## 96. Exercise 10: Client Switches Key on Timeout

Client sends `CreatePayment` with key `K`, times out, and resends with key `K2`.

**Answer:** `K2` can be treated as a new intent, risking two payments. Retries must keep the same key while outcomes remain uncertain.

---

## 97. Retry Design Checklist

**Semantics and idempotency:**

- Define what "the same logical command" means.
- How are keys scoped across tenant, operation, and principal?
- Are fingerprints and canonicalization required?
- Are business unique keys enforced in the database?
- Is retention long enough?
- How are stored results vs. pending/terminal responses replayed?
- Are there hidden side effects?

**Business state:**

- Which states are terminal?
- Which states are retriable?
- How are unknown external/commit outcomes handled?
- Are allowed transitions and CAS/version checks enforced?
- Are refunds/cancellations modeled as separate compensation commands?

**Transactions and JPA:**

- Does each attempt run in a fresh transaction?
- Are accidental outer `REQUIRED` transactions or self-invocation absent?
- After errors, are failed EntityManagers rolled back and discarded?
- Are `@Version`, atomic SQL, and unique constraints in place?
- Do retries reload and revalidate state?
- Are publications or external calls withheld before DB commit?

**Distribution and resilience:**

- Does the provider support idempotency keys and lookups?
- Do outbox/inbox patterns handle duplicates?
- Do leases and fencing protect against stale workers?
- Are retry budgets, backoff, jitter, `Retry-After`, and circuit breakers set?
- Are reconciliation and manual intervention paths defined?
- Are data retention, replay, and ordering policies defined?

**Tests and observability:**

- Sequential and concurrent duplicates?
- Same key / different hash?
- Lost response after commit?
- Rollback before commit?
- Gateway success + DB failure?
- Unknown outcome + retry?
- Lease expiry / stale worker?
- Out-of-order / duplicate messages?
- Retry exhaustion?
- Cross-tenant replay authorization?

## 98. Decision Diagram

```mermaid
flowchart TD
    A[Receive command/job] --> B[Resolve tenant + operation + idempotency key]
    B --> C{Existing operation?}
    C -->|No| D[Insert unique record + fingerprint]
    C -->|Yes| E{Fingerprint matches?}
    E -->|No| F[Reject key reuse]
    E -->|Yes| G{Current state?}
    G -->|SUCCEEDED| H[Replay stored result]
    G -->|FAILED_FINAL| I[Replay terminal outcome]
    G -->|IN_PROGRESS| J[Return pending / dedupe]
    G -->|UNKNOWN| K[Reconcile authoritative outcome]
    G -->|RETRY_WAIT| L{Retry due + budget?}
    L -->|No| J
    L -->|Yes| M[Claim with CAS + fencing]
    D --> M
    M --> N[New transaction attempt]
    N --> O{Outcome}
    O -->|Committed| P[SUCCEEDED + stored result]
    O -->|Transient| Q[Roll back + RETRY_WAIT]
    O -->|Terminal| R[FAILED_FINAL]
    O -->|Unknown external| K
    Q --> L
    K --> G
```

The diagram shows the decision flow; with remote providers, the claim DB transaction, external call, and finalize DB transaction sit in distinct boundaries.

## 99. Summary

**Idempotency is not a JPA annotation.** It is coordinated design across command identity, database constraints, domain state, transaction boundaries, and external systems.

Key principles to remember:

1. **Retries of the same intent must reuse the idempotency key**, while new intents require new keys.
2. **Scope keys by tenant/operation and compare fingerprints**; keys never replace access control.
3. **UNIQUE constraints stop check-then-insert races**; duplicate DB errors can mark transactions rollback-only.
4. **All-DB business effects and stored responses should commit atomically** whenever possible.
5. **Timeouts and commit exceptions can leave `UNKNOWN` outcomes**; inspect authoritative state.
6. **External HTTP/payments do not automatically participate in JPA `@Transactional`**; use provider idempotency and reconciliation.
7. **`@Version`/CAS protects concurrent updates**, not duplicate CREATE idempotency keys.
8. **`SUCCEEDED`, `FAILED_FINAL`, `RETRY_WAIT`, `IN_PROGRESS`, and `NEEDS_RECONCILIATION`** need explicit semantics and transitions.
9. **After persistence failures, roll back and start a fresh transaction**; `em.clear()` never rescues a rollback-only transaction.
10. **Spring retries must sit outside transactional attempts**, avoiding self-invocation and wrong advice ordering.
11. **Backoff, jitter, retry budgets, circuit breakers, and rate limiting** prevent worsening system failures.
12. **Leases + fencing protect local DB state**, yet cannot prevent remote external side effects alone.
13. **Outboxes and inboxes work with at-least-once delivery**, while consumers still need deduplication and allowed-transition guards.
14. **Refunds/compensations are new business commands**, never rollbacks of already committed transactions.
15. **Testing concurrent duplicates and tricky failure windows** matters far more than testing only happy paths.

Good retry design does not promise errors will never happen. It guarantees that **after an error, the system still knows where the operation stands, never duplicates business effects, and follows a transparent, bounded, and verifiable path to recovery**.
