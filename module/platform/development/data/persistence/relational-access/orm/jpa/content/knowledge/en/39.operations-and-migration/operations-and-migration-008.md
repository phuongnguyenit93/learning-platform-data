# Testing Recovery When Database Connections Drop in JPA

An application using **Jakarta Persistence (JPA)** may run smoothly for thousands of requests and then suddenly lose database connectivity due to restarts, network glitches, failovers, firewalls, pools holding stale connections, or a database temporarily refusing new connections. For read operations, the application can return a transient error and retry; for write operations, the problem is far harder: **losing a connection does not always mean the transaction rolled back**.

Consider a stock reservation operation:

```java
@Transactional
public ReservationResult reserve(ReserveCommand command) {
    StockItem item = stockRepository.findForUpdate(
        command.sku()
    );

    item.reserve(command.quantity());

    reservationRepository.save(
        new StockReservation(
            command.requestId(),
            command.sku(),
            command.quantity()
        )
    );

    return new ReservationResult(command.requestId());
}
```

If the database disconnects during `flush()` or right when `COMMIT` is sent, the following questions determine correctness:

- Did the transaction roll back, or did it commit without the application receiving the acknowledgment?
- Are the persistence context and managed entities still trustworthy?
- Will the pooled connection be evicted and replaced?
- Can the caller resend the request without reserving stock twice?
- Do readiness and liveness probes accurately reflect service health?
- Once the DB recovers, does the application open fresh connections automatically or require a restart?
- Do tests genuinely sever the network mid-operation, or merely mock an exception on a repository?

This lesson belongs to **Data Persistence Relational Access ORM JPA**, chapter **Operations and Migration**, under the direct topic **"Testing Recovery When Database Connections Drop"**.

After this lesson, you will be able to:

1. Classify failures by timing: pre-connect, mid-query, mid-transaction, and at commit.
2. Explain why an exception alone does not prove a transaction rolled back.
3. Design lifecycle handling for `EntityManager`, transactions, and connection pools after failures.
4. Distinguish transient connection drops from authentication, SQL syntax, constraint, or deadlock errors.
5. Build bounded retry policies with backoff placed **outside the transaction**.
6. Use **idempotency keys** and reconciliation queries to resolve ambiguous commit outcomes.
7. Test with PostgreSQL Testcontainers, network proxies/fault injection, and Spring Boot or `RESOURCE_LOCAL`.
8. Verify rollback/commit after recovery using a fresh persistence context.
9. Test pool self-recovery, readiness/liveness, timeout budgets, retry storms, and failovers.
10. Measure recovery via metrics, logs, alerts, and operational runbooks.

**Core principle:** *A connection failure breaks the entire unit of work, not a signal to keep reusing the same `EntityManager`. After failure, roll back and clean up per ownership, open a fresh transaction/context when appropriate, and resolve the previous operation's outcome before retrying any potentially duplicative write.*

---

## 1. "Database Connection Dropped" Takes Many Forms

A generic "Cannot connect to database" message obscures the true failure. Causes include:

- Database process stopped or restarted.
- Primary node demoted to standby during failover.
- DNS or routing updates in progress.
- Network connection resets, timeouts, or packet loss.
- Firewalls/network policies blocking new traffic.
- Proxies/load balancers closing idle connections.
- PostgreSQL terminating connections for admin shutdown or maintenance.
- Connection pool exhaustion caused by slow transactions.
- TLS handshake or certificate validation failures.
- Revoked DB account or expired token.
- DB rejecting excess connections.
- Overloaded storage/DB server triggering query timeouts.

**Never lump all of these into "just retry right away."** A wrong password will not fix itself after 100 attempts; an overloaded database can be pushed into a full outage by a retry storm.

### 1.1. Matrix by Failure Point

| Failure Point | Has Connection? | Could Writes Have Run? | Primary Risk |
|---|---|---|---|
| Before acquiring connection | No | No for this attempt | Timeouts, readiness, futile retries |
| During connect/TLS/auth | Not usable | No for this attempt | Credentials, certificates, endpoints |
| During `SELECT` | Yes | Maybe not, or prior writes existed | Invalidated transaction, stale state |
| During `INSERT`/`UPDATE`/`DELETE` | Yes | Possibly partial execution before drop | Rollback, SQL/batch outcome |
| During `flush()` | Yes | Multiple statements may have executed | Broken persistence context |
| Sending/receiving `COMMIT` | Had or just lost | **May have committed** | Ambiguous transaction outcome |
| After confirmed commit | Transaction done | Committed | Reply/event delivery may fail |
| After failover | Old connection usually dead | Depends on prior TX | New primary, DNS, replica lag |

### 1.2. Three Concepts That Must Never Be Equated

```text
Network connectivity
        ≠
Transaction outcome
        ≠
Business operation outcome
```

Opening a fresh connection successfully does not prove the old request rolled back. A repository exception does not prove the database never received SQL. An API returning HTTP 500 does not prove an order was not created.

---

## 2. Layers Involved in Recovery

```text
HTTP client / message consumer
            |
            v
Idempotency / business command
            |
            v
Spring transaction interceptor
or application RESOURCE_LOCAL boundary
            |
            v
EntityManager / persistence context
            |
            v
Hibernate/EclipseLink / JDBC
            |
            v
HikariCP / DataSource / connection pool
            |
            v
JDBC driver / TLS / network proxy
            |
            v
Primary database / replica / storage
```

Responsibilities per layer:

| Layer | What It Should Do |
|---|---|
| API | Deadlines, request IDs, error contracts, idempotency keys |
| Business service | Re-evaluate invariants on retry |
| Transaction manager | Begin/commit/rollback/cleanup |
| `EntityManager` | Track managed state; not thread-safe |
| Pool | Grant/reuse/evict connections; does not decide business idempotency |
| JDBC driver | Transmit SQL/protocol, enforce timeouts, detect connection errors |
| DB | ACID, locks, constraints, commit/rollback |
| Orchestration | Readiness, rollouts, restarts/failovers |
| Monitoring | Record outages, latency, failures/recovery |

Enabling retries simultaneously in the JDBC driver, pool, repository, service, and API gateway can multiply a single request into **nested cascading retries**. Assign a single clear **retry owner**.

---

# Part I — Error and Transaction Semantics

## 3. Connection Loss Before Starting a Transaction

Example:

```java
EntityManager em = emf.createEntityManager();

em.getTransaction().begin();
```

Depending on the provider and pool, physical connections may be acquired immediately on transaction begin or lazily when SQL executes. Thus errors can surface at either:

```java
em.getTransaction().begin();
```

or:

```java
em.find(StockItem.class, "SKU-A");
```

### 3.1. What Can Be Known

If the attempt executed zero SQL writes and caused no external side effects, retrying a **read** or **starting a fresh unit of work** is generally safer, though business conditions and idempotency still require verification.

### 3.2. Never Hold Requests Forever

When the pool cannot supply a connection, requests need bounded deadlines and controlled errors, such as HTTP 503 when the database is an essential dependency.

### 3.3. Readiness May Fail

If the service cannot perform core business work while the DB is down, readiness can transition to unavailable. That does not mean liveness should trigger endless restart loops.

---

## 4. Connection Loss During a Query

Example:

```java
@Transactional(readOnly = true)
public StockDto load(String sku) {
    StockItem item = em.find(StockItem.class, sku);
    return new StockDto(item.getSku(), item.getAvailable());
}
```

If the connection resets while awaiting `SELECT` results:

- The driver may throw `SQLException` with an `08` class SQLSTATE.
- The provider wraps it in `PersistenceException` or a vendor exception.
- Spring may translate it to `DataAccessException`.
- The transaction may be marked rollback-only.
- The broken context/connection must not be reused.

### 4.1. Failed `SELECT`s Can Be Retried Conditionally

A pure read with zero external side effects is usually eligible for retry on truly transient errors. However:

- A new transaction may observe different data per isolation.
- A framework read-only transaction does not prevent application code from issuing external side effects.
- Retries can breach the caller's deadline.
- Heavy queries retried blindly worsen outages.
- Authorization and tenant scoping must still be enforced.

### 4.2. Never Continue Querying Inside a Broken Transaction

Wrong:

```java
try {
    em.createQuery("SELECT ...").getResultList();
} catch (PersistenceException ex) {
    return em.createQuery("SELECT ...").getResultList();
}
```

In many failure modes, the transaction or JDBC session is already invalidated. End the attempt and open a new transaction/context if retry is permitted.

---

## 5. Connection Loss During Flush

```java
em.getTransaction().begin();

StockItem item =
    em.find(StockItem.class, sku);

item.reserve(3);

em.persist(new StockReservation(...));

em.flush(); // Connection lost here.
```

`flush()` sends pending changes to the database; it **does not commit**.

Some SQL statements may have executed on the DB inside the transaction while others did not. Never assume an exception reverts Java entity fields in memory back to their original values.

### 5.1. L1 Cache Is Untrustworthy for Retries After Failure

`StockItem.available` in Java memory may already have been decremented. If the transaction rolls back, the database retains the old quantity while the Java object still holds the mutated value.

### 5.2. Never Try Fixing It with `clear`/`refresh`

```java
em.clear();
em.refresh(item);
```

is not how you reset a failed transaction. `clear()` detaches entities, and `refresh()` attempts SQL over a connection that may no longer be usable.

### 5.3. Safe Approach

```text
Failed flush
    |
    v
Stop current business work
    |
    v
Rollback if possible
    |
    v
Close/discard affected context
    |
    v
Classify error
    |
    v
New transaction/context + reload state
    |
    v
Retry only when policy permits
```

---

## 6. Connection Loss Right Around `COMMIT`

This is the most critical case.

```text
Application                        Database
     |                                |
     |------ COMMIT ----------------->|
     |                                | Commit may succeed
     X       Connection lost          |
     |                                |
     | No ACK received                |
```

At least three observable outcomes exist:

1. The database never received or executed commit, and the transaction rolled back.
2. The database committed, yet the ACK never reached the application.
3. The application lacks enough information to prove either outcome.

**An exception from `commit()` does not prove rollback.** A dropped connection can leave the client unaware that the server committed.

### 6.1. Never Call Rollback and Assume the Transaction Was Undone

If the database already committed, a subsequent `rollback()` cannot undo the committed transaction.

If the connection is completely dead, `rollback()` itself may fail or never reach the server.

### 6.2. Never Retry Writes Blindly

Wrong:

```java
try {
    createReservation(command);
} catch (Exception ex) {
    createReservation(command);
}
```

If the first attempt committed, the second call can deduct stock twice or create two reservations.

### 6.3. Outcomes Must Be Reconciled

A durable business identifier like `requestId`/idempotency key enables checking committed state via a **fresh connection and transaction** after the DB recovers.

While the DB remains unreachable, the outcome stays **unknown**—never flip it to "failed" prematurely.

---

## 7. Lost HTTP Response After DB Commit

This failure mode happens even without a DB outage:

```text
Client POST /reservations
         |
         v
Service commits DB successfully
         |
         X HTTP response lost
         |
         v
Client retries same request
```

Even when the database **never went down**, clients can submit the same business command twice.

Thus idempotency is not solely for DB commit ambiguity; it is an essential contract for write endpoints that are unsafe to repeat.

---

## 8. SQLSTATE and Exception Wrappers

A cause chain may look like:

```text
Spring DataAccessException
    -> Hibernate JDBCConnectionException
        -> SQLException(SQLSTATE 08006)
```

Or surface as:

```text
PersistenceException
    -> SQLTransientConnectionException
```

No single portable exception class represents every dropped connection across all JPA providers and JDBC drivers.

### 8.1. PostgreSQL SQLSTATE Reference

| SQLSTATE | Common Meaning | Action |
|---|---|---|
| Class `08` | Connection exception | Check phase/outcome, evaluate retry |
| `08006` | Connection failure | Replace connection, classify attempt |
| `08001` | SQL client unable to establish connection | Check endpoint/network |
| `57P01` | Admin shutdown | May relate to restart/failover |
| `53300` | Too many connections | Capacity/backpressure |
| `28P01` | Invalid password | Fix credentials/rotation |
| `42501` | Insufficient privilege | Fix grants; do not retry endlessly |
| `40001` | Serialization failure | Bounded retry of **entire transaction** |
| `40P01` | Deadlock detected | Bounded retry of **entire transaction** |
| `23505` | Unique violation | Usually business conflict or idempotency reconciliation |
| `23503` | Foreign-key violation | Data/mapping/transaction ordering |
| `42P01` | Undefined table | Migration/schema mismatch |

These codes **illustrate PostgreSQL** and do not apply identically to MySQL, Oracle, or SQL Server.

### 8.2. SQLSTATE Does Not Reveal Commit Outcomes

`08006` identifies a connection failure; it does not answer "did the transaction commit?" when raised at the commit boundary.

### 8.3. Never Classify Errors Solely by Exception Message

Messages vary by locale, provider, and driver. Prioritize exception types, SQLSTATE, vendor codes, transaction phase, and cause structure.

---

# Part II — Business Model Supporting Safe Retries

## 9. Designing Reservations with an Idempotency Key

Inventory reservation example:

```text
stock_items
+-------+-----------+---------+
| sku   | available | version |
+-------+-----------+---------+
| A-01  |       100 |       4 |
+-------+-----------+---------+

stock_reservations
+------------+-------+----------+
| request_id | sku   | quantity |
+------------+-------+----------+
| req-123    | A-01  |        2 |
+------------+-------+----------+
```

Requirements:

- A `requestId` succeeds at most once.
- Reservation insert and stock decrement occur **in the same DB transaction**.
- If the client resends the same `requestId`, return the matching outcome instead of deducting stock again.
- If the database is unavailable, never claim permanent failure while commit outcome is unknown.

### 9.1. PostgreSQL DDL

```sql
CREATE TABLE stock_items (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_stock_available
        CHECK (available >= 0)
);

CREATE TABLE stock_reservations (
    request_id VARCHAR(100) PRIMARY KEY,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,

    CONSTRAINT fk_reservation_stock
        FOREIGN KEY (sku)
        REFERENCES stock_items(sku),

    CONSTRAINT ck_reserved_quantity
        CHECK (quantity > 0)
);
```

`request_id` is the durable idempotency key. `stock_items.available` and the reservation row update under the same transaction.

### 9.2. Request IDs Must Be Properly Scoped

If multiple tenants share the table, consider a `(tenant_id, request_id)` key or enforce authenticated global uniqueness. Never let one client supply another tenant's key to read unauthorized results.

### 9.3. Never Rely Solely on an In-Memory Set

A `ConcurrentHashMap` on one instance fails to guarantee idempotency across:

- Service restarts.
- Multiple replicas.
- Requests routed to different instances.
- DB commits occurring before HTTP responses send.
- Cache evictions.

Use a durable record with a unique constraint or an equally reliable idempotency store.

---

## 10. JPA Entity `StockItem`

```java
package com.example.recovery;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "stock_items")
public class StockItem {

    @Id
    private String sku;

    @Column(nullable = false)
    private int available;

    @Version
    @Column(nullable = false)
    private long version;

    protected StockItem() {
    }

    public StockItem(String sku, int available) {
        if (sku == null || sku.isBlank() ||
                available < 0) {
            throw new IllegalArgumentException(
                "Invalid stock fixture"
            );
        }

        this.sku = sku;
        this.available = available;
    }

    public String getSku() {
        return sku;
    }

    public int getAvailable() {
        return available;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }

        if (available < quantity) {
            throw new IllegalStateException(
                "Insufficient stock"
            );
        }

        available -= quantity;
    }
}
```

`@Version` detects optimistic conflicts when concurrent transactions update a stock item, provided mapping and transaction flows are configured appropriately.

### 10.1. Never Use Versioning as Connection Recovery

Optimistic locking handles concurrent entity edits, not dropped networks. On connection loss, still terminate the attempt, open a fresh context, and reconcile.

---

## 11. JPA Entity `StockReservation`

```java
package com.example.recovery;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.time.Instant;

@Entity
@Table(name = "stock_reservations")
public class StockReservation {

    @Id
    @Column(name = "request_id", length = 100)
    private String requestId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "sku", nullable = false)
    private StockItem stock;

    @Column(nullable = false)
    private int quantity;

    @Column(
        name = "created_at",
        nullable = false
    )
    private Instant createdAt;

    protected StockReservation() {
    }

    public StockReservation(
            String requestId,
            StockItem stock,
            int quantity,
            Instant createdAt) {

        if (requestId == null || requestId.isBlank()) {
            throw new IllegalArgumentException(
                "requestId required"
            );
        }

        if (stock == null || quantity <= 0 ||
                createdAt == null) {
            throw new IllegalArgumentException(
                "Invalid reservation"
            );
        }

        this.requestId = requestId;
        this.stock = stock;
        this.quantity = quantity;
        this.createdAt = createdAt;
    }

    public String getRequestId() {
        return requestId;
    }

    public String getSku() {
        return stock.getSku();
    }

    public int getQuantity() {
        return quantity;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

### 11.1. Single Transaction Updating Stock and Reservation

```java
em.getTransaction().begin();

StockItem item =
    em.find(StockItem.class, sku);

item.reserve(quantity);

em.persist(
    new StockReservation(
        requestId,
        item,
        quantity,
        clock.instant()
    )
);

em.getTransaction().commit();
```

This represents an atomic database change if commit succeeds. `clock` is an injected `java.time.Clock` allowing deterministic time in tests.

### 11.2. Never Put External Payment Calls Inside the Transaction

If reserving stock accompanies charging a payment gateway, never call the gateway inside an open DB transaction. External side effects do not roll back automatically with the database.

Use workflows/sagas/outboxes with idempotency at each appropriate boundary.

---

## 12. Idempotency and Reconciliation Flow

Illustrative flow:

```text
Receive command(requestId, sku, quantity)
                     |
                     v
             Validate/authenticate
                     |
                     v
           Query existing requestId
                     |
           +---------+-----------+
           |                     |
         Exists                Not found
           |                     |
           v                     v
  Verify same payload      Begin NEW transaction
  Return prior result      Recheck current stock
                             Insert reservation
                             Update stock
                             COMMIT
                                   |
                      +------------+------------+
                      |                         |
                      v                         v
                 Success ACK                Connection lost
                      |                         |
                      v                         v
                 Return result            Outcome UNKNOWN
                                                |
                                                v
                                     Reconnect/read by requestId
                                                |
                                     +----------+---------+
                                     |                    |
                                   Found             Not found
                                     |                    |
                                     v                    v
                                  Verify           Assess authoritative
                                  payload          state/timeouts, retry
                                  return           only per policy
```

### 12.1. Pre-Checks Do Not Replace Unique Constraints

Two concurrent requests with the same `requestId` can both observe "not found" before either `INSERT` commits. The DB primary/unique key is the final guardrail.

### 12.2. Conflict Detection Must Compare Payloads

If `requestId=req-123` was already used for `sku=A, quantity=2`, a new request reusing that key with `quantity=99` must never return success as if they were identical operations.

Store or recompute payload fingerprints/fields to verify retries share identical business intent.

### 12.3. "Not Found" Is Not Always Proof of Rollback

Right after a DB failover or while a prior transaction is still settling on the server, an early query might miss the record. Reading from a lagging replica is likewise insufficient to prove primary did not commit.

Only declare an outcome eligible for retry once reconciliation criteria tailored to your stack are satisfied.

### 12.4. Idempotency Requires a Retention Policy

Purging keys too soon allows late client retries to execute the operation a second time. Size retention/TTL to cover maximum client retry windows and audit requirements.

---

# Part III — `EntityManager` and Transaction Cleanup

## 13. `RESOURCE_LOCAL`: Each Attempt Gets Its Own `EntityManager`

A straightforward pattern:

```java
public final class ReservationUnitOfWork {

    private final EntityManagerFactory emf;
    private final Clock clock;

    public ReservationUnitOfWork(
            EntityManagerFactory emf,
            Clock clock) {
        this.emf = emf;
        this.clock = clock;
    }

    public void reserveOnce(ReserveCommand command) {
        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();

            StockReservation existing =
                em.find(
                    StockReservation.class,
                    command.requestId()
                );

            if (existing != null) {
                verifySameCommand(existing, command);
                em.getTransaction().commit();
                return;
            }

            StockItem item = em.find(
                StockItem.class,
                command.sku()
            );

            if (item == null) {
                throw new IllegalArgumentException(
                    "Unknown sku"
                );
            }

            item.reserve(command.quantity());

            em.persist(new StockReservation(
                command.requestId(),
                item,
                command.quantity(),
                clock.instant()
            ));

            em.flush();
            em.getTransaction().commit();

        } catch (RuntimeException primary) {
            try {
                if (em.getTransaction().isActive()) {
                    em.getTransaction().rollback();
                }
            } catch (RuntimeException rollbackError) {
                primary.addSuppressed(rollbackError);
            }

            throw primary;

        } finally {
            em.close();
        }
    }

    private static void verifySameCommand(
            StockReservation existing,
            ReserveCommand command) {

        if (!existing.getSku().equals(command.sku()) ||
                existing.getQuantity() != command.quantity()) {
            throw new IllegalStateException(
                "Idempotency key reused with different payload"
            );
        }
    }
}
```

Command:

```java
public record ReserveCommand(
    String requestId,
    String sku,
    int quantity
) {
}
```

This is a **skeleton for a single attempt**. It does not yet solve pre-check concurrency races, unknown commit outcomes, or retry orchestration—those belong in outer layers.

### 13.1. Why Close After Failure?

A failed flush/SQL/connection can leave the persistence context holding untrustworthy snapshots or managed state. Rather than reusing `em` on a second attempt, close it and create a fresh one.

### 13.2. Rollback Itself Can Throw Exceptions

If the network dropped, `rollback()` may fail or raise an error. Attaching it via `addSuppressed` preserves the original root exception.

### 13.3. Only Commit Returning Successfully Confirms the Attempt

`flush()` succeeding is not enough. Commit may still fail or leave an unknown outcome.

### 13.4. Closing Does Not Undo a Committed Transaction

`em.close()` releases contexts and resources. It cannot undo data already committed to the DB.

### 13.5. Never Store `EntityManager` in a Singleton

`EntityManager` is not thread-safe. Never share one global EM across requests or cling to a failed EM to "save connection creation."

---

## 14. Spring and JTA: Never Close Container-Managed `EntityManager`s

In Spring:

```java
@PersistenceContext
private EntityManager entityManager;
```

is normally a transaction-aware proxy. `@Transactional` and the transaction manager own the underlying `EntityManager` and connection lifecycle.

### 14.1. Never Close the Proxy in a Catch Block

Wrong:

```java
catch (PersistenceException ex) {
    entityManager.close();
}
```

with a Spring-managed or container-managed `EntityManager`. Let the framework handle rollback/cleanup; retries start via a new transaction boundary.

### 14.2. Spring Default Rollback Policy

Spring normally rolls back on unchecked exceptions escaping a `@Transactional` method. However, if code catches an exception and returns normally, lower layers may still have marked the transaction rollback-only.

Never "swallow" a connection error and keep writing inside the same transaction.

### 14.3. `REQUIRES_NEW` Is Not a Tool to Reset the EM Mid-Catch

It starts a new transaction when invoked properly through a Spring proxy, yet does not solve idempotency or commit ambiguity on its own. Never use self-invocation `this.someRequiresNewMethod()` assuming proxy advice runs.

### 14.4. JTA and Extended Contexts

Container-managed JTA transactions have their own status/rollback semantics. Extended persistence contexts can retain entity state across transactions; define a strategy to discard/reload conversation state on severe errors. Never assume "transaction manager rollback" automatically rewinds Java objects.

---

## 15. Retries Must Sit Outside Failed Transactions

Wrong:

```java
@Transactional
public void reserveWithRetry(ReserveCommand command) {
    for (int i = 0; i < 3; i++) {
        try {
            doJpaWrites(command);
            return;
        } catch (PersistenceException ex) {
            // Still inside the broken transaction!
        }
    }
}
```

If the first attempt marked the transaction rollback-only, subsequent loop iterations fail or raise `UnexpectedRollbackException`.

### 15.1. Proper Structure

```text
Outer retry coordinator (NOT transactional)
         |
         v
Attempt 1: NEW transaction/context
         |
         v
Failure -> rollback/cleanup
         |
         v
Classify + bounded backoff OUTSIDE transaction
         |
         v
Attempt 2: NEW transaction/context
         |
         v
Reload, re-evaluate, commit
```

### 15.2. Never Sleep/Backoff Inside a DB Transaction

Waiting 500 ms inside a transaction holds locks and connections longer, worsening outages.

### 15.3. Single Retry Owner

If the web gateway retries twice, the service thrice, and the DB client four times, one request can trigger 24 attempts. Budget retries across the entire request path.

---

## 16. Retry Classifiers Must Be Narrow

Example:

```java
public enum FailureCategory {
    CONNECTION_UNAVAILABLE,
    TRANSACTION_RETRYABLE,
    COMMIT_OUTCOME_UNKNOWN,
    AUTHENTICATION,
    DATA_CONSTRAINT,
    PROGRAMMING_ERROR,
    BUSINESS_CONFLICT,
    UNKNOWN
}
```

Policy table:

| Category | Auto-Retryable? | Notes |
|---|---|---|
| Connection unavailable before SQL write | Conditionally | New attempt, deadline/backoff |
| Read-only `SELECT` dropped | Usually conditionally | New transaction/context |
| Deadlock/serialization failure | Conditionally | Retry **entire transaction** |
| Connection lost at `COMMIT` | **Never blindly retry write** | Reconciliation/idempotency |
| Invalid credentials | No | Rotation/configuration |
| Schema/mapping error | No | Fix migration/code |
| `UNIQUE` violation | Not generically | Conflict or idempotency lookup |
| `FK`/`NOT NULL`/`CHECK` violation | No | Fix data/invariants |
| Insufficient stock | No | Business result |
| Inherently slow query | Should not repeatedly retry | Query plan/index/capacity |
| Pool exhausted | Conditionally only | Backpressure/capacity |

### 16.1. SQLSTATE Class `08` Alone Is Insufficient

A connection failure prior to any SQL write differs from the same SQLSTATE raised during commit. Classifiers should also track **transaction phase**:

```java
public enum DbPhase {
    ACQUIRE_CONNECTION,
    BEGIN,
    READ,
    WRITE,
    FLUSH,
    COMMIT,
    ROLLBACK
}
```

### 16.2. Never Treat Every `RuntimeException` as Transient

A `NullPointerException` or `IllegalArgumentException` in business logic is not a database outage.

### 16.3. Never Retry Past the Deadline

Once a request expires and the caller disconnected, continuing background writes without explicit workflow ownership produces surprising state.

---

## 17. Retrying with `TransactionTemplate`

Illustrative Spring outline:

```java
@Service
public class ReservationCoordinator {

    private final TransactionTemplate template;
    private final ReservationAttempt attempt;
    private final RetryPolicy retryPolicy;

    public ReservationCoordinator(
            PlatformTransactionManager manager,
            ReservationAttempt attempt,
            RetryPolicy retryPolicy) {

        this.template = new TransactionTemplate(manager);
        this.template.setPropagationBehavior(
            TransactionDefinition.PROPAGATION_REQUIRES_NEW
        );

        this.attempt = attempt;
        this.retryPolicy = retryPolicy;
    }

    public ReservationResult execute(ReserveCommand command) {
        RuntimeException last = null;

        for (int number = 1; number <= 3; number++) {
            try {
                return template.execute(status ->
                    attempt.executeInCurrentTransaction(command)
                );

            } catch (RuntimeException error) {
                if (!retryPolicy.mayRetry(
                        error, number, command)) {
                    throw error;
                }

                last = error;
                retryPolicy.backoff(number);
            }
        }

        throw last;
    }
}
```

`ReservationAttempt`, `ReservationResult`, and `RetryPolicy` are application interfaces/classes you define. This is an **illustrative skeleton**, not an out-of-the-box safe retry implementation for every outage.

### 17.1. Mandatory Production Requirements

`mayRetry` must know the transaction phase and commit outcome. Never retry writes without resolving ambiguity and idempotency.

### 17.2. `TransactionTemplate.execute` Can Fail at Commit

Exceptions can arise **after the callback returns** during transaction commit. Therefore catch around `template.execute(...)`, not only inside `attempt.executeInCurrentTransaction(...)`.

### 17.3. `REQUIRES_NEW` and Outer Transactions

`REQUIRES_NEW` suspends an outer transaction if one exists. When an outer transaction holds a connection while the coordinator opens a second one, pool capacity can exhaust faster. Place coordinators outside all business transactions rather than nesting new transactions.

### 17.4. Backoff Must Be Bounded

Use bounded exponential backoff + jitter—for instance, 100 ms base, growing per attempt up to a cap. Avoid infinite retries or blocking `Thread.sleep()` in async/reactive workloads.

---

# Part IV — Timeouts, Pools, and Connection Recovery

## 18. HikariCP Does Not Provide Idempotency

HikariCP manages the pool of JDBC connections. It detects and evicts dead connections, yet has no idea whether `reserve(requestId)` already executed twice.

### 18.1. Common Parameters

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 12
      connection-timeout: 3000
      validation-timeout: 1000
      max-lifetime: 1800000
```

Values are illustrative. In HikariCP, these duration settings are typically in **milliseconds**. Never copy them blindly as optimal production defaults for every system.

### 18.2. `connection-timeout`

Caps how long callers wait to borrow a connection from the pool. It does not cancel JDBC queries/commits after that many milliseconds.

### 18.3. `validation-timeout`

Caps connection validity checks per pool/driver behavior; it does not impose the same deadline on business queries.

### 18.4. `max-lifetime`

Caps pooled connection lifespans to proactively cycle connections. It **does not** resolve transaction outcome ambiguity and does not guarantee stale connections vanish instantaneously on DB crashes.

### 18.5. Pool Exhaustion Is Not Identical to an Offline Database

Exhausted pools can result from long transactions, connection leaks, or traffic spikes. Retrying every pool timeout 10 times worsens congestion.

---

## 19. JDBC Connect Timeout and Socket Timeout

With PostgreSQL JDBC, a JDBC URL might specify:

```text
jdbc:postgresql://db.example.internal:5432/shop?connectTimeout=3&socketTimeout=10&sslmode=verify-full
```

Per pgJDBC, `connectTimeout` and `socketTimeout` are normally specified in **seconds**. Verify against your exact driver version.

**Never embed passwords in URLs** to prevent leaking them in logs/config dumps.

### 19.1. Socket Timeout Does Not Guarantee Transaction Outcome

If a socket timeout strikes while awaiting a commit ACK, the app loses the response even though the DB committed. Timeouts bound waiting; they do not reveal outcomes.

### 19.2. Query Timeout Is a Separate Layer

```java
query.setHint(
    "jakarta.persistence.query.timeout",
    2_000
);
```

Timeout hints vary in semantics and support across providers and DBs. Query timeouts differ from pool acquisition timeouts and total transaction timeouts.

### 19.3. Multi-Layer Budgets

A request budget might allocate:

```text
HTTP deadline:             8 seconds
Pool acquisition budget:   1 second
Connection setup budget:   2 seconds
Query budget:              3 seconds
Retry/backoff budget:      within remaining deadline
```

This is a design illustration, not a strict guarantee that layer timers sum deterministically across every thread.

### 19.4. Overly Tight Timeouts Cause Self-Inflicted Outages

A query legitimately taking 200 ms at peak under a 100 ms timeout triggers waves of failures and retries. Calibrate using metrics and SLOs.

---

## 20. Readiness and Liveness Must Serve Distinct Purposes

### 20.1. Readiness

Answers: **can the service accept traffic and perform essential work right now?**

If the database is a mandatory dependency, readiness should fail during outages.

### 20.2. Liveness

Answers: **is the process wedged and in need of restart?**

A down database does not mean the JVM is deadlocked. Restarting all replicas continuously triggers pool reconnect storms once the DB returns.

### 20.3. Spring Boot Actuator Example

In Spring Boot with Actuator, health groups/probes expose readiness and liveness on dedicated endpoints. Verify which group includes the DB health indicator for your version and config.

Never automatically mark liveness `DOWN` just because the DB dependency is unavailable.

### 20.4. Resilience Is More Than Returning HTTP 200 on `/health`

An app can report `/health=UP` while every business endpoint throws 500. Test both readiness probes and real business behavior.

---

## 21. Circuit Breakers and Bulkheads

A circuit breaker throttles calls to a failing dependency, curbing resource exhaustion.

```text
CLOSED    -> Allow requests through
OPEN      -> Fail fast while dependency is down
HALF_OPEN -> Allow limited probes to test recovery
```

### 21.1. Circuit Breakers Do Not Resolve Transaction Outcomes

If a commit ACK was lost, an `OPEN` breaker does not mean the preceding transaction rolled back.

### 21.2. Never Use a Circuit Breaker Instead of Timeouts

If each query hangs indefinitely, breakers react only after failures eventually return; enforce proper timeout budgets underneath.

### 21.3. Half-Open Probes Must Be Safe

Probes can be lightweight read-only queries. Never execute a real payment or reservation write just to check whether the DB recovered.

### 21.4. Backpressure Instead of Unbounded Queues

During prolonged DB outages, accepting and queuing millions of HTTP requests in memory is not "resilience." Bound concurrency/queues, return transient errors, or persist commands into a durable queue with designed ownership.

---

# Part V — Fault-Injection Testing

## 22. Unit Tests with Mocks Are Insufficient

A test like:

```java
when(repository.findById(any()))
    .thenThrow(new DataAccessResourceFailureException(
        "DB unavailable"
    ));
```

helps verify error mapping and retry classifiers. However, it **does not prove**:

- The driver detects connection resets.
- The pool evicts invalid connections.
- JPA rolls back/closes cleanly.
- Post-reconnect queries succeed.
- Commit outcomes after drops.
- Recovery from replica failover.
- Real SQLSTATE codes.
- Transaction atomicity.

You need integration tests that actually sever connections via a database/proxy or an isolated chaos environment.

---

## 23. PostgreSQL Testcontainers

Starting PostgreSQL in tests:

```java
@Testcontainers
class DatabaseOutageIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(
            "postgres:16-alpine"
        );

    // Initialize DataSource/EntityManagerFactory
    // using the container's JDBC URL, username, and password.
}
```

Dependencies include Testcontainers PostgreSQL, JUnit Jupiter, PostgreSQL JDBC, and the JPA provider.

### 23.1. Keep Test Environments Separate from Production

Never use production accounts, production networks, or real customer data for fault injection.

### 23.2. Run Real Migrations

When verifying recovery against the current schema, execute Flyway/Liquibase migrations rather than hiding gaps behind `hbm2ddl.auto=create-drop`.

### 23.3. Pin Controlled Versions

Container tags, JDBC drivers, Hibernate/Spring, and server versions should mirror production targets closely. Never extrapolate PostgreSQL failover behavior from in-memory H2.

---

## 24. Why Add a Network Fault Proxy?

Simply calling:

```java
postgres.stop();
```

halts the entire DB server. While useful for testing complete dependency loss, it struggles to reproduce:

- Connection resets mid-query.
- Blackholes hanging requests until timeout.
- One-way packet loss.
- Drops precisely during commit.
- Brief multi-second flaps followed by recovery.
- Packet latency/jitter.
- Existing connections broken while new connections work post-recovery.

A test proxy like **Toxiproxy** sits between the application and PostgreSQL:

```text
JPA application
      |
      v
HikariCP / JDBC
      |
      v
Test-only Toxiproxy
      |
      v
PostgreSQL Testcontainer
```

Tests can inject toxics or sever links without modifying application code.

### 24.1. The Proxy Must Sit on the Real JDBC Path

If tests manipulate Toxiproxy while the `DataSource` still points straight to `postgres.getJdbcUrl()`, fault injection never touches JDBC traffic.

### 24.2. Use a Shared Docker Network Alias

In Testcontainers, attach a shared Docker `Network` so Toxiproxy reaches the PostgreSQL container by network alias and port 5432.

### 24.3. Do Not Assume a Proxy Catches Every Commit Race Deterministically

To test **lost commit ACKs** deterministically, merely cutting the network near commit time is rarely reliable enough. Use failpoints/tools that guarantee the server committed while the ACK was blocked, or test both possible outcomes via a controlled harness.

---

## 25. Illustrative Toxiproxy Setup

With the Testcontainers Toxiproxy module (API varies by version), a typical setup looks like:

```java
Network network = Network.newNetwork();

PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withNetwork(network)
        .withNetworkAliases("postgres");

ToxiproxyContainer toxiproxy =
    new ToxiproxyContainer(
        "ghcr.io/shopify/toxiproxy:2.9.0"
    )
    .withNetwork(network);

postgres.start();
toxiproxy.start();

ToxiproxyContainer.ContainerProxy dbProxy =
    toxiproxy.getProxy(postgres, 5432);
```

Then configure the test `DataSource` using the host/port exposed by **`dbProxy`** instead of the direct JDBC URL. Verify exact class/method names and image tags against your project's Testcontainers/Toxiproxy versions; the code illustrates the wiring pattern.

### 25.1. Keep Credentials Out of Logs

Use isolated credentials provided by the PostgreSQL Testcontainer. Logging the proxy host/port suffices for routing diagnostics; never print passwords.

### 25.2. Cutting Connections

Some Testcontainers Toxiproxy versions offer methods like:

```java
dbProxy.setConnectionCut(true);
```

and:

```java
dbProxy.setConnectionCut(false);
```

to simulate disconnects and recovery. Other versions configure toxics via the Toxiproxy client API.

### 25.3. Tests Must Clean Up After Themselves

Use `try/finally` to restore the proxy so subsequent tests do not inherit an outage:

```java
try {
    dbProxy.setConnectionCut(true);
    // Run assertions while DB is unavailable.
} finally {
    dbProxy.setConnectionCut(false);
}
```

Also close `EntityManagerFactory`, `DataSource`/pool, and the Docker `Network` per test lifecycle.

### 25.4. Cutting the Network Does Not Isolate Exact SQL Phases

A proxy cut disrupts both open and new connections coarsely. To fail at a specific phase, use synchronization/failpoints rather than calling `Thread.sleep()` and claiming the drop hit commit.

---

# Part VI — Suite of Recovery Scenarios

## 26. Test 1: DB Down Before Acquiring a Connection

**Given:** database/proxy is unavailable before the request starts.

**When:** the application calls a repository or acquires an `EntityManager` connection to `SELECT`.

**Then:**

- Request fails within a bounded time.
- Never hangs indefinitely.
- Exception is classified as dependency unavailable.
- No fake success data is returned.
- No business operation is recorded as completed.
- Readiness reflects essential dependency unavailability per policy.
- Liveness does not enter a restart loop merely because the DB is down.
- Logs leak zero credentials.

### 26.1. Test Skeleton

```java
@Test
void returnsUnavailableWhenDatabaseIsDown() {
    faultController.disconnect();

    try {
        assertThrows(
            DataAccessException.class,
            () -> stockRepository.findById("A-01")
        );
    } finally {
        faultController.reconnect();
    }
}
```

This is test-harness pseudocode: `faultController` is a test-only abstraction driving Toxiproxy/DB, and the exact exception class depends on Spring transaction/pool translation. Never embed test-only fault switches in production code.

### 26.2. Avoid Brittle Assertions on One Exact Exception Class

For portability, assert error category and unchanged DB data. For specific Spring/Hibernate/pgJDBC stacks, add assertions on causes/SQLSTATE as needed.

---

## 27. Test 2: Recovery Without Restarting the Service

**Given:** the service is running and database connectivity is severed briefly.

**When:** the proxy reconnects or PostgreSQL finishes restarting.

**Then:**

- The pool supplies fresh connections.
- A **new** transaction/context executes queries successfully.
- Readiness returns to ready.
- No manual repair of broken connection objects is needed.
- No unbounded retry queues accumulate.
- Connection/pool metrics stabilize.

### 27.1. Checking TCP Port Reachability Is Not Enough

A successful TCP handshake does not prove JPA queries run or migrations/schemas/credentials are valid.

### 27.2. Poll with a Deadline

Instead of:

```java
Thread.sleep(1000);
assertTrue(dbHealthy());
```

use Awaitility or bounded polling:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() -> {
        assertTrue(databaseReadSucceeds());
    });
```

`databaseReadSucceeds()` is a test helper opening a **new transaction/context**, running a lightweight query, and cleaning up. Never reuse an `EntityManager` from a failed attempt.

### 27.3. Never Poll Indefinitely

Tests must time out and report real failures if the DB never recovers.

---

## 28. Test 3: Failure While Reading a Result Set

**Given:** a slow query or active streaming result set.

**When:** the connection drops while the driver fetches rows.

**Then:**

- The request does not return partial results as a complete success if the contract demands full results.
- Transaction/context is cleaned up.
- The pool does not hand out the broken connection again.
- New read attempts run only in a new transaction/context.
- Post-recovery queries return accurate committed state.

### 28.1. Requires Deterministic Synchronization

Use test-only DB functions, latches/failpoints, or proxy toxics to stall at a deterministic point.

A `Thread.sleep(100)` on the main thread **does not guarantee** the worker thread's query is at the target phase when cut.

### 28.2. Streaming Queries Demand Extra Care

If JPA streams results chunk-by-chunk, connections stay held longer. Verify stream/result handles clean up and APIs never return HTTP 200 with truncated JSON that clients mistake for complete responses.

### 28.3. Read-Only Does Not Mean Side-Effect-Free Queries

A `SELECT ... FOR UPDATE` acquires locks. If the connection drops, lock release and rollback depend on DB transaction/session state. Never mark every `SELECT` unconditionally retryable.

---

## 29. Test 4: Disconnect After SQL Write, Before Commit

**Given:** a transaction updated `StockItem` and inserted `StockReservation` without sending `COMMIT`.

**When:** the network drops.

**Then:**

- The application catches the error and terminates the attempt.
- The broken `EntityManager` is never reused.
- Post-recovery, inspect committed state from a fresh connection.
- Never infer from the Java `StockItem` object that stock actually decreased.
- Never emit a business success event based on flush.
- If the transaction never committed, the DB rolls it back per session/timeout protocol upon detecting disconnect.

### 29.1. Never Treat `flush()` as a Commit Signal

```java
em.flush();
```

sends SQL, yet a connection outage before commit can roll back the entire transaction.

### 29.2. Server-Side Sessions May Linger Briefly

Under a network **blackhole** where the server does not yet realize the client vanished, the transaction may hold locks until idle/session timeouts fire. Build timeout budgets into tests rather than assuming locks clear in microseconds.

### 29.3. Verify Atomicity

If the DB confirms rollback, both the reservation row and stock decrement must be undone—never accept one committing without the other.

---

## 30. Test 5: Ambiguous Commit Outcome

**Given:** the server may have received and processed `COMMIT`.

**When:** the client drops connection before receiving the response.

**Then:**

- Application workflows mark the outcome `UNKNOWN` rather than falsely reporting `ROLLED_BACK`.
- Writes are not retried blindly.
- Post-recovery, look up the durable idempotency record by `requestId`.
- If found with matching payload: return the prior result.
- If found with different payload: report an idempotency conflict.
- If missing: apply reconciliation/settling rules before permitting a new attempt.
- Zero duplicate stock decrements occur.

### 30.1. Test Both Branches

A thorough suite covers:

```text
Scenario A: Server committed, ACK lost
Scenario B: Server rolled back, connection lost
```

Calling `disconnect()` right before `commit()` may exercise only Scenario B and **never** hit Scenario A.

### 30.2. Achieving Deterministic Coverage

Use test-specific commit failpoints or an adapter simulating "server committed while caller lost the response," paired with real database integration tests verifying idempotency/reconciliation.

Never claim a coarsely timed network cut proves both outcomes.

### 30.3. Testing via Idempotency Key

Once the first transaction genuinely commits, retrying with the same `requestId` must:

- Create no second reservation.
- Deduct no extra stock.
- Return the same logical outcome.
- Trigger no duplicate external side effects.

---

## 31. Test 6: Auth Errors Must Not Retry Forever

**Given:** wrong DB password or revoked role.

**When:** the application needs a new connection.

**Then:**

- Failure is classified as an auth/config issue.
- Zero infinite retries.
- No fallback to weak/default passwords.
- Logs print zero credentials.
- Alerts/health reflect the outage.
- After valid rotation/redeploy, new connections succeed.

### 31.1. Test the Right Error Class

Do not simulate auth failures with `SQLException` `08006`, which is a connection error. On PostgreSQL, invalid passwords produce SQLSTATE `28P01`.

### 31.2. Active Connections May Survive Rotation

Some databases allow existing open sessions to continue while rejecting new connections using the old password. Tests must force creating **new connections** to verify updated credentials.

---

## 32. Test 7: Pool Holding Stale Connections After DB Restart

**Given:** the pool opened connections prior to a DB restart.

**When:** PostgreSQL restarts and the pool borrows an old connection.

**Then:**

- Invalid connections are detected and evicted.
- The pool does not endlessly hand out dead connections.
- New connections are established.
- Business reads recover within the timeout budget.
- Pool active/idle/pending metrics do not stay wedged.

### 32.1. Never Restart the JVM to "Fix the Pool"

A pool-recovery test must keep **the exact same service process and pool instance**. Recreating the `DataSource` on failure skips testing pool self-recovery.

### 32.2. DB Restarts Drop Uncommitted Data

After restart, compare only committed state. Never inspect pre-restart in-memory entities.

### 32.3. Pool Reconnect Storms

When multiple replicas recover together, every pool may open connections simultaneously. Load tests must check DB `max_connections` alongside backoff/pool warm-up.

---

## 33. Test 8: Failover and Read Replica Lag

In primary + replica architectures:

```text
Before failover:
Primary A  ---> Replica B

After failover:
Old A unavailable
New primary B
```

Verify:

- Driver/DNS/proxy routes to the new primary.
- Stale connections are dropped/replaced.
- New writes never hit a read-only replica.
- Previously acknowledged commits are verifiable per HA replication policy.
- Reads never trust a lagging replica to determine write commit outcomes.
- No split-brain; infrastructure enforces fencing/leadership.
- TLS hostname verification succeeds against the new endpoint.

### 33.1. Never Assume Every Failover Has Zero Data Loss

Synchronous vs. asynchronous replication carry distinct data-loss and latency trade-offs. Test against your actual HA setup.

### 33.2. DNS TTL and Connection Pools

DNS updates do not automatically migrate open TCP sockets to new IPs. Pools must open fresh connections; DNS caching and driver behavior shape recovery time.

### 33.3. Replica Lag Complicates Idempotency Lookups

If a write committed on primary before replicating, querying the replica returns "not found." Reconciliation after ambiguous commits must query authoritative sources per topology and consistency contract.

---

## 34. Test 9: Disconnect During Batch Imports

A job importing 10,000 rows might run:

```text
BEGIN
  persist 1..100
  flush
  persist 101..200
  flush
  ...
  COMMIT
```

If the connection drops at record 9,000, prior flushes **were not commits** inside one big transaction.

### 34.1. Testing All-or-Nothing

If the import contract requires one transaction, zero rows from that failed attempt may appear committed after rollback.

### 34.2. Testing Chunked Commits

If every 500 rows commits in its own transaction, earlier chunks are committed. The job needs checkpoints, request/batch IDs, resume policies, duplicate protection, and error reporting.

### 34.3. Never Re-Run Entire Files Without Idempotency

When early chunks already committed, retrying the full file duplicates rows or triggers `UNIQUE` errors. Test checkpoint resumption and verify total row counts.

---

# Part VII — Testing with Spring and JPA

## 35. Controllers Must Not Decide Retries by Parsing Exception Messages

API example:

```java
@PostMapping("/reservations")
public ResponseEntity<?> reserve(
        @RequestBody ReserveCommand command) {

    ReservationResult result =
        coordinator.execute(command);

    return ResponseEntity.ok(result);
}
```

Controllers should rely on service outcomes/error categories. Never write:

```java
if (exception.getMessage().contains("connection")) {
    retry();
}
```

Messages are not a stable error protocol.

### 35.1. API Error Contract When Dependencies Are Down

When the DB is unavailable and requests cannot be processed:

```json
{
  "code": "DATABASE_UNAVAILABLE",
  "message": "Service temporarily unavailable",
  "requestId": "req-123"
}
```

HTTP 503 fits when the service is temporarily unable to process. If retries are permitted, clarify that the client must resend **the same idempotency key**.

### 35.2. Never Claim "Operation Failed" When Outcome Is Unknown

The message should state the outcome is indeterminate and direct the client to query status by request ID once service recovers.

### 35.3. `202 Accepted` Is Not a Default Answer When the DB Is Down

HTTP 202 signifies acceptance for processing. If the server **has not durably persisted the command**, never return 202 as if durable ownership was taken.

---

## 36. Spring `@DataJpaTest` and the Transaction Rollback Trap

A test like:

```java
@DataJpaTest
class RepositoryTest {

    @Autowired
    TestEntityManager em;

    @Test
    void savesStock() {
        em.persistAndFlush(
            new StockItem("SKU-TEST", 10)
        );
    }
}
```

usually runs inside a transaction rolled back by the Spring test framework when the test ends.

### 36.1. Does Not Prove Commit Recovery

`persistAndFlush()` has not committed. Testing outages **at commit** requires real transaction boundaries, not querying inside an outer test transaction.

### 36.2. Tests Must Explicitly Separate Transactions

Use `@SpringBootTest` without an enclosing test transaction, `TransactionTemplate`, or standalone JPA `RESOURCE_LOCAL` test fixtures.

### 36.3. Verify with a Fresh Context

Post-recovery, read using a fresh `EntityManager`/transaction. Never assert from a Java object held inside the failed transaction.

### 36.4. Do Not Mock Only `JpaRepository`

Mocked unit tests validate retry orchestration, yet test nothing about pools, drivers, server disconnects, or real DB commits.

---

## 37. Synchronization in Concurrent Fault Tests

To sever connections mid-query or mid-transaction:

```text
Worker thread:
    BEGIN
    SIGNAL "transaction active"
    WAIT on test gate
    WRITE/COMMIT

Test controller thread:
    WAIT "transaction active"
    CUT network proxy
    RELEASE gate
```

`CountDownLatch` or test-only hooks enforce deterministic ordering.

### 37.1. Latches Can Sit at Application Boundaries

For instance, a test-only hook between entity loading and `flush()`. Testing lost commit ACKs needs deeper driver/network/server-boundary hooks to separate commits reaching the server.

### 37.2. Never Leak Latch Hooks into Production Paths

Place test hooks in test-only adapters/profiles or gate them so external requests can never activate them.

### 37.3. Always Clean Up Faults

If an assertion fails before reconnecting, subsequent tests must never inherit a severed proxy.

---

# Part VIII — Verifying Database State After Recovery

## 38. Reading with a Fresh Connection/Context

A `RESOURCE_LOCAL` helper:

```java
private static <T> T readFresh(
        EntityManagerFactory emf,
        Function<EntityManager, T> action) {

    EntityManager em =
        emf.createEntityManager();

    try {
        return action.apply(em);
    } finally {
        em.close();
    }
}
```

Imports:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import java.util.function.Function;
```

### 38.1. Never Reuse Entities from Failed Transactions

A `StockItem` may still show `available=98` after rollback even though the database still has 100.

### 38.2. Query Persisted Data

Example:

```java
StockReservation reservation =
    readFresh(emf, em ->
        em.find(
            StockReservation.class,
            requestId
        )
    );
```

When verifying stock quantities too, read both inside a suitable transaction against a consistent authoritative source.

### 38.3. Never Confuse Replicas with Primary

Reading from a lagging replica can miss commits already acknowledged on primary.

### 38.4. Never Treat Caches as Evidence

L2 caches, query caches, or application caches can serve stale state. For post-failure reconciliation, bypass/evict/read primary according to your stack and correctness contract.

---

## 39. Assert Atomicity Rather Than "Zero Exceptions"

For a successful reservation:

```text
stock.available = 98
stock_reservations:
    req-123 -> qty 2
```

For a definitively rolled-back attempt:

```text
stock.available = 100
stock_reservations:
    req-123 -> absent
```

Never accept:

```text
stock.available = 98
stock_reservations:
    req-123 -> absent
```

when the contract mandates stock decrement and reservation insert are atomic within one DB transaction.

### 39.1. On Unknown Outcomes

Tests must wait for DB recovery and reconcile; never assert rolled-back or committed solely from a client error.

### 39.2. Verify Same-`requestId` Retries

After a successful commit and a retry with the same ID:

```text
stock.available still = 98
reservation count for req-123 still = 1
```

### 39.3. Avoid Assertions Tied to Java Memory

An `item` object left over from a prior transaction is no substitute for a fresh DB query.

---

# Part IX — Observability, Alerting, and Runbooks

## 40. Metrics to Measure

| Metric | Meaning |
|---|---|
| DB connection acquisition p95/p99 | Whether the pool is bottlenecked |
| Pool active/idle/pending | Capacity and queued callers |
| JDBC connection errors | Driver/network failures |
| SQLSTATE counts | Root-cause classification |
| Transaction commit failures | Failures at the risky boundary |
| Rollback attempt failures | Incomplete cleanup |
| Retry attempts per request | Detecting retry storms |
| Retry success after recovery | Self-healing rate |
| Idempotency hit/conflict counts | Retries/deduplication |
| Unknown outcome count | Commands awaiting reconciliation |
| Readiness unavailable duration | Length of outage |
| Recovery time | From DB restore to successful requests |
| DB connection count | Guarding against reconnect storms |
| DLQ/pending commands | Unprocessed durable backlog |

### 40.1. Never Log Passwords or Full JDBC URLs with Credentials

Troubleshooting outages often tempts teams into verbose logging. Redact sensitive fields before shipping traces/logs centrally.

### 40.2. Include Transaction Phase in Logs

```text
operation=reserveStock
requestId=req-123
attempt=1
dbPhase=COMMIT
errorCategory=CONNECTION_UNAVAILABLE
outcome=UNKNOWN
nextAction=RECONCILE
```

This is purposeful telemetry, unlike:

```text
Database error, retrying...
```

### 40.3. Correlation IDs Do Not Replace Idempotency Keys

Correlation IDs trace a single request execution. Idempotency keys identify **the same business command across retries**. Related, yet distinct.

---

## 41. Runbook When DB Connectivity Drops

An operational runbook sequence:

1. Confirm blast radius: single instance or entire cluster?
2. Check readiness, pool pending counts, and connection acquisition errors.
3. Identify failure phase: acquire, query, flush, or commit.
4. Inspect primary/replica DB, network, DNS, TLS, auth, and `max_connections`.
5. Curb retry storms via backpressure/circuit breakers if needed.
6. Verify failed `EntityManager`s/transactions are cleaned up by the framework.
7. Restore connectivity, secrets, or DB service.
8. Verify new connections and safe business reads/writes.
9. Reconcile unknown-outcome requests via idempotency records.
10. Resume durable work queues/jobs from checkpoints.
11. Monitor backlogs, error rates, lock waits, and pool sizes.
12. Record incident timeline, root cause, recovery time, and preventive actions.

### 41.1. Never "Restart Everything" as the Sole Action

Restarting refreshes pools yet fails to fix:

- Revoked passwords.
- Invalid TLS certificates.
- Migration/schema mismatches.
- DB primary lacking a leader.
- Unreconciled commit outcomes.
- Post-startup retry storms.

### 41.2. Never Delete Idempotency Records to "Clean Up for a Rerun"

Wiping history lets previously committed requests execute a second time. Enforce proper retention and auditing.

---

# Part X — Testing Matrix

## 42. Minimum Scenario Suite

| Scenario | Trigger | What to Prove |
|---|---|---|
| DB down before request | Cut proxy | Bounded timeout fail-fast, no false success |
| DB down mid-`SELECT` | Cut running query | Cleanup, new-context read recovers |
| DB down before flush | Cut pre-flush | Zero partial commits, cleanup |
| DB down post-flush pre-commit | Cut active transaction | Never treat flush as commit |
| Lost `COMMIT` ACK | Controlled failpoint | Reconcile, idempotency, zero duplicates |
| Lost HTTP response post-commit | Drop response | Same `requestId` returns same outcome |
| DB restart | Stop/start container or proxy | Pool supplies fresh connections |
| DB primary failover | HA test environment | Writes route to new primary, DNS/TLS valid |
| Replica lag | Delay replication | Never infer commit from stale reads |
| Invalid password | Revoke/rotate auth | No infinite retries, no secret logs |
| TLS hostname mismatch | Untrusted endpoint | Connection rejected safely |
| Pool exhausted | Hold connections/queries | Backpressure, bounded waits |
| Deadlock/serialization | Concurrent transactions | Retry entire unit of work cleanly |
| Unique conflict | Duplicate `requestId` | Deduplicate/verify payload |
| Batch import outage | Cut between chunks | Atomicity or checkpoint semantics |
| Concurrent retries with same ID | Two callers | Single logical reservation |
| Extended DB outage | Prolonged proxy cut | Zero thread/queue/memory leaks |
| DB returns | Reconnect | Readiness recovers and metrics record it |
| Unknown outcome queue | Reconciliation worker | Pending commands resolved per contract |
| Rollback fails | Lost connection | Original error preserved |

### 42.1. One Test Case Does Not Replace the Matrix

Testing `postgres.stop()` and observing a repository exception does not prove safe recovery from commit ambiguity.

### 42.2. Some Scenarios Require an HA Environment

A single PostgreSQL Testcontainer does not emulate primary elections, replication lag, fencing, or DNS failover. Test those in appropriate integration environments.

---

# Part XI — Common Misconceptions

## 43. "Losing a connection means the transaction definitely rolled back"

False when the ACK drops around commit. Outcome is indeterminate from the client's perspective.

## 44. "`em.isOpen()` returning true means it's safe to keep going"

False. The `EntityManager` may remain open while its transaction/context is broken.

## 45. "`em.clear()` fixes a broken connection"

False. Clearing detaches entities without healing dead DB sessions or rollback-only transactions.

## 46. "Calling `flush()` successfully means data is durably saved"

False. Flush is not commit; uncommitted writes can still roll back.

## 47. "Just retry the exact same SQL statement"

False after a transaction failure. Retries need a fresh unit of work plus re-reading/re-evaluating business state.

## 48. "Putting `@Retryable` on `@Transactional` always starts a new transaction"

Never assume so without verifying proxy/advice ordering, method invocation, and transaction boundaries. Test retry and rollback flows directly.

## 49. "Hikari automatically ensures requests never run twice"

False. Pools manage connections, unaware of business command idempotency.

## 50. "HTTP 500 means the DB didn't commit"

False. Responses can drop post-commit, or commit ACKs can be lost.

## 51. "Not finding the record on a replica proves primary didn't commit"

False. Replicas can lag; reconciliation requires authoritative reads.

## 52. "Raising retry counts always improves reliability"

False. Retry storms prolong database outages. Enforce retry budgets, backoff, and circuit breakers.

## 53. "Every `SQLException` class `08` justifies retrying writes"

False. You must know the transaction phase and commit outcome.

## 54. "Keep retrying authentication failures until they succeed"

False. Credentials may be wrong or revoked; fix configs/rotations instead.

## 55. "Restart the DB, then restart the app and you're done"

Unknown-outcome requests, stale pool metrics, and unreconciled job checkpoints may still remain.

## 56. "Testing with mocked repositories proves failover works"

False. Mocks test neither TCP, JDBC drivers, pools, nor DB state.

## 57. "`Thread.sleep(200)` ensures we hit the commit phase"

False. Scheduling is non-deterministic; use proper synchronization/failpoints.

## 58. "`@DataJpaTest` `persistAndFlush` tested commit"

False. Spring tests roll back by default; use real commit boundaries.

## 59. "An outbox delivering an event twice is an outbox bug"

Outboxes typically provide at-least-once delivery; consumers must deduplicate idempotently by event ID. Never infer end-to-end exactly-once from a single DB transaction.

## 60. "Dropping a connection holding locks releases locks immediately"

Not always. In network blackholes, the server may not notice the dead client until session/transaction timeouts expire.

---

# Part XII — Scenario Exercises with Solutions

## 61. Thirty Scenarios

### Exercise 1. DB unreachable before query

**Solution:** Classify dependency unavailable with a bounded timeout; any retry must open a new transaction/context.

### Exercise 2. `EntityManager` remains open after `SQLException`

**Solution:** `isOpen()` does not prove the transaction/context is safe. Roll back/clean up per ownership and discard the context.

### Exercise 3. An `UPDATE` flushed right before network dropped

**Solution:** Flush is not commit. Post-recovery, use a fresh context to verify DB state; never rely on Java objects from the failed attempt.

### Exercise 4. Network dropped after sending `COMMIT`

**Solution:** Outcome may be unknown. Do not blindly retry writes; reconcile by idempotency key.

### Exercise 5. Client missed HTTP 200 yet DB committed

**Solution:** Client retries with the same `requestId`; server returns the prior outcome without executing a second operation.

### Exercise 6. Duplicate `requestId` with different quantity

**Solution:** Report an idempotency conflict; never treat two different commands as one result.

### Exercise 7. Checking only `exists(requestId)` before `INSERT`

**Solution:** A race condition remains; enforce `PK`/`UNIQUE` in the DB and handle conflicts.

### Exercise 8. Read replica query returns "not found"

**Solution:** Replica may lag. Never conclude the primary commit failed.

### Exercise 9. Connection lost during read-only transaction

**Solution:** May retry in a new context if genuinely side-effect-free, within deadlines/backoff.

### Exercise 10. SQLSTATE `08006` at `COMMIT` phase

**Solution:** Connection failure with unknown commit outcome. Reconcile.

### Exercise 11. SQLSTATE `28P01`

**Solution:** PostgreSQL invalid password; investigate credentials/rotation, do not retry endlessly.

### Exercise 12. SQLSTATE `40001`

**Solution:** Serialization failure; can retry the **entire transaction** in a fresh context if the business operation is safe.

### Exercise 13. SQLSTATE `23505` when retrying `requestId`

**Solution:** The prior record may have committed. Query and compare payloads instead of returning a generic 500.

### Exercise 14. Hikari `connection-timeout=3000`

**Solution:** Caps borrowing a connection at 3 seconds, not SQL query execution time.

### Exercise 15. pgJDBC `connectTimeout=3`

**Solution:** Typically specified in seconds by pgJDBC, unlike Hikari's milliseconds.

### Exercise 16. Socket timeout awaiting commit response

**Solution:** Bounds wait duration without guaranteeing rollback; outcome must be reconciled.

### Exercise 17. DB down, liveness reports `DOWN`, Kubernetes restarts all pods

**Solution:** Triggers a restart storm. Separate readiness from liveness per architectural policy.

### Exercise 18. Circuit breaker `OPEN`

**Solution:** Fails fast on the dependency; does not confirm prior transactions rolled back.

### Exercise 19. Test stops PostgreSQL then restarts the app

**Solution:** Fails to test pool self-recovery. Keep the same process/pool, recover the DB, and verify fresh connections.

### Exercise 20. Toxiproxy cut while `DataSource` still uses direct JDBC URL

**Solution:** Fault injection has zero effect. Route all JDBC traffic through the proxy.

### Exercise 21. Sleeping before cutting "right before commit"

**Solution:** Timing is non-deterministic. Use test-specific latches/failpoints to control phases.

### Exercise 22. Test asserts only `SQLException`

**Solution:** Insufficient. Verify rollback/commit state, cleanup, recovery, retry bounds, and idempotency.

### Exercise 23. Pool hands out stale connection after restart

**Solution:** Test pool validation/eviction/new connection creation and post-recovery success.

### Exercise 24. Worker importing 10,000 rows in chunks

**Solution:** Resume via checkpoints/idempotency rather than retrying the whole file and creating duplicates.

### Exercise 25. App puts retry loop inside `@Transactional`

**Solution:** Continues running inside a rollback-only transaction. Place retries outside transaction boundaries.

### Exercise 26. Spring self-invocation to `REQUIRES_NEW`

**Solution:** Bypasses proxy advice. Use another bean/`TransactionTemplate` and verify transaction boundaries.

### Exercise 27. Avoiding password logs yet logging full JDBC URL containing password

**Solution:** Still leaks secrets. Separate credentials from URLs and redact logs.

### Exercise 28. Failed rollback also throws an exception

**Solution:** Preserve the primary error, attach the suppressed rollback failure, and clean up the context.

### Exercise 29. Prolonged DB outage builds unbounded request queues

**Solution:** Enforce concurrency/queue limits, backpressure, error contracts, or durable work queues with clear ownership.

### Exercise 30. DB recovered while unknown-outcome commands remain

**Solution:** Run reconciliation by `requestId` against the authoritative DB, handle payload mismatches, and update state before retrying.

---

## 62. Recovery Test Design Checklist

### Fault Model

1. Do tests separate errors pre-connect, mid-read/write, flush, and commit?
2. Are connection resets tested separately from read timeouts?
3. Are DB restarts and failovers tested separately?
4. Are authentication/TLS failures tested to ensure no futile retries?
5. Is the fault proxy confirmed to sit on the real JDBC path?
6. Are faults synchronized deterministically instead of using lucky sleeps?
7. Does cleanup/reconnection sit inside `finally`?
8. Are fault tests isolated completely from production?

### Transactions and JPA

9. Are failed application-managed EMs rolled back and closed?
10. With Spring/JTA, does the transaction manager own cleanup?
11. Is reusing managed entity state after rollback avoided?
12. Do retries open fresh transactions/contexts?
13. Are exceptions raised at `commit()` tested?
14. Are `flush` and committed data explicitly distinguished?
15. Is rollback atomicity across multiple tables tested?
16. Is verification read via a fresh connection/EM?

### Retries and Idempotency

17. Is the retry owner unambiguous?
18. Are attempts bounded with backoff, jitter, and deadlines?
19. Are transient, auth, constraint, and business errors classified?
20. Are lost commit ACKs treated as `UNKNOWN`?
21. Are durable idempotency keys/unique constraints enforced?
22. Are payloads compared when `requestId` repeats?
23. Does reconciliation query authoritative sources rather than lagging replicas?
24. Are duplicate external side effects prevented?
25. Do idempotency records have a retention policy?
26. Are concurrent retries with the same key tested?

### Pools and Operations

27. Does Hikari connection acquisition have a finite timeout?
28. Are JDBC connect/socket timeouts in the driver's right units?
29. Is pool replacement of stale connections after DB restart tested?
30. Is service recovery without JVM restart tested?
31. Do readiness and liveness have distinct semantics?
32. Is request concurrency capped when the DB is down?
33. Are reconnect/retry storms prevented?
34. Are recovery time, rollback failures, and unknown outcomes metered?
35. Are runbooks/alerts and reconciliation backlogs established?

### Test Environment

36. Are DB/driver/provider versions aligned?
37. Do schema-fidelity tests run real migrations?
38. Are `@DataJpaTest` auto-rollbacks avoided when testing commits?
39. Are failed-context entity objects avoided in DB assertions?
40. Are success, rollback, and unknown-outcome paths all tested?
41. Are both startup unavailability and runtime disconnects tested?
42. Are stale replicas and failovers tested if using HA?
43. Are test timeouts bounded to avoid hanging CI?
44. Are faults kept strictly test-only without touching production?
45. Are un-simulated failure modes explicitly documented?

---

## 63. Decision Flowchart After a Database Disconnect

```text
                  Database connection failure
                              |
                              v
                      Identify error phase
                              |
        +---------------------+---------------------+
        |                     |                     |
        v                     v                     v
  Before any write       During active TX        Around COMMIT
        |                     |                     |
        v                     v                     v
  Stop attempt          Stop/rollback/close      OUTCOME UNKNOWN
        |                     |                     |
        v                     v                     v
  Retry only with       Do not reuse failed      Reconnect and
  budget/new context    persistence context      reconcile by key
        |                     |                     |
        +----------+----------+                     |
                   |                                |
                   v                                v
          Classify failure                    Committed record?
                   |                         /              \
          +--------+--------+              Yes             Unclear/no
          |                 |                |                  |
          v                 v                v                  v
     Retryable         Not retryable     Verify payload    Follow settlement/
          |                 |            return prior      idempotent retry
          v                 v            outcome           policy
   Bounded backoff     Fix/return error
          |
          v
   NEW transaction/context
   Reload current state
   Re-evaluate business invariants
   Commit and confirm
```

The critical question is not "did we catch the exception?", but **what happened inside the transaction, which data remains trustworthy, and whether re-executing the business command could duplicate side effects**.

---

## 64. Conclusion

Testing recovery from dropped database connections tests **correctness and operations**, not merely whether an app reconnects after an exception.

Key points to remember:

1. **Distinguish outage timing:** pre-connect, mid-query, mid-flush, and at commit carry distinct risks.
2. **Connection drops do not always mean rollback**, especially when commit ACKs go missing.
3. **Never reuse a broken `EntityManager`/persistence context** without safety guarantees; clean up and create a fresh context.
4. **Rollback does not revert Java object fields**; verify persisted state from a fresh context.
5. **`flush()` does not guarantee commit**; failures can strike at commit or leave outcomes ambiguous.
6. **Retries belong outside failed transactions**, backed by classifiers, backoff, jitter, deadlines, and attempt budgets.
7. **Write retries demand idempotency**: durable request keys, unique constraints, payload matching, and reconciliation.
8. **Never use a lagging replica as proof a commit failed**.
9. **Connection pools manage connections only**, not duplicate business operations.
10. **Readiness differs from liveness**; avoid restart/retry storms during transient DB outages.
11. **Testcontainers + Toxiproxy** simulate real faults; mocks test only a thin logic slice.
12. **Testing lost commit ACKs needs an accurate fault model**, not random network cuts followed by guesswork.
13. **Post-recovery, verify with fresh `EntityManager`s and authoritative DBs**, not old L1 objects.
14. **Test both failures and self-recovery**, stale pool connections, failovers, startup outages, timeout budgets, and operational metrics.
15. **True recovery preserves business invariants**: never double-deduct stock, never create duplicate reservations, and never report success on unverified data.

**True resilience is not merely "reconnecting successfully"—it is knowing after a network failure when to stop, when to reconcile, when to retry, and how to resume serving without corrupting data state.**
