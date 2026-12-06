# Handling Unknown Commit Outcomes When Connection Drops in JPA

In a Java Persistence API (JPA) application, `commit()` is a critical boundary: if the transaction finishes successfully, changes must be durably persisted per database policy; if it rolls back, the transaction's changes are discarded. However, there is a harder case than "succeeded" or "failed":

> The application sent the COMMIT request, yet the connection to the database dropped before it received a reliable response. **The transaction may have committed, it may have rolled back, or the outcome remains unverified.**

This situation is called an **ambiguous commit outcome**, **uncertain transaction outcome**, or **commit result unknown**. It can happen during network drops, TCP connection resets, database restarts/failovers, client timeouts, proxy disconnects, or application crashes right in the window between sending commit and receiving the result.

This is a **distributed system reliability** problem, not merely an ORM exception. Hibernate, EclipseLink, Spring, or the JDBC driver may wrap the failure in different exceptions, yet when acknowledgment fails to reach the client, looking only at the exception class is rarely enough to conclude whether data was saved.

This lesson belongs to the **Errors and Recovery** chapter of the **Data Persistence Relational Access ORM JPA** topic. The goal is designing workflows so that you:

- Do not confuse `flush` with `commit`.
- Do not automatically conclude "connection lost means rollback."
- Do not retry as a brand-new operation, causing duplicate orders, transfers, or external charges.
- Have an **idempotency key**, uniqueness constraints, and **commit proof** saved atomically with business data.
- Verify using a new transaction/connection against a data source with appropriate consistency.
- Know when to return `UNKNOWN`, request retries with the same key, or escalate to reconciliation/manual review.
- Decouple database commit results from publishing messages, calling payment gateways, and other side effects.
- Test lost-ACK windows and race conditions that ordinary unit tests struggle to simulate.

---

## 1. Timeline of a Database Transaction

A normal JPA flow looks like this:

```text
Application                         Persistence provider                Database
    |                                      |                                |
    |  em.persist(order)                   |                                |
    |------------------------------------->|                                |
    |                                      |                                |
    |  em.flush() or flush on commit       |                                |
    |------------------------------------->|  INSERT/UPDATE SQL             |
    |                                      |------------------------------->|
    |                                      |  SQL executed in tx            |
    |                                      |<-------------------------------|
    |                                      |                                |
    |  tx.commit()                         |                                |
    |------------------------------------->|  COMMIT                        |
    |                                      |------------------------------->|
    |                                      |                                |
    |                                      |  DB decides commit/rollback    |
    |                                      |                                |
    |                                      |  ACK result                    |
    |                                      |<-------------------------------|
    |  commit() returns normally           |                                |
    |<-------------------------------------|                                |
```

In the normal flow, after `commit()` returns normally, the caller has grounds to treat the database transaction as committed per the DB/driver/transaction manager contract.

Yet if the link drops **after the database receives COMMIT** and before the client receives ACK:

```text
JPA / JDBC Client                         Database
       |                                       |
       |---------- COMMIT ------------------->|
       |                                       |
       |                        COMMIT completed
       |                                       |
       |        X connection lost before ACK   |
       |                                       |
       |<---- ACK never reaches client --------|
       |
       v
   Exception / timeout
   OUTCOME UNKNOWN
```

The client cannot infer "the DB wrote nothing" merely because it could not read the response.

### 1.1. Two Sides of a COMMIT

Distinguish:

1. **Database decision**: did the transaction durably commit or roll back under database semantics?
2. **Client knowledge**: did the application receive a reliable commit result?

A transaction can **already be committed on the database** while the client **does not know it**.

### 1.2. A Broken Connection Does Not Undo a Committed Transaction

If the database already committed, calling `rollback()` on the stale connection afterward cannot reverse the commit. The connection may already be closed or discarded by the transaction manager; attempting rollback will only fail and is not proof the transaction was canceled.

### 1.3. Before Sending COMMIT Is a Different Scenario

If you are certain the application had not sent COMMIT yet and the database session disconnects, the database normally rolls back the open transaction when the session ends per its semantics. However, classifying a network drop to that exact instant from the client side is not always feasible.

**Never use a generic "connection lost" message to conclude commit never reached the server.**

---

## 2. Flush Does Not Mean Commit

A very common misconception:

```java
em.persist(order);
em.flush();

System.out.println("Order saved successfully");
```

`em.flush()` synchronizes pending persistence context changes down to the database **inside the transaction**. It does not turn the transaction into a committed transaction.

### 2.1. A Successful Flush Can Still Roll Back

```text
BEGIN
    INSERT order
    FLUSH succeeds
    INSERT ledger -> constraint violation
ROLLBACK

=> order is not committed
```

### 2.2. `@PostPersist` Is Also Not After-Commit

A `@PostPersist` callback can run after INSERT/flush, yet the transaction can roll back later. Never use callbacks to emit external events meaning "committed."

### 2.3. Generated IDs Are Not Commit Receipts

With `GenerationType.IDENTITY`, the provider may have to INSERT early to obtain the ID. A non-null `order.getId()` **does not prove** the transaction committed.

### 2.4. Lost Commit ACK After a Successful Flush

This is the dangerous case: SQL inside the transaction already ran, the application called commit, and the connection reset. You do not know whether the database committed that SQL.

---

## 3. Distinguishing Outcome States

| State | What does the application know? | General action |
|---|---|---|
| `CONFIRMED_COMMITTED` | Reliable confirmation that the transaction committed | Return success, trigger workflows per contract |
| `CONFIRMED_ABORTED` | Reliable confirmation that the transaction rolled back / did not commit | May retry per business policy |
| `OUTCOME_UNKNOWN` | No conclusive evidence of commit or rollback | Reconcile; never retry with a new identity |
| `BUSINESS_REJECTED` | Validation/invariant rejected before writing or explicit tx abort | Return business error, do not confuse with unknown |
| `ALREADY_APPLIED` | Found earlier committed tx with same idempotency key and payload | Return confirmed prior result |
| `CONFLICTING_REQUEST` | Same idempotency key with different payload | Report conflict, do not write more |

These are **application-designed states**, not a standard JPA enum. The JPA API has no portable method named `getCommitOutcome()` telling you how far a transaction got after connection loss.

### 3.1. `OUTCOME_UNKNOWN` Differs from `FAILED`

An exception from the commit boundary can reflect:

- The transaction genuinely rolled back.
- The transaction committed yet the ACK was lost.
- The transaction had not finished when the client disconnected.
- A provider/driver error left insufficient info to classify.

Without evidence to distinguish these, reporting "failed and nothing was written" asserts more than the application knows.

### 3.2. Do Not Treat Every Commit Exception as Ambiguous

Some database errors supply clear evidence that the transaction aborted, such as a conflict or constraint failure reported before a commit could succeed. The key is to **classify by execution path, driver/database, and transaction manager**, rather than turning every error into "unknown."

Still, when a connection drop or timeout occurs inside the COMMIT window without a definitive outcome, treat it conservatively as **possibly committed**.

---

## 4. Business Example: Creating an Order

Suppose a customer submits:

```http
POST /orders
Idempotency-Key: 9b7d1a4d-73a5-4a56-bcf2-f9b29a63c908
Content-Type: application/json

{
  "tenantId": 42,
  "customerId": 801,
  "items": [
    { "productId": 125, "quantity": 2 }
  ]
}
```

The backend performs:

1. Create Order.
2. Save OrderLines and related business records.
3. Write transaction receipt.
4. Commit.
5. Return HTTP response to client.

If the database connection drops right at step 4, the backend may not know whether the Order committed.

### 4.1. Unsafe Retry

If the backend or client retries using a new request ID:

```text
Attempt 1: CREATE Order#1001 -> DB committed, ACK lost
Attempt 2: CREATE Order#1002 -> DB commits
```

One business action turns into **two orders**.

### 4.2. Condition for Safe Retrying

Both attempts must be recognized as **the same operation** via a stable idempotency key, and the database must prevent the same operation from creating multiple Orders.

### 4.3. Returning a Network Error Does Not Mean Business Failure

Even if the HTTP request ended in 500/503/timeout, the Order may already exist. The API contract must make clear that callers must retry using **the same idempotency key**, never generating a brand-new request.

---

## 5. What Is Idempotency?

An operation is **idempotent** when repeating the same request produces the same business effect as executing it once per contract.

For create-order:

```text
Operation key: K
Payload: P

First call -> creates Order O
Retry      -> confirms/returns Order O
Retry      -> still Order O
```

Never create `O2`, `O3` for the same `K`/`P`.

### 5.1. Idempotency Is More Than "Don't Send Duplicate Requests"

Network retries, reverse proxies, client timeouts, and application crashes are normal in distributed systems. Servers must handle duplicate delivery whenever the business cannot tolerate duplicate effects.

### 5.2. Keys Must Stay Stable Across Retries

Generating a fresh UUID on every retry defeats idempotency. The key should be generated by the caller and stored stably for that command, or issued by the server before executing the command.

### 5.3. Key Scoping

Uniqueness usually needs to be scoped by `(tenant_id, idempotency_key)` or an appropriate account/merchant scope. A bare global key without tenant isolation risks collisions and security leaks.

### 5.4. Same Key, Different Payload

If request key K already created an order with items A, a new request reusing K with items B must not return success as the same operation. Verify a **payload fingerprint** and return a conflict.

### 5.5. Keys Are Not Secrets or Auth Tokens

Idempotency keys identify operations; they do not replace authentication or authorization. The server must verify the caller has rights to the tenant/customer before returning stored receipts or created resources.

---

## 6. Database UNIQUE Constraints Are the Decisive Guardrail

A process-local cache or `ConcurrentHashMap` fails across multiple app instances or restarts.

Example Orders table:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    request_id VARCHAR(100) NOT NULL,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP NOT NULL,

    CONSTRAINT uk_orders_tenant_request
        UNIQUE (tenant_id, request_id)
);
```

Invariant:

```text
Same tenant + request_id => at most one Order
```

### 6.1. Prechecks Are Insufficient

```java
if (!repository.existsByRequestId(requestId)) {
    repository.save(new Order(...));
}
```

Two concurrent requests can both see false and both INSERT. Only a database constraint or appropriate locking solves the race durably.

### 6.2. A UNIQUE Constraint Does Not Make Every Workflow Idempotent

If the transaction calls a payment gateway **before inserting the unique key**, two retries can still double-charge. The design must cover **all side effects**, not just Order row counts.

### 6.3. Keys Must Represent the Actual Operation

If one business operation spans multiple tables, ensure the receipt and business writes share the same transaction; if only `orders` has a UNIQUE key while ledger/outbox writes outside the transaction, duplicate side effects can still occur.

---

## 7. Transaction Receipt: Evidence for Reconciliation

A reliable design writes a **receipt row** inside the **same database transaction** as the business data.

Illustrative SQL:

```sql
CREATE TABLE order_operation_receipt (
    tenant_id BIGINT NOT NULL,
    request_id VARCHAR(100) NOT NULL,
    payload_digest CHAR(64) NOT NULL,
    order_id UUID NOT NULL,
    outcome VARCHAR(30) NOT NULL,
    committed_at TIMESTAMP NOT NULL,

    CONSTRAINT pk_order_operation_receipt
        PRIMARY KEY (tenant_id, request_id),

    CONSTRAINT uk_receipt_order
        UNIQUE (order_id)
);
```

`outcome` stored in the same transaction can be `"SUCCEEDED"` for completed business writes. The column name `committed_at` in the example is a business/recording timestamp; if populated **before** COMMIT, do not treat it as the exact database commit timestamp. In real systems, naming it `recorded_at` avoids confusion.

### 7.1. Why Write in the Same Transaction?

```text
BEGIN TRANSACTION
    INSERT orders(...)
    INSERT order_line(...)
    INSERT order_operation_receipt(...)
COMMIT
```

When a single transactional database guarantees atomicity:

- Commit succeeds → Order, Lines, and Receipt are all committed.
- Rollback → none of the three are committed.

The receipt becomes durable evidence you can query after losing the response to `commit()`.

### 7.2. A Receipt Is Not a Pre-Transaction Independent Log

If the receipt committed in transaction A and Order in transaction B, the system could record a "success" receipt while Order never committed. When confirming **a single business transaction**, the receipt must be written atomically with business state.

### 7.3. The Business Row Itself Can Serve as the Receipt

If `orders` already carries `UNIQUE(tenant_id, request_id)`, `payload_digest`, and sufficient status, querying `orders` by request ID can also verify commit. A dedicated receipt table helps when one operation creates multiple entities or needs an aggregated outcome.

### 7.4. Keeping the Payload Digest

`payload_digest` must be computed over a stably canonicalized command representation. Never hash raw JSON strings if field ordering, whitespace, or numeric formatting could vary with identical meaning.

---

## 8. JPA Model for Idempotent Orders

Order entity:

```java
@Entity
@Table(
    name = "orders",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_orders_tenant_request",
        columnNames = {"tenant_id", "request_id"}
    )
)
public class PurchaseOrder {

    @Id
    private UUID id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "request_id", nullable = false)
    private String requestId;

    @Column(name = "customer_id", nullable = false)
    private Long customerId;

    @Column(nullable = false)
    private String status;

    protected PurchaseOrder() {}

    public PurchaseOrder(
            UUID id,
            Long tenantId,
            String requestId,
            Long customerId) {

        this.id = id;
        this.tenantId = tenantId;
        this.requestId = requestId;
        this.customerId = customerId;
        this.status = "CREATED";
    }

    public UUID getId() { return id; }
}
```

Receipt:

```java
@Embeddable
public class OrderRequestKey implements Serializable {

    @Column(name = "tenant_id")
    private Long tenantId;

    @Column(name = "request_id")
    private String requestId;

    protected OrderRequestKey() {}

    public OrderRequestKey(Long tenantId, String requestId) {
        this.tenantId = tenantId;
        this.requestId = requestId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderRequestKey that)) {
            return false;
        }

        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(requestId, that.requestId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, requestId);
    }
}
```

```java
@Entity
@Table(name = "order_operation_receipt")
public class OrderOperationReceipt {

    @EmbeddedId
    private OrderRequestKey key;

    @Column(name = "payload_digest", nullable = false)
    private String payloadDigest;

    @Column(name = "order_id", nullable = false)
    private UUID orderId;

    @Column(nullable = false)
    private String outcome;

    @Column(name = "committed_at", nullable = false)
    private Instant recordedAt;

    protected OrderOperationReceipt() {}

    public OrderOperationReceipt(
            OrderRequestKey key,
            String payloadDigest,
            UUID orderId) {
        this.key = key;
        this.payloadDigest = payloadDigest;
        this.orderId = orderId;
        this.outcome = "SUCCEEDED";
        this.recordedAt = Instant.now();
    }

    public String getPayloadDigest() {
        return payloadDigest;
    }

    public UUID getOrderId() { return orderId; }

    public String getOutcome() { return outcome; }
}
```

Imports in the illustrative code use `jakarta.persistence.*`, `java.io.Serializable`, `java.util.*`, and `java.time.Instant`. Real implementations add getters, validation, and lifecycle/column types matching the database.

### 8.1. UUID Generated Before INSERT

Here, the Order ID is an application-generated UUID so receipts and outboxes can reference the ID before the database generates identities. That is one option; database-generated IDs can also work if the workflow is designed accordingly.

### 8.2. Composite Receipt Key

`@EmbeddedId` maps `(tenant_id, request_id)` as identity. `equals`/`hashCode` must be stable, properly typed, and avoid depending on mutable state.

### 8.3. Do Not Infer Receipt Is Committed from `recordedAt`

A row proves commit only when **observed in an independent transaction from a reliable data source**, never because the app just populated `recordedAt`.

---

## 9. Writing Data and Receipt in the Same Transaction

A dedicated Spring service responsible for the write transaction:

```java
@Service
public class OrderTransactionalWriter {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public UUID writeOnce(CreateOrderCommand command) {

        UUID orderId = UUID.randomUUID();

        PurchaseOrder order = new PurchaseOrder(
            orderId,
            command.tenantId(),
            command.requestId(),
            command.customerId()
        );

        OrderOperationReceipt receipt =
            new OrderOperationReceipt(
                new OrderRequestKey(
                    command.tenantId(),
                    command.requestId()
                ),
                command.payloadDigest(),
                orderId
            );

        em.persist(order);
        em.persist(receipt);

        // Lines and outbox can also be persisted here
        // in the same transaction.

        return orderId;
    }
}
```

### 9.1. `@Transactional` Commits After the Method Body Completes

With a standard Spring AOP proxy, `writeOnce()` can return the UUID before the transaction interceptor commits. Commit exceptions are seen by the caller when the proxy invocation finishes **with an exception**; never treat an internal `return` as a successful commit.

### 9.2. Do Not Call `writeOnce()` via Self-Invocation

Calling a `@Transactional` method from another method in the **same bean** via `this.writeOnce(...)` under default Spring proxy mode can bypass the transaction interceptor. Separate the writer into its own bean so the facade invokes it through a proxy.

### 9.3. `em.flush()` Does Not Confirm the Receipt

Even if you add `em.flush()` after `persist`, the receipt still belongs to an uncommitted transaction. Use flush to check SQL constraints early when needed, never as a commit acknowledgment.

---

## 10. Reconciling on a Fresh Connection / Transaction

When the commit outcome is unknown, never probe using the EntityManager or connection that suffered the failure. Open a **fresh transaction** and query through a read path with proper consistency—preferring the primary database.

Repository reader example:

```java
@Service
public class OrderReceiptReader {

    @PersistenceContext
    private EntityManager em;

    @Transactional(
        propagation = Propagation.REQUIRES_NEW,
        readOnly = true
    )
    public Optional<OrderOperationReceipt> find(
            Long tenantId,
            String requestId) {

        OrderRequestKey key =
            new OrderRequestKey(tenantId, requestId);

        OrderOperationReceipt receipt = em.find(
            OrderOperationReceipt.class,
            key,
            Map.of(
                "jakarta.persistence.cache.retrieveMode",
                CacheRetrieveMode.BYPASS
            )
        );

        return Optional.ofNullable(receipt);
    }
}
```

`CacheRetrieveMode.BYPASS` is a standard way to skip shared entity cache retrieval where supported by the provider; it does not force routing to the primary datasource, clear stale L1 instances, or guarantee database replication consistency.

### 10.1. Why `REQUIRES_NEW`?

Reading in another transaction avoids relying on a broken persistence context or connection. In Spring, `REQUIRES_NEW` suspends any active transaction and starts a separate one via the transaction manager.

### 10.2. The Facade Must Not Wrap Everything in One Transaction

If the facade also held a large rollback-only transaction, the verification read could get entangled in the broken transaction or fail to see committed state. Use a **non-`@Transactional` facade** calling a transactional writer bean and then an independent reader bean, routed to primary.

### 10.3. Query Primary, Not Replica by Default

A replica may lag behind committed transactions. If reading a replica misses the receipt, you cannot infer the primary did not commit.

### 10.4. Observing a Receipt Is Strong Evidence; Missing It Is Weak Evidence

When the receipt is written atomically with business state and observed in a reliable transaction, you can confirm the business changes committed under database consistency assumptions. However, **not seeing the receipt at one instant** does not prove the transaction did not commit: it might still be in flight, the read source might lag, or the reconciliation path itself might fail.

---

## 11. Facade Translating Outcomes into `CONFIRMED`, `UNKNOWN`, or `CONFLICT`

A Spring example separating transaction boundaries:

```java
public sealed interface SubmitOrderOutcome
    permits ConfirmedOrder, UnknownOrder, RejectedOrder {}

public record ConfirmedOrder(UUID orderId)
    implements SubmitOrderOutcome {}

public record UnknownOrder(String requestId)
    implements SubmitOrderOutcome {}

public record RejectedOrder(String reason)
    implements SubmitOrderOutcome {}
```

Facade:

```java
@Service
public class OrderSubmissionFacade {

    private final OrderTransactionalWriter writer;
    private final OrderReceiptReader reader;

    public OrderSubmissionFacade(
            OrderTransactionalWriter writer,
            OrderReceiptReader reader) {
        this.writer = writer;
        this.reader = reader;
    }

    public SubmitOrderOutcome submit(
            CreateOrderCommand command) {

        // Validate schema, actor, tenant, and payload
        // before running the transaction.

        try {
            UUID id = writer.writeOnce(command);
            return new ConfirmedOrder(id);

        } catch (BusinessRejectedException rejected) {
            return new RejectedOrder(
                rejected.getSafeMessage()
            );

        } catch (RuntimeException failure) {

            // Here may still sit definite errors,
            // duplicate keys, or unknown commit outcomes.
            // Classify exceptions per integration stack.

            Optional<OrderOperationReceipt> found;

            try {
                found = reader.find(
                    command.tenantId(),
                    command.requestId()
                );
            } catch (RuntimeException probeFailure) {
                return new UnknownOrder(
                    command.requestId()
                );
            }

            if (found.isPresent()) {
                OrderOperationReceipt receipt = found.get();

                if (!receipt.getPayloadDigest().equals(
                        command.payloadDigest())) {
                    return new RejectedOrder(
                        "Idempotency key reused with different payload"
                    );
                }

                return new ConfirmedOrder(
                    receipt.getOrderId()
                );
            }

            // Missing receipt does NOT prove rollback.
            // May need bounded reconciliation/retry with
            // this exact key.
            return new UnknownOrder(command.requestId());
        }
    }
}
```

**This is an illustrative flow skeleton**, not a production-ready error taxonomy. `BusinessRejectedException`, `CreateOrderCommand`, and DTOs must be defined; exception classification and timeout policies must match your actual stack.

### 11.1. Do Not Mechanically Classify Every `RuntimeException` as Commit-Unknown

In the example, the broad `catch` branch **conservatively** probes/returns unknown to avoid falsely claiming rollback. Production applications must distinguish:
- Pre-transaction validation failures.
- SQL integrity errors proving transaction abort.
- Connection I/O failures in the commit window.
- Duplicate-key conflicts from retrying the same idempotency key.
- Timeouts or database failovers.

### 11.2. A Failing Reader Can Also Mean UNKNOWN

If the database remains unavailable and the receipt cannot be read, never return "Order does not exist."

### 11.3. Digest Mismatches Must Be Handled Safely

Same key with a different payload is a conflict. Never return the prior request's Order ID as if the new request succeeded.

### 11.4. Do Not Let a Facade Transaction Enclose Writer/Readback

The facade should keep boundaries clean: a proxy-managed writer transaction, a fresh-transaction reader, and primary routing for reconciliation.

---

## 12. Why Can't `rollback()` Solve Everything?

Resource-local JPA might write:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    em.persist(order);
    em.persist(receipt);

    tx.commit();

} catch (RuntimeException failure) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }

    throw failure;

} finally {
    em.close();
}
```

This is a standard cleanup pattern on error, yet **provides no proof that rollback reversed a COMMIT that may already have succeeded**.

### 12.1. Commit May Already Have Finished on the Database

If the database committed before the TCP connection reset, a client-side rollback call cannot undo the committed transaction.

### 12.2. Local Transaction Status May Lack Information

`tx.isActive()` primarily reflects transaction state known to the API/provider. When the connection breaks, it is not a magical query into the server's durable commit decision.

### 12.3. Close the Broken EntityManager / Connection

After a serious failure in the JDBC/commit path, let the transaction manager/pool discard the untrustworthy connection and never reuse that EntityManager for business work. Open a fresh scope to reconcile.

### 12.4. Do Not Swallow Cleanup Errors

If rollback/close also fails, preserve the original exception and attach cleanup errors as suppressed details for diagnosis; never change an unknown outcome conclusion into "rolled back."

---

## 13. JTA and Transaction Manager Cases

In Jakarta EE or Spring with JTA, the transaction manager can coordinate transactions instead of the application calling `EntityTransaction.commit()` directly.

### 13.1. Commit Exceptions Sit at the Transaction Boundary

An EJB or Spring `@Transactional` method can finish its code body, while the exception occurs later when the container or transaction interceptor tries to commit.

### 13.2. Never Call `em.getTransaction()` on a JTA-Managed EntityManager

The container/transaction manager owns transaction lifecycle. Do not copy `RESOURCE_LOCAL` code into JTA environments as if semantics match.

### 13.3. JTA Status Is Not an Oracle After Connection Loss

Transaction managers keep transaction status or recovery logs, yet if a DB resource loses contact at commit decision time, the system may still need recovery or heuristic handling. Never use a disconnected local status flag to declare durability across all resources.

### 13.4. Distributed / XA Transactions

With multiple XA resources, certain failure modes yield heuristic or in-doubt states. That belongs to transaction manager / XA log recovery and resource managers, beyond simply querying one row in a single database. Never assume a single JPA transaction automatically spans multiple external non-DB systems atomically.

---

## 14. Spring `@Transactional`: Where to Catch the Error?

Suppose:

```java
@Transactional
public UUID createOrder(CreateOrderCommand command) {
    em.persist(...);
    return orderId;
}
```

Code inside the method reaches `return`. Then the proxy executes commit. If the commit ACK drops, the **caller of the proxy** receives the exception—not a `try/catch` inside the already-returned method body.

### 14.1. Separating Facade and Transactional Writer

A non-transactional bean calling a transactional bean:

```text
OrderSubmissionFacade.submit()
    |
    +--> OrderTransactionalWriter.writeOnce()
    |        [@Transactional begin ... commit]
    |
    +--> OrderReceiptReader.find()
             [new transaction / primary]
```

This creates a clean boundary where the facade can catch commit exceptions.

### 14.2. Self-Invocation Bypasses Proxy Advice

Calling `this.writeOnce()` inside the same bean does not necessarily traverse the Spring proxy, so `@Transactional` on `writeOnce` may not apply as intended.

### 14.3. Transaction Rollback Rules Differ from Commit Ambiguity

Spring normally rolls back when an unchecked exception escapes a transactional method under default rules, yet that **cannot undo a database COMMIT that already occurred**. Framework rollback policies and durable DB outcomes are distinct concepts.

---

## 15. Recovery: Is Looking Up the Receipt Enough?

If you read the receipt with matching key and digest from the primary, the outcome is confirmed under transaction atomicity. If not found, consider:

- The initial transaction had not reached commit yet.
- The database rolled back.
- COMMIT is still processing / not yet visible.
- Reconciliation read from a lagging replica.
- Failover is underway or a fresh connection hit a node lacking complete data.
- A cache/intermediary returned stale data.
- The transaction record was not written atomically due to a design bug.

### 15.1. Do Not Equate "Not Seen" with "Aborted"

Especially right after network loss, a read miss is insufficient to guarantee commit will not appear moments later.

### 15.2. Use Bounded Reconciliation

A strategy can poll primary for a bounded window with backoff/jitter. Once the receipt is confirmed, return success. If the deadline expires without proof, remain in `UNKNOWN` and let callers retry with **the same key**.

### 15.3. Retry with the Same Key Instead of a New Identity

When the business effect is protected by database uniqueness, a fresh transaction using **the same request ID** converges:
- Previous transaction committed → new attempt hits duplicate-key, then reads the receipt.
- Previous transaction rolled back → new attempt creates the record.
- Previous transaction still in-flight → new attempt may wait on a lock or time out; still requires bounded retries.

### 15.4. Reconciliation Itself Can Hit Ambiguous Outcomes

If a concurrent retry writes a new transaction and loses ACK too, stay on the same mechanism; never mint a new request ID to "escape unknown state."

---

## 16. Two Concurrent Retries with the Same Idempotency Key

Timeline:

```text
Request A                          Request B
---------                          ---------
BEGIN                              BEGIN
INSERT orders(request_id=K)
                                   INSERT orders(request_id=K)
                                   -> may wait on unique-key lock
COMMIT
A's ACK is lost
                                   -> duplicate key / conflict
A reconciles or returns UNKNOWN    B reads receipt K in a fresh tx
                                   -> returns the same Order ID
```

### 16.1. Must Have DB-Level Uniqueness

A mutex inside one JVM fails when A and B run on two different pods.

### 16.2. Duplicate Constraint Exception Does Not Automatically Mean "Prior Request Succeeded"

It could be a key collision with a different payload, an incomplete state row, or a different unique constraint violated. Identify **which constraint** failed and read the receipt/business record in a fresh transaction.

### 16.3. Do Not Keep Querying Inside a Failed Transaction

Once an INSERT triggers a constraint violation, many databases and providers place the transaction into a failed/rollback-only state. Safely finish that transaction and look up the receipt in a new transaction.

### 16.4. Timing Out on a Unique Lock Also Does Not Prove Prior Attempt Aborted

If attempt A is still committing/in-flight, request B can time out. Never switch to another request key; return pending/unknown per contract.

---

## 17. Defining Payload Fingerprints Properly

Suppose the JSON request body is:

```json
{
  "customerId": 801,
  "items": [
    { "productId": 125, "quantity": 2 }
  ]
}
```

A payload digest must remain stable when the client retries the same logical command.

### 17.1. Canonicalization

Canonicalize over a specified representation:
- Tenant ID.
- Authenticated principal or merchant scope if relevant.
- Command type/version.
- Product/quantity/amount/currency.
- Fields altering business effects.
- Deterministic item sorting if order is insignificant.
- Consistent `BigDecimal`/currency formatting, timezone, and Unicode rules.

### 17.2. Never Hash Raw Request Bodies Blindly

Differences in JSON whitespace, field order, or number formatting change raw digests despite identical semantics; conversely, omitting an important field can treat two distinct commands as one.

### 17.3. Pick an Appropriate Digest Algorithm

SHA-256 over a canonical representation is normally sufficient to compare contents for operation-identity integrity. It does not replace authentication. Under adversarial input where integrity/secrecy is needed, consider HMAC or binding the key to authenticated identity.

### 17.4. Never Log Full Sensitive Payloads

Logging request ID/correlation ID, digest, controlled tenant ID, and outcome suffices. Keep payment data and PII out of logs.

---

## 18. Lifespan of an Idempotency Key

Keys and receipts must survive long enough to cover:
- Client retries.
- Proxy/API gateway retries.
- Mobile app offline sync.
- Job scheduler retries.
- Payment provider callbacks.
- Incident reconciliation windows.
- Audit and business retention rules.

### 18.1. Expiring Keys Too Early Creates Duplicates

If the receipt is purged after 5 minutes and a client retries the same command after 30 minutes, the key appears brand new and creates a second Order.

### 18.2. TTL Is Not Just a Cache Setting

For money, orders, or critical operations, tie retention to the business lifecycle. You can retain lightweight tombstones/operation records longer than full entity cache entries.

### 18.3. Deleting Keys Requires an Explicit Policy

If privacy/retention mandates deletion, define the post-expiration retry contract. Never promise "same key is always exactly-once forever" when keys are purged after 24 hours.

---

## 19. Read-After-Write and Replica Lag

A setup with a primary and read replica:

```text
App -> Primary database: COMMIT
                 |
                 v
          Async replication
                 |
                 v
            Read replica
```

After COMMIT, the replica may not reflect the receipt immediately. If after losing ACK the app queries the replica:

```text
SELECT receipt WHERE request_id=K
-> 0 rows
```

that miss does not prove the primary did not commit.

### 19.1. Reconcile Against Primary When Confirmation Is Needed

Read-routing/failover middleware must ensure receipt lookups hit the authoritative source—do not simply slap `@Transactional(readOnly=true)` on the method and hope middleware skips replicas.

### 19.2. L2 Caches Can Mask Fresh Data

A JPA second-level cache or application cache holding old state can prevent lookups from reflecting the source of truth. Commit reconciliation must use a verified read path, typically bypassing shared caches when needed.

### 19.3. Primary Failover Complicates Matters Further

In clusters using async replication, failover/RPO policies affect transactions acknowledged by the former primary. After failover, understand the cluster's durability/recovery contract; "missing on the new primary" is not universal proof of what happened on the old primary across every topology.

### 19.4. Isolation Levels Do Not Solve Lost ACKs

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` govern intra-DB visibility and concurrency; they do not make network ACK delivery reliable.

---

## 20. Never Use the Stale EntityManager to Confirm

After a connection or commit failure:

```java
try {
    tx.commit();
} catch (RuntimeException ex) {
    // Do not continue here:
    Order old = em.find(Order.class, orderId);
}
```

Problems:
- The connection may already be invalid.
- The persistence context may hold uncommitted managed entities.
- `find` may return the object from the first-level cache without querying the DB.
- The transaction may be rollback-only/failed.
- The provider is mid-exception handling.

### 20.1. Managed Entities Are Not Proof of Commit

A persisted `Order` stays in memory even when the DB transaction rolls back.

### 20.2. Open a Fresh Context and Fresh Transaction

After the old transaction cleanly exits scope, use a new `EntityManager` and never use old managed state as commit evidence.

### 20.3. Do Not Rely on `contains()`

`em.contains(order)` only checks whether the entity is managed in that persistence context. It does not prove durable database commit.

### 20.4. `EntityManagerFactory.getCache().contains()` Is Also Insufficient

Presence in the shared cache is not a source of truth for committed rows, especially given provider/cache invalidation and write timing differences.

---

## 21. Outbox Solves Post-Commit Event Publishing

After creating an Order, applications frequently publish `OrderCreated` for inventory, search indexing, or notifications.

Wrong:

```java
@PostPersist
void sendOrderCreated() {
    broker.publish(new OrderCreatedEvent(id));
}
```

Or:

```java
em.persist(order);
broker.publish(event);
tx.commit();
```

In both cases, the broker can receive the event while the DB transaction later rolls back.

### 21.1. Transactional Outbox

Write Order and Outbox event in the same transaction:

```text
BEGIN
  INSERT orders(...)
  INSERT order_operation_receipt(...)
  INSERT outbox_message(...)
COMMIT
```

When COMMIT outcome is unknown:
- If DB committed → Order, Receipt, and Outbox all committed.
- If DB rolled back → none of the three exist.

A separate publisher reads committed outbox rows and sends to the broker.

### 21.2. Outbox Does Not Mean Exactly-Once Delivery

The publisher can send the message and crash before marking it sent, causing duplicate delivery. Consumers must be idempotent by event ID.

### 21.3. Outbox and Idempotency Protect Different Problems

- **Idempotency keys** prevent a client command from creating duplicate business effects.
- **Outboxes** ensure events are saved atomically with state and published after commit.
- **Consumer idempotency** prevents reprocessing the same event from duplicating downstream effects.

Combine all three layers rather than picking one and assuming everything is solved.

---

## 22. Payment Gateways: No Single DB Transaction Covers Everything

Dangerous example:

```java
@Transactional
public void payOrder(PayCommand command) {
    paymentGateway.charge(command.card(), command.amount());
    em.persist(new PaymentRecord(...));
}
```

If the gateway charge succeeds yet DB commit loses ACK or rolls back, the application may not know the external payment occurred. Blind retries can **double-charge**.

### 22.1. Separate Financial Operation Identity

Send a stable payment operation ID / idempotency key to the gateway when supported by the gateway.

### 22.2. Persist Workflow State

Use a payment intent/state machine with a durable operation key:

```text
CREATED -> SUBMISSION_PENDING -> PROVIDER_CONFIRMED -> ACCOUNTED
                    |                    |
                    v                    v
                 UNKNOWN             FAILED/REVERSED
```

Design state transitions around explicit transaction boundaries and recovery. Never invoke the gateway with a fresh key on each retry.

### 22.3. Gateway Results Also Have Ambiguous Outcomes

If an HTTP charge request times out, the gateway may have processed it. Query the provider using the operation key / transaction reference, or reconcile via settlement/webhooks, instead of assuming "not charged."

### 22.4. Never Treat a DB Outbox as Atomic with the Gateway

A transactional outbox ensures publishing the **communication intent** after DB commit, yet does not pull the gateway into the database transaction. You still need idempotency, reconciliation, and potentially compensating actions/refunds per business rules.

---

## 23. Internal Money Transfers: Keep the Ledger Idempotent

When transferring between two accounts in the same database, all debits, credits, and ledger entries must execute atomically under a unique operation key.

Example:

```sql
CREATE TABLE transfer_operation (
    transfer_id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    request_id VARCHAR(100) NOT NULL,
    from_account_id BIGINT NOT NULL,
    to_account_id BIGINT NOT NULL,
    amount DECIMAL(19, 4) NOT NULL,

    CONSTRAINT uk_transfer_request
        UNIQUE (tenant_id, request_id)
);
```

For a given request ID, at most one transfer commits. If the ACK drops, reconcile `transfer_operation` and ledger entries by operation identity.

### 23.1. Do Not Inspect Balances by Subtraction to Guess Whether a Transfer Ran

Balances can be modified by other concurrent transfers. Looking at `balance_before`/`balance_after` does not uniquely confirm whether a specific operation committed.

### 23.2. Ledger Entries Carry Transaction References

Debit and credit entries should reference the transfer/operation ID and carry constraints preventing duplicate effects on retry.

### 23.3. DB Constraints/Locking Protect Concurrency

Idempotency stops repeating the same operation, yet does not stop two distinct operations from overspending; you still need account locking, conditional updates, or ledger invariants.

---

## 24. Why Doesn't `@Version` Replace an Idempotency Key?

JPA optimistic locking:

```java
@Version
private long version;
```

detects concurrent updates on the same entity when provider mapping and transaction semantics align.

Yet two retries can create **two brand-new entities**:

```text
Attempt 1 -> Order#A @Version=0
Attempt 2 -> Order#B @Version=0
```

There is no shared entity identity for optimistic locking to detect as a conflict.

### 24.1. Only a Unique Operation Key Prevents Duplicate Creates

The constraint `(tenant_id, request_id)` guarantees two attempts cannot create two business records for the same operation.

### 24.2. `@Version` Remains Useful

When retries update **the same entity**, optimistic locking prevents lost updates, while idempotent command semantics remain necessary to avoid crediting/decrementing twice.

### 24.3. `quantity = quantity - 1` Is Not Idempotent on Its Own

If a retry reruns DML after the first commit succeeded, quantity drops twice. Use operation records or keyed conditional updates.

---

## 25. Statements That Look Idempotent Yet Are Insufficient

Compare:

```sql
UPDATE account
SET status = 'ACTIVE'
WHERE id = 10;
```

Repeating may yield the same final column state under certain conditions.

Whereas:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = 125;
```

Repeating **changes state a second time**.

### 25.1. Idempotency Is Measured by Business Effects, Not Just SQL Syntax

Even when `SET status = 'ACTIVE'` is column-idempotent, the operation might generate audit rows, increment versions, fire triggers, create outbox events, or start external workflows. Evaluate the entire transaction.

### 25.2. Upsert Is Not a Complete Guarantee

`INSERT ... ON CONFLICT DO UPDATE` or database `MERGE` helps enforce uniqueness yet does not automatically resolve conflicting payloads, duplicate side effects, isolation nuances, or lost responses.

### 25.3. Exactly-Once Processing Is a Conditional Goal

In practice, teams build **at-least-once delivery + idempotent effects + reconciliation**. Never claim end-to-end exactly-once without airtight contracts across every system involved.

---

## 26. When Is Retrying Permitted?

Before retrying, answer:

1. Did the previous attempt **definitely not commit**, or is the outcome unknown?
2. Does the operation have a stable idempotency key?
3. Does the database enforce a unique constraint on that key?
4. Are all business writes inside the same transaction?
5. Do external effects have their own idempotency?
6. Does the retry carry the same payload digest?
7. Are time/attempt caps and backoff enforced?
8. Is reconciliation in place when multiple attempts race?

### 26.1. Retrying After Confirmed Abort

With proof that the transaction rolled back and when business rules allow, retry with the same operation key.

### 26.2. Retrying After Unknown

Retry only with the exact same key and when duplicate effects are prevented. If idempotency cannot be guaranteed, escalate to **manual reconciliation** or a safer workflow rather than resending.

### 26.3. Do Not Pointlessly Retry Business Errors

Validation errors, missing permissions, payload conflicts, or insufficient funds will not succeed by immediately retrying.

### 26.4. Do Not Retry Too Aggressively

Use exponential backoff, jitter, and retry budgets to avoid retry storms after database failovers.

---

## 27. Timeout Policies and the `UNKNOWN` State

An API must distinguish:

```text
Client request timeout  != DB transaction rollback
JDBC socket timeout     != DB transaction rollback
SQL statement timeout   != always unknown commit outcome
COMMIT ACK lost         => outcome may be unknown
```

### 27.1. Timeouts in Pre-Commit Phases

If the database returns a specific error and the transaction is confirmed aborted, classify as a definite failure. Generic connection drops rarely tell you the exact phase.

### 27.2. Timeouts at the Commit Boundary

Without a certain result, represent the outcome as unknown in application control flow.

### 27.3. Deadlines Must Have a Stopping Point

Never hold an HTTP request open indefinitely waiting on the primary. After a bounded probe/retry budget, return a status matching the API contract and let clients poll a status endpoint or retry with the same key.

### 27.4. Never Claim "Transaction Pending" Unless Durable

Without a committed operation record, returning `202 Accepted` implying "the server definitely received and will process this" can be false. Distinguish `accepted-and-durable` from `outcome-unknown`.

---

## 28. Mapping HTTP Responses

| Scenario | Reference response | What it must convey |
|---|---|---|
| Order commit confirmed | `201 Created` | Resource ID/URI |
| Retry same key/payload, record already committed | `200 OK` or replay original success response | Same Order ID |
| Same key yet different payload | `409 Conflict` | No new resource created |
| Workflow accepted and durable state exists yet unfinished | `202 Accepted` | Status endpoint / operation ID |
| Commit outcome unknown, no confirmed durable pending record | `503/504/5xx` or dedicated error contract | Never claim rollback; retry with same key |
| Invalid client validation | `400/422` per API | Command not executed |
| Unauthorized tenant | `401/403/404` per security policy | Never leak another tenant's operations |

These are API design guidelines, not HTTP rules mandated by JPA. Most importantly, **responses must never state an outcome contradicting available evidence**.

### 28.1. Responses Should Name the Retry Key

When returning a temporary or unknown error, provide the operation/request ID and instruct callers to reuse the idempotency key rather than starting a brand-new command.

### 28.2. Do Not Leak Database Internals

Never return full SQL, JDBC URLs, connection credentials, stack traces, or raw transaction logs in responses.

### 28.3. Status Endpoint

An endpoint:

```http
GET /operations/{requestId}
```

can return confirmed status for the authenticated tenant. If no receipt exists yet, return `UNKNOWN`/`NOT_YET_CONFIRMED`—**do not** infer definitive not-found immediately after an outage while within the reconciliation window.

### 28.4. Callers Must Not Treat HTTP 200 as the Sole Proof

An HTTP success response can also drop in transit. Clients need idempotency keys and status APIs to handle cases where the server committed yet the HTTP response never arrived.

---

## 29. State Machine for Durable Operations

Multi-step workflows may need an explicit state machine:

```text
REQUESTED (durable)
      |
      v
PROCESSING (leased/fenced)
      |
      +----> SUCCEEDED (durable result)
      |
      +----> FAILED (definite)
      |
      +----> UNKNOWN (needs reconciliation)
                     |
                     +--> SUCCEEDED
                     +--> FAILED/RETRYABLE
                     +--> MANUAL_REVIEW
```

### 29.1. This Is a Multi-Transaction Workflow

Unlike a receipt written atomically with Order in one transaction, `REQUESTED` may commit first to ensure the request is durably captured. Workers then need leases, fencing, and idempotency so two workers cannot duplicate effects.

### 29.2. `PROCESSING` Does Not Mean Order Committed

A prior request record shows the workflow was accepted, yet effects may not have succeeded. Never infer completion from a processing flag.

### 29.3. Leases and Fencing

If worker A times out and worker B picks up the job, A might wake up afterward. Use generation/fencing tokens or optimistic versions so stale workers cannot overwrite newer state; business effects must still be idempotent by operation ID.

### 29.4. Manual Review Has Its Place

When proving the outcome fails and the business effect cannot safely retry (e.g., an external provider lacking idempotency), route to human reconciliation instead of endlessly retrying automatically.

---

## 30. What If No Receipt Is Found After a Timeout?

A decision flow:

```text
Commit throws exception / connection lost
                |
                v
      Definite abort evidence?
         /                 \
       Yes                 No
        |                   |
        v                   v
   FAILED/RETRYABLE    OUTCOME_UNKNOWN
                              |
                              v
                     New transaction + primary
                              |
                   +----------+-----------+
                   |                      |
                   v                      v
             Receipt found            Not found
                   |                      |
                   v                      v
            Digest matches?         Bounded probe retry
              /      \                    |
            Yes      No                   v
             |        |              Evidence found?
             v        v                /      \
         CONFIRMED  CONFLICT         Yes      No
                                      |        |
                                      v        v
                                  RESOLVED  UNKNOWN
                                               |
                                               v
                                   Retry SAME key only
                                   if effects idempotent;
                                   otherwise reconcile
```

### 30.1. Positive and Negative Evidence Are Asymmetric

An existing receipt with a matching digest under atomicity guarantees is strong evidence. Not finding it immediately after connection loss is weak evidence.

### 30.2. A Deadline Does Not Change Ground Truth

Reaching 30 seconds without seeing a record does not prove the DB will never commit, particularly during failovers or network partitions. Deadlines only bound **how long the system waits automatically** before transitioning to the next recovery state.

---

## 31. Database Failover and Durability Contracts

Database clusters vary in replication modes, quorum rules, and failover behaviors. Commit acknowledgment guarantees depend on both the DB and its topology.

### 31.1. Single-Node Database

With one database instance and a durable transaction log, once commit is confirmed, data follows the DB's durability contract. Losing the ACK still leaves the client ignorant of the outcome.

### 31.2. Asynchronous Replication

A primary may commit while replicas lag behind. If failover happens before replication catches up, the transaction's fate on the new primary depends on recovery/RPO policies. Understand your topology when designing read verification.

### 31.3. Synchronous / Quorum Replication

Reduces the risk of losing committed data during failover, yet does not eliminate **clients missing ACKs**.

### 31.4. Driver Error Codes Need Context

SQLState, vendor error codes, and exception chains help classify failures, yet there is no portable JPA rule saying "any `SQLException` with code X means the transaction definitely rolled back" across all DBs, drivers, and topologies.

### 31.5. A Fresh Connection Succeeding Does Not Prove the Old Transaction Rolled Back

Recovery must inspect the operation identity/receipt, not just a health check saying "the DB is back online."

---

## 32. JPA Exceptions and Provider Wrappers

Across different stacks, commit failures surface via:

- `jakarta.persistence.RollbackException`.
- `jakarta.persistence.PersistenceException`.
- Spring `TransactionSystemException`.
- Spring `DataAccessException` subtypes.
- Hibernate JDBC/transaction exceptions.
- JDBC `SQLException` in the cause chain.
- Container/JTA-specific transaction exceptions.

Not all of these classes share identical commit semantics.

### 32.1. `RollbackException` Is Not a Network Oracle

An exception named `RollbackException` indicates the transaction did not commit cleanly per the transaction manager, yet when a network fault leaves DB outcome genuinely unknown, rely on concrete evidence from managers/drivers and recovery logs rather than guessing from the class name.

### 32.2. Do Not Build Core Logic by Parsing Message Text

Messages like `"connection reset"` vary by driver, version, and locale. Classification should use error codes, cause types, and fault-scenario tests, falling back to `UNKNOWN` when evidence is insufficient.

### 32.3. Preserve the Cause Chain

When wrapping into domain/infrastructure exceptions, retain the original cause and transaction phase in telemetry. Never throw `new RuntimeException("Failed")` discarding SQLState or critical network diagnostics.

### 32.4. The Exact Phase May Be Unclear

Inside Spring interceptors, commit-time exceptions are wrapped; tracing helps verify SQL/flush finished and `COMMIT` was attempted. Even with strong tracing, client-side knowledge can still be insufficient to prove durable outcome.

---

## 33. Connection Pooling and EntityManager Lifecycle

Connection pools may automatically close/evict broken connections. Still, never:

- Return a broken JDBC connection to the pool as healthy.
- Reuse the same EntityManager for verification queries after a commit exception.
- Treat a pool health check as proof of rollback.
- Start a new transaction on the same physical connection whose state is unknown.

### 33.1. End the Old Scope

Close the EntityManager or let the container dispose transaction resources per framework contract, log the exception, and move reconciliation to a fresh scope.

### 33.2. Reconciliation Needs a Fresh Connection

A fresh EntityManager/transaction normally leases an appropriate connection. If middleware routes reads to replicas, explicitly enforce authoritative primary routing.

### 33.3. Timeouts Differ Across Layers

Distinguish pool acquisition timeouts, socket timeouts, statement timeouts, and transaction timeouts. They have different impacts and recovery semantics.

---

## 34. When Should Transaction-Status APIs Be Used?

Some transaction managers or database services provide recovery/status APIs. If designed to query by **durable transaction ID** and return authoritative outcomes, they can be used.

### 34.1. Portable JPA Has No Commit Receipt API

`EntityTransaction.isActive()` does not answer "did the server commit when the connection dropped?" JPA `EntityManager` has no portable method returning durable transaction decisions after session loss.

### 34.2. XA Recovery

In XA systems, transaction managers maintain recovery logs/Xids and reconcile in-doubt branches. That requires dedicated operational procedures—never resolve heuristic outcomes by reading a single business table and assuming all resources agree.

### 34.3. Business Receipts Are Usually Easier to Maintain

A row with a unique operation ID and atomic business state yields direct business verification without coupling the application to DB commit protocol internals.

---

## 35. Transactional Inbox for Consumers

When broker events are redelivered, consumers face ambiguous DB commits too:

```text
Broker delivers OrderPaid(eventId=E)
Consumer updates DB + saves processed_event(E)
COMMIT ACK lost
Broker redelivers E
```

Without storing the event ID, the consumer can process the event twice.

### 35.1. Inbox Pattern

In the same DB transaction:

```sql
INSERT INTO processed_event (consumer_name, event_id)
VALUES ('inventory-consumer', 'E-123');

UPDATE inventory
SET reserved = reserved + 1
WHERE product_id = 125;
```

Add `UNIQUE (consumer_name, event_id)`. On redelivery, a duplicate inbox key shows the event already processed in a committed transaction—still verify payload/handler semantics and read dedicated receipts if the operation is complex.

### 35.2. Never ACK the Broker Before DB Commit

ACKing early followed by DB rollback loses the event. ACKing after commit when the ACK drops causes broker redelivery; inbox/idempotency absorbs duplicate delivery.

### 35.3. Inbox and Outbox Work Together

Outboxes protect publishing from source transactions; inboxes protect processing at destinations. Both require stable operation identities and durable constraints.

---

## 36. Testing Real Failure Scenarios: Do Not Only Mock Commit Exceptions

A unit test might do:

```java
when(transactionManager.commit(any()))
    .thenThrow(new RuntimeException("connection reset"));
```

This tests application branching, yet **does not prove** whether the database committed or rolled back when connections drop at different points.

### 36.1. Fault Windows to Simulate

| Fault window | Possibility | System expectation |
|---|---|---|
| Before BEGIN | No transaction | No effect |
| After BEGIN, before INSERT | Uncommitted transaction | No duplicates after retry |
| After INSERT/FLUSH, before COMMIT | Uncommitted writes | Never claim committed |
| After sending COMMIT, before DB decision | Unknown to client | Reconcile |
| After DB commit, before ACK | DB committed, client got error | Retry creates no duplicates |
| After DB ACK, before HTTP response | Server knows commit, client timed out | Retry returns same result |
| During primary failover | Outcome depends on DB topology | Never conclude solely from timeout |
| During outbox publish | Broker may have received | Consumer idempotent |
| After consumer commit, before broker ACK | DB applied, event redelivered | Inbox prevents duplicates |

### 36.2. Network Proxy / Fault Injection

In isolated test environments, use a network proxy or test harness to sever connections during COMMIT/ACK. Never run such experiments against production databases.

### 36.3. Simple Sleeps Cannot Reproduce All Fault Windows

Adding `Thread.sleep()` before `commit()` only slows execution; it does not sever the connection after DB commit and before ACK. Tests need deterministic fault points or verification of final database state.

### 36.4. Verify Outcomes by Business Key

Even when the client times out, post-recovery assertions must confirm at most one Order/Transfer per key and a receipt matching business state.

---

## 37. Integration Test Scenario: Commit Succeeded Yet ACK Dropped

Assume the test harness injects a fault right after the database commits.

Steps:

1. Prepare request K with digest P.
2. Call create-order; fault injector prevents the client from receiving COMMIT ACK.
3. Facade receives error/`UNKNOWN`.
4. Open a fresh transaction on primary.
5. Query `(tenantId, K)` and verify the receipt exists.
6. Retry with the same K/P.
7. Assert the same Order ID is returned.
8. Assert only one Order and the exact expected OrderLines exist.
9. Assert only one logical outbox event ID exists (or duplicate deliveries are deduplicated).
10. Assert no non-DB side effect ran twice.

### 37.1. The Positive Case Is the Most Important Test

Many teams test only "commit fails and rolls back" and then trust retries. The **"committed yet ACK lost"** window is where duplicate bugs hide.

### 37.2. Do Not Assert Only HTTP Status

Even if the first attempt returned HTTP 500, the database state may have committed. Tests must inspect data via an independent transaction and verify business uniqueness.

---

## 38. Integration Test Scenario: Transaction Rolled Back

Design a test where the database produces a definitive abort, such as a pre-commit constraint violation.

1. Submit request K/P.
2. Trigger a constraint violation causing transaction rollback.
3. Verify in a fresh transaction that Order, Receipt, and Outbox are absent.
4. If business policy allows retrying after fixing input, retry K/P or a new key per contract.
5. Assert zero partial business writes exist.

### 38.1. Do Not Simulate Rollback Using Lost Commit ACK

A connection reset does not let you assert "definitely rolled back." To test confirmed aborts, use an error condition that demonstrably aborts the transaction with evidence.

### 38.2. Do Not Ignore Other Constraint Errors

If the transaction rolled back due to a different unique constraint (e.g., product SKU), return the proper conflict/rejected outcome rather than falling back to an uninformed commit-unknown state.

---

## 39. Integration Test Scenario: Two Concurrent Retries

Use the same `(tenantId, requestId)` and send two concurrent requests.

Expectations:

- One winner can INSERT/COMMIT.
- The other may wait, hit a unique conflict, or return `UNKNOWN` depending on timeouts/drivers.
- After reconciliation, both clients receive **the same Order ID** when payloads match.
- If payloads differ, the second request receives `CONFLICTING_REQUEST`.
- Zero duplicate business effects and zero external double-charges.

### 39.1. Unique Keys Can Cause Lock Waits

Concurrent INSERTs with the same unique key can wait for the earlier transaction to finish. Configure connection/pool timeouts and retry budgets properly.

### 39.2. Do Not Query Inside an Aborted Transaction

When the second attempt gets a unique violation, open a fresh transaction to read the receipt; never try running SELECT inside a failed transaction.

### 39.3. Tests Must Run Against a Real DB

In-memory mocks test neither database uniqueness, transaction isolation, nor locking behavior.

---

## 40. Integration Test Scenario: Primary/Replica Lag

1. App writes Order/Receipt to primary.
2. Sever ACK / simulate lost response.
3. Immediately query replica; receipt may not be visible yet.
4. Query primary; if receipt exists, confirm commit per consistency contract.
5. Ensure recovery does not classify as failed merely due to a replica read miss.
6. Retry with the same key and assert no duplicates.

If production routes automatically based on `readOnly=true`, write a test confirming the reader genuinely targets primary.

---

## 41. Integration Test Scenario: Process Crash

A process crash can happen:

- Before the transaction starts.
- After INSERT/FLUSH yet before COMMIT.
- After COMMIT is accepted yet before the HTTP response.
- After the response is built yet before all bytes are sent.

### 41.1. Keys Must Exist on the Client or Job Scheduler

If the request ID is generated solely in server RAM after receiving the request, a crash leaves the client without a key for retrying. APIs need strategies to supply or receive operation keys before business effects occur.

### 41.2. Process Restarts Must Not Erase Idempotency Evidence

Receipts need durable DB storage, not just in-memory JVM caches.

### 41.3. Recovery Workers

With a durable workflow request table, a post-restart worker can scan operations in unknown states, reconcile them, and re-drive using the same idempotency key.

---

## 42. Observability and Metrics for Unknown Commit Outcomes

Collect:

| Metric | Purpose |
|---|---|
| `db_commit_attempts` | Total commit attempts |
| `db_commit_errors` | Errors observed at the transaction boundary |
| `commit_outcome_unknown_total` | Operations requiring reconciliation |
| `receipt_probe_success_total` | Unknowns resolved via receipts |
| `receipt_probe_errors_total` | Reconciliation path failures |
| `idempotency_replay_total` | Retries returning stored prior results |
| `idempotency_payload_conflict_total` | Same key with differing payloads |
| `reconciliation_age_seconds` | Duration from unknown to resolved |
| `manual_review_backlog` | Operations awaiting human intervention |
| `duplicate_business_effect_incidents` | Critical correctness indicator |
| `outbox_delivery_retry_total` | Post-commit publishing retries |
| `db_failover_events` | Correlate unknown spikes with DB topology |

### 42.1. Correlation IDs

Log a consistent `requestId`/operation ID across API, service, DB receipt, outbox, and message consumers.

### 42.2. Do Not Log Sensitive Data

Never log raw payment credentials, full customer details, or SQL parameter values unnecessary for reconciliation.

### 42.3. Alert on Business Effects

A single lost commit ACK may be minor if reconciliation resolves it automatically. Yet double charges or unconfirmed money transfers are correctness incidents deserving higher priority than normal latency alerts.

---

## 43. Operational Runbook When Unknown Commits Are Detected

1. Identify operation ID, tenant scope, payload digest, and incident timestamp.
2. Never ask the customer to create a brand-new operation to "try again."
3. Check database cluster primary/failover/replication status.
4. Read the receipt or business row in a fresh transaction against the authoritative source.
5. If a receipt with a matching digest exists, conclude the business transaction committed.
6. If a receipt with a different digest exists, handle the idempotency-key conflict.
7. If absent, check whether the original operation is still in-flight or the system is failing over.
8. When safe, retry the same key along a path guarded by unique constraints / idempotent effects.
9. For external payments/services, look up the provider transaction by the original key.
10. Escalate to manual review if safe retries cannot be guaranteed.
11. Inspect outbox/inbox to verify downstream events are neither missing nor duplicated.
12. Record the reconciliation outcome and correlation ID for support; never run ad-hoc manual SQL edits carelessly.
13. Add regression tests and refine error classification if a new failure mode emerged.

### 43.1. Support Must Not Conclude from HTTP 500

A request returning 500 from a lost commit acknowledgment may have created an Order. Before canceling, refunding, or recreating, look up the durable operation identity.

### 43.2. Do Not Manually Patch Data Without Knowing Dependencies

Deduplicating Orders or Payment records can impact inventory, ledgers, notifications, and audits. Business remediation needs explicit procedures.

---

## 44. Anti-Patterns to Avoid

| Anti-pattern | Why it is dangerous | Right approach |
|---|---|---|
| "Commit threw an exception so it definitely rolled back" | ACK can drop after DB commit | `UNKNOWN` + reconcile |
| Retry with a new UUID/request ID | Creates duplicate effects | Reuse same idempotency key |
| Use `em.flush()` as a success flag | Flush has not committed | Commit / receipt |
| Use generated ID as commit proof | ID can be assigned before commit | Read committed row |
| Call rollback and trust effects vanished | Cannot undo an already committed tx | Fresh-transaction verification |
| Re-query using broken EntityManager | L1/connection state unreliable | Fresh context/connection |
| Read replica and conclude non-existent | Replication lag | Authoritative read |
| Use only process-local dedupe maps | Fails across nodes and restarts | DB uniqueness |
| `existsByKey` then INSERT without constraint | Race condition | `UNIQUE` key |
| Same key, different payload returns success | Confuses two operations | Digest conflict |
| Expire receipts too soon | Retries after TTL create duplicates | Align retention policy |
| Publish messages before DB commit | Events escape for rolled-back txs | Transactional outbox |
| Charge payment gateway inside DB tx and retry | Double charges | External idempotency + reconciliation |
| `@Version` replacing unique operation keys | Does not stop duplicate creates | Business key uniqueness |
| Catch every exception and return `FAILED` | Hides ambiguous outcomes | Explicit error taxonomy |
| Unbounded retries | DB overload, hanging requests | Backoff / budget |
| `202 Accepted` without durable state | Promises processing without proof | Explicit `UNKNOWN` |
| Write receipt in a separate tx from business data | Receipt lies about state | Atomic receipt |
| Unit mocks replacing fault injection | Never simulates lost ACK | Integration/network tests |
| Ignore downstream consumers | Can duplicate business effects | Inbox / idempotency |

---

## 45. Practice Exercises

### Exercise 1. Flush Succeeds Yet Commit ACK Drops

`em.flush()` succeeds; `tx.commit()` throws a connection exception.

**Answer:** Never assume rollback. The commit outcome may be unknown. Reconcile using operation key/receipt.

### Exercise 2. Can Rollback After Commit Succeed?

The database committed, yet the client missed the ACK.

**Answer:** Calling rollback on the old connection cannot revert an already committed transaction.

### Exercise 3. Retry Generates a New UUID

First attempt `Order#A` may have committed; retry creates `Order#B`.

**Answer:** Duplicate risk. Retriable operations must retain the same idempotency key backed by DB uniqueness.

### Exercise 4. Receipt in the Same Transaction

Order and receipt share a transaction; a fresh primary read finds the receipt.

**Answer:** Strong evidence Order committed when atomicity/schema assumptions hold and digests match.

### Exercise 5. Receipt Missing on a Replica

**Answer:** Does not prove rollback; the replica may lag. Read the authoritative primary.

### Exercise 6. Receipt Missing Immediately on Primary

**Answer:** Does not necessarily prove abort, as the original transaction could still be in-flight or failover unsettled. Continue bounded reconciliation or safe retry with the same key.

### Exercise 7. Same Key, Different Payload

**Answer:** Return conflict; never replay prior success for a different command.

### Exercise 8. Two Pods Handle the Same Request

**Answer:** Use DB-level unique constraints and retry/readback logic. Local mutexes are insufficient.

### Exercise 9. Unique Violation on Retry

**Answer:** Never automatically assume the retry represents a valid duplicate request. Identify the constraint, end the failed transaction, read the receipt, and compare digests.

### Exercise 10. Payment Gateway Charge Timeout

**Answer:** Never re-charge using a new key. Use provider idempotency/status APIs and reconciliation.

### Exercise 11. Spring Method Already Returned

`@Transactional` body runs `return orderId`, then proxy commit throws an exception.

**Answer:** Caller did not receive completed success; returning from the method body does not equal commit success. Catch outside the transactional proxy in a facade.

### Exercise 12. Self-Invocation

`this.writeOnce()` calls a `@Transactional` method in the same bean.

**Answer:** Default Spring proxy advice may not apply. Extract a separate bean or use appropriate transaction orchestration.

### Exercise 13. `EntityManager.contains(order)`

**Answer:** Reflects only managed state in that context, not committed durability.

### Exercise 14. `@Version` on Order

Two retries generate two different Order IDs.

**Answer:** `@Version` does not stop duplicate creations; a unique request key is needed.

### Exercise 15. Outbox Publishes Twice

Publisher sends an event and crashes before marking it sent.

**Answer:** At-least-once delivery; consumers need idempotency to avoid duplicate effects.

### Exercise 16. Broker Redelivery After Lost Consumer Commit ACK

**Answer:** Transactional inbox / processed-event unique keys prevent duplicate business processing.

### Exercise 17. `202 Accepted`

No durable operation record exists while DB commit outcome is unknown.

**Answer:** Do not return 202 implying durable acceptance; the API needs an honest `UNKNOWN`/error contract.

### Exercise 18. Timeout After 30 Seconds Still Missing Receipt

**Answer:** Expiring a deadline does not prove rollback. Transition to `UNKNOWN`/reconciliation and retry the same key if idempotent.

### Exercise 19. Connection Pool Comes Back Online

**Answer:** Pool health does not tell you whether the old transaction committed; look up the operation identity.

### Exercise 20. Primary Failover with Async Replica

**Answer:** Examine replication/RPO/durability contracts; a read miss on the new primary cannot be treated as universal proof across every topology.

### Exercise 21. Precheck Existence Before INSERT

**Answer:** Subject to race conditions. UNIQUE constraints enforce concurrency safety.

### Exercise 22. Retrying `SET available = available - 1`

**Answer:** Non-idempotent. Needs an operation guard/receipt and transaction atomicity.

### Exercise 23. Receipt Written in an Independent Transaction Before Order

**Answer:** Risks recording a success receipt while Order never committed; fails to guarantee single-transaction atomicity.

### Exercise 24. Re-Querying with the Old EM After Lost ACK

**Answer:** Unreliable due to connection, L1, and transaction states. Open a fresh EntityManager and transaction.

### Exercise 25. Unbounded Retries

**Answer:** Unsafe for system load. Enforce bounded retries, backoff, and escalation.

### Exercise 26. Service Returns `FAILED` on Every SQL Timeout

**Answer:** Fails to capture commit ambiguity. Use error classification plus reconciliation.

### Exercise 27. No Downstream Idempotency

DB order is unique, yet each retry sends email/charges again.

**Answer:** Not end-to-end idempotent. Use outboxes and external operation keys.

### Exercise 28. Hashing Raw JSON

Two logically identical requests differ in JSON property order, yielding different digests.

**Answer:** Use a canonical representation matching business semantics.

### Exercise 29. Receipt Exists Yet Digest Mismatches

**Answer:** Never return the old result as if it were the same command. Report an idempotency conflict per security policy.

### Exercise 30. Mocking `commit()` to Throw `SQLException`

**Answer:** Tests branching only; integration/fault-injection tests are needed to verify behavior in the DB-committed-yet-ACK-lost window.

---

## 46. Checklist for Designing Recovery from Unknown Commit Outcomes

1. Does the operation have a durable idempotency key reused across retries?
2. Is the key scoped by authenticated tenant/account/merchant?
3. Does the same key and payload replay the same business result?
4. Is the same key with a different payload detected as a conflict?
5. Does the database enforce a UNIQUE constraint on operation identity?
6. Do business writes and receipt/outbox share the same transaction?
7. Does the receipt store the result identifier and payload digest?
8. Do you avoid treating a receipt as committed solely because `persist`/`flush` ran?
9. Are success, definite abort, and unknown explicitly separated?
10. Does your error classifier recognize commit-phase network failures?
11. Are exception causes and correlation IDs preserved?
12. Are retries with fresh keys blocked for the same command?
13. Is there a bounded retry/backoff/jitter procedure?
14. Does reconciliation use a fresh transaction and connection?
15. Is reconciliation routed to the authoritative source?
16. Are stale JPA L1/L2/application caches avoided?
17. Do you avoid concluding abort solely from a receipt read miss?
18. Are in-flight original transactions and unique-lock waits handled?
19. Does idempotency retention match business SLAs?
20. Are duplicate effects prevented in external services?
21. Do gateways/payment providers use idempotency keys and status lookups?
22. Is there a transactional outbox for post-commit event publishing?
23. Do consumers enforce idempotent inbox / processed-event guards?
24. Do rollback/error policies align with Spring/JTA transaction boundaries?
25. Do you avoid using `em.flush()`/`@PostPersist`/generated IDs as commit proof?
26. Are failover and replica lag handled per DB topology?
27. Is there a status endpoint or API error contract for `UNKNOWN`?
28. Is there a support/manual review path for unresolved operations?
29. Are metrics emitted for unknown outcomes and reconciliation age?
30. Do tests cover lost ACK after successful commit, not just rollbacks?
31. Do tests cover concurrent same-key retries?
32. Do tests cover same-key payload conflicts?
33. Do tests cover transaction constraint failures and cleanup?
34. Do tests cover process crashes before and after commit?
35. Do tests run against the real database/driver/transaction manager stack?
36. Are duplicate Order/Payment/Ledger effects proven absent under fault injection?
37. Is there an operational runbook clarifying SRE/DBA/business reconciliation ownership?
38. Is there an explicit contract on consistency, retention, and failover data-loss behavior?

---

## 47. Overall Practical Workflow

```text
                   Client sends command K/P
                            |
                            v
                 Validate auth/tenant/payload
                            |
                            v
                 Committed receipt K exists?
                     /              \
                   Yes               No
                    |                 |
                    v                 v
             Digest matches?     Transactional writer
               /      \          /         \
             Yes       No   commit OK    commit error
              |         |        |            |
              v         v        v            v
           Replay    Conflict CONFIRMED  Classify evidence
           result                             |
                                  +-----------+-----------+
                                  |                       |
                             Definite abort             Unknown
                                  |                       |
                                  v                       v
                           Retry/reject policy    Fresh primary receipt probe
                                                         |
                                               +---------+---------+
                                               |                   |
                                             Found              Not found/
                                               |                 read failed
                                               v                   |
                                         Digest check              v
                                         + confirm          UNKNOWN + bounded
                                                            reconciliation
                                                                   |
                                                                   v
                                                        Retry SAME key only
                                                        if business effects
                                                        are idempotent
```

No step in this flow ever asks the client to invent a fresh operation identity simply because a response dropped. Re-execution is permitted only with the same request key and safeguarded side effects.

---

## 48. Summary

1. **Losing the connection inside the COMMIT window does not mean the transaction rolled back.** The database may have committed before the ACK reached the client.
2. **Flush, generated IDs, and `PostPersist` are not commit proof.** They can all occur before the transaction is confirmed.
3. **A JPA/JDBC/Spring exception does not always reveal the durable outcome.** Classify errors by transaction phase, driver/database, and concrete evidence.
4. **Represent `OUTCOME_UNKNOWN` honestly** whenever committed/aborted cannot be confirmed.
5. **Stable idempotency keys across retries** are the foundation against duplicate commands.
6. **Database UNIQUE constraints** guard across multiple app instances, concurrent retries, and process restarts.
7. **Persist receipts/business records atomically** to reconcile by operation key in an independent transaction.
8. **Observing a receipt from an authoritative source is positive evidence** when key/digest/atomicity hold; **missing a receipt immediately after an outage does not prove rollback**.
9. **Never verify using a broken EntityManager or connection.** Create a fresh persistence context and transaction.
10. **Read-replica lag and failover topology impact reconciliation.** Understand primary routing, durability, and RPO.
11. **Retry with the same key**, bounded budgets, backoff, and unique-conflict handling; never blindly retry with new keys.
12. **Transactional outboxes and consumer inboxes/idempotency** protect messaging flows from duplicate effects.
13. **External payments and HTTP calls need their own idempotency and reconciliation**; one database transaction cannot be atomic across all external systems.
14. **Spring `@Transactional` commits can fail after the method body returns**, so catch and reconcile at the right boundary without self-invocation.
15. **APIs must communicate uncertainty accurately**, never claiming "failed and not saved" when commit may have happened.
16. **Test the committed-yet-ACK-lost window** along with failover, concurrency, crash, and downstream redelivery scenarios.
17. **Maintain runbooks, metrics, and manual review paths** for operations that cannot be safely confirmed automatically.

The core lesson is: **when you do not know whether COMMIT succeeded, never guess and re-run it as a new operation.** Instead, design your data so each command carries a durable identity, the database prevents duplicate effects, and the application has a trustworthy reconciliation path once connectivity returns. For high-integrity systems like payments, ledgers, inventory, and ordering, this is essential for recovering safely from network failures at the transaction boundary.
