# Combining Pessimistic Locking with Business Condition Checks in JPA

In systems using Jakarta Persistence (JPA), an important update operation often consists of multiple steps: **read current state → check a business rule → modify data → commit**. When only one request runs, this sequence looks simple. However, when two transactions process the same object concurrently, both may validate against stale data and make decisions that are no longer valid.

**Pessimistic locking** helps coordinate transactions that may conflict. However, locking is only a **data-access synchronization mechanism**. It does not understand rules like "do not sell beyond inventory," "cancelled orders cannot be shipped," or "do not transfer money when balance is insufficient."

To achieve a correct workflow, you must **combine locking with business condition checks** in the proper sequence:

```text
BEGIN TRANSACTION
        |
        v
Identify the exact record needing protection
        |
        v
Acquire appropriate lock (usually PESSIMISTIC_WRITE)
        |
        v
Read current state under protection
        |
        v
Recheck all business conditions
        |
        +---- Invalid ---------> Do not update, end/roll back
        |
        v
Mutate state within the same transaction
        |
        v
Write related DB records (if any)
        |
        v
COMMIT
        |
        v
Execute post-commit steps per workflow
```

With JPA, for example:

```java
InventoryItem item = entityManager.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);

if (item == null) {
    throw new ItemNotFoundException(itemId);
}

item.reserve(requestedQuantity);
```

What matters is not `PESSIMISTIC_WRITE` alone. The `reserve` method must check the quantity **after the transaction acquires the lock**, and all checking/updating must stay within **the same transaction**. If another transaction processed first, the later request must observe the new state and handle it properly.

This lesson belongs to the **Pessimistic Locking** chapter in the *Data Persistence Relational Access ORM JPA* module. The content focuses on coordinating **pessimistic locks**, **domain validation**, **transaction boundaries**, **database constraints**, **idempotency**, **retries**, and **concurrency testing** to protect real-world business operations.

> **Central principle:** *Lock the right resource first, re-read and evaluate conditions against protected state, and only then modify and commit*. Locking does not replace business checks; business checks outside a lock do not replace locking.

---

## 1. Learning objectives

After this lesson, you will be able to:

1. Accurately describe the **time-of-check to time-of-use (TOCTOU)** problem in read–check–write queries.
2. Explain why acquiring `PESSIMISTIC_WRITE` must be paired with condition checks **inside the transaction**.
3. Write safe JPA services to reserve inventory, transition order states, enforce quotas, and coordinate two accounts.
4. Distinguish **conditions checkable before locking** from **conditions that must be checked after locking**.
5. Design clear **lock scopes** when invariants depend on multiple rows or entity associations.
6. Compare combining locks + validation against `@Version`, atomic conditional UPDATEs, and database constraints.
7. Handle lock timeouts, deadlocks, rollbacks, and retries without bypassing business validation.
8. Explain why a transaction holding a lock does not mean external APIs/emails/payments are also protected.
9. Design idempotency for repeated requests and durable post-commit business states.
10. Test concurrently using two transactions/persistence contexts and inspect final database state.

## 2. Locks and business conditions do two different jobs

Separate two questions:

- **Lock:** *Who has the right to continue accessing/modifying the resource under concurrency right now?*
- **Business condition:** *Given the current state, is this operation allowed to proceed?*

Inventory example:

```text
InventoryItem#42
  availableQuantity = 3
  status = ACTIVE
  version = 11
```

A request wants to reserve 5 products. It can validly acquire the lock; yet it **must not reserve**, because `3 < 5`.

Conversely, a request might check "stock = 10, enough for 5" before locking, yet another transaction bought 7 while it waited. When its turn arrives, the earlier condition **is no longer true**.

### 2.1. Four distinct cases

| Lock acquired? | Current condition valid? | Right action |
|---|---|---|
| Yes | Yes | Perform update inside transaction |
| Yes | No | Business rejection, do not update |
| No, waiting/timed out | Unknown | Handle lock failure; do **not** infer "out of stock" |
| Target row not found | No valid target | Handle missing/out-of-scope per authorization policy |

`PESSIMISTIC_WRITE` **does not automatically validate prices, quantities, statuses, tenants, quotas, or time windows**. That is the responsibility of business code and database constraints.

### 2.2. Locking is not a WHERE condition

Query:

```jpql
select i
from InventoryItem i
where i.id = :id
```

with `setLockMode(PESSIMISTIC_WRITE)` aims to fetch and lock the entity. It does not automatically enforce:

```text
status == ACTIVE
availableQuantity >= requestedQuantity
reservedQuantity + requestedQuantity <= dailyLimit
tenantId == authorizedTenantId
```

If those conditions matter, write them in the WHERE clause, domain methods, or appropriate validation steps.

### 2.3. A valid condition is not guaranteed to stay true if checked outside the lock

A statement:

```java
if (inventory.getAvailableQuantity() >= requestedQuantity) {
    // May no longer hold at write time.
}
```

is only true at the moment of reading. It does not lock the database row or create an atomic contract between read and write.

---

## 3. Race condition: check first, use later

Suppose table `inventory_item` has:

| id | tenant_id | status | available_quantity | reserved_quantity |
|---:|---|---|---:|---:|
| 42 | shop-a | ACTIVE | 7 | 0 |

Two concurrent requests each want to reserve 5 units.

### 3.1. Workflow without concurrency protection

```text
Time           Transaction A                  Transaction B
----------------------------------------------------------------
T1             READ available = 7
T2                                            READ available = 7
T3             7 >= 5 -> valid
T4                                            7 >= 5 -> valid
T5             reserved = 5, available = 2
T6                                            reserved = 5, available = 2
T7             COMMIT
T8                                            COMMIT
----------------------------------------------------------------
Both requests receive "reserved 5".
Final DB records only 5 reserved, not 10.
```

This is a **lost update** or flawed business decision because multiple transactions relied on a stale snapshot. Depending on database/isolation/ORM, actual execution may also raise lock/optimistic conflict errors, yet the core risk remains **uncoordinated checking and usage of data**.

### 3.2. Locked, yet checked before locking: still wrong

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId
);

int quantityBeforeLock = item.getAvailableQuantity();

if (quantityBeforeLock < requestedQuantity) {
    throw new InsufficientStockException();
}

em.lock(item, LockModeType.PESSIMISTIC_WRITE);

// Relies on the old conclusion without re-reading/re-evaluating.
item.reserveWithoutChecking(requestedQuantity);
```

The lock arrives **after** the decision. In the meantime, another transaction may have altered the row. A managed entity can also hold stale state in the persistence context.

If locking after the entity was already loaded, determine whether state needs `refresh` under the lock, and then **re-run business validation**. A cleaner approach for many use cases is fetching the entity with the lock from the beginning.

### 3.3. Correct order: lock first, check after

```text
Transaction A                    Transaction B
------------------------------------------------------
BEGIN                            BEGIN
LOCK Item#42
read available=7                 request LOCK Item#42
                                 wait for A
check 7 >= 5 -> true
reserve(5), available=2
COMMIT, release lock             acquires lock
                                 read available=2
                                 check 2 >= 5 -> false
                                 reject, do not reserve
                                 ROLLBACK/no-op COMMIT
------------------------------------------------------
Only one reservation is accepted.
```

**B must not reuse the check result computed before waiting**. It must decide based on state obtained once permitted to proceed under the lock.

### 3.4. When can checks run before locking?

Conditions **independent of protected mutable data** can be checked early to shorten lock hold time:

- `requestedQuantity > 0`.
- Request format.
- Product SKU syntax.
- Enum type validity.
- Payload size limits.
- Basic identity/role authentication independent of mutable DB state.

However, **recheck after locking** all conditions depending on contended state:

- `availableQuantity >= requestedQuantity`.
- `status == ACTIVE`.
- `order.status == PAID`.
- `account.balance >= amount`.
- `remainingSeats >= requestedSeats`.
- `job.status == READY`.

For permissions depending on mutable state stored in the DB, check whether they also need revalidation under the same concurrency strategy.

## 4. Example data model

We build a simple inventory and reservation model.

### 4.1. InventoryItem entity

```java
package com.example.shop.persistence;

import jakarta.persistence.*;

@Entity
@Table(
    name = "inventory_item",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_inventory_tenant_sku",
            columnNames = {"tenant_id", "sku"}
        )
    }
)
public class InventoryItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "sku", nullable = false)
    private String sku;

    @Enumerated(EnumType.STRING)
    @Column(name = "item_status", nullable = false)
    private ItemStatus status;

    @Column(name = "available_quantity", nullable = false)
    private int availableQuantity;

    @Column(name = "reserved_quantity", nullable = false)
    private int reservedQuantity;

    @Version
    @Column(name = "row_version", nullable = false)
    private Long version;

    protected InventoryItem() {
    }

    public Long getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getSku() {
        return sku;
    }

    public ItemStatus getStatus() {
        return status;
    }

    public int getAvailableQuantity() {
        return availableQuantity;
    }

    public int getReservedQuantity() {
        return reservedQuantity;
    }

    public Long getVersion() {
        return version;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (status != ItemStatus.ACTIVE) {
            throw new ItemNotAvailableException(
                "Item is not active"
            );
        }
        if (availableQuantity < quantity) {
            throw new InsufficientStockException(
                "Not enough inventory"
            );
        }

        availableQuantity -= quantity;
        reservedQuantity += quantity;
    }
}
```

Enum:

```java
public enum ItemStatus {
    ACTIVE,
    SUSPENDED,
    DISCONTINUED
}
```

`ItemNotAvailableException` and `InsufficientStockException` are **project-defined domain exceptions**, not built-in JPA exceptions. Example code can use these runtime exceptions to trigger rollback per transaction configuration.

### 4.2. StockReservation entity

```java
package com.example.shop.persistence;

import jakarta.persistence.*;

@Entity
@Table(
    name = "stock_reservation",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_reservation_tenant_request",
            columnNames = {"tenant_id", "request_key"}
        )
    }
)
public class StockReservation {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(name = "request_key", nullable = false)
    private String requestKey;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "inventory_item_id", nullable = false)
    private InventoryItem item;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Enumerated(EnumType.STRING)
    @Column(name = "reservation_status", nullable = false)
    private ReservationStatus status;

    protected StockReservation() {
    }

    public static StockReservation pending(
            String tenantId,
            String requestKey,
            InventoryItem item,
            int quantity
    ) {
        StockReservation reservation =
            new StockReservation();

        reservation.tenantId = tenantId;
        reservation.requestKey = requestKey;
        reservation.item = item;
        reservation.quantity = quantity;
        reservation.status = ReservationStatus.PENDING;

        return reservation;
    }

    public Long getId() {
        return id;
    }

    public String getRequestKey() {
        return requestKey;
    }
}
```

Enum:

```java
public enum ReservationStatus {
    PENDING,
    CONFIRMED,
    RELEASED,
    EXPIRED
}
```

### 4.3. Illustrative schema

```sql
CREATE TABLE inventory_item (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    sku VARCHAR(128) NOT NULL,
    item_status VARCHAR(24) NOT NULL,
    available_quantity INTEGER NOT NULL,
    reserved_quantity INTEGER NOT NULL,
    row_version BIGINT NOT NULL,
    CONSTRAINT uk_inventory_tenant_sku
      UNIQUE (tenant_id, sku),
    CONSTRAINT ck_available_nonnegative
      CHECK (available_quantity >= 0),
    CONSTRAINT ck_reserved_nonnegative
      CHECK (reserved_quantity >= 0)
);

CREATE TABLE stock_reservation (
    id BIGINT PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    request_key VARCHAR(128) NOT NULL,
    inventory_item_id BIGINT NOT NULL
      REFERENCES inventory_item(id),
    quantity INTEGER NOT NULL,
    reservation_status VARCHAR(24) NOT NULL,
    CONSTRAINT uk_reservation_tenant_request
      UNIQUE (tenant_id, request_key),
    CONSTRAINT ck_reservation_positive
      CHECK (quantity > 0)
);
```

This DDL only illustrates structure and constraints; `BIGINT PRIMARY KEY` is not uniform generator DDL across all databases for `GenerationType.IDENTITY`. Real projects need migrations, identity/sequence strategies, and matching dialects.

### 4.4. Three distinct protection layers in the example

| Layer | Purpose |
|---|---|
| `PESSIMISTIC_WRITE` on `InventoryItem` | Serializes workflows contending on the same record |
| `reserve` domain method | Verifies `ACTIVE`, valid quantity, and sufficient stock |
| Database `CHECK`/`UNIQUE`/`FK` | Blocks invalid data states directly in the DB |

Additionally, unique `requestKey` bounds duplicate reservations per business operation. **No single layer can completely replace all other layers.**

---

## 5. Standard service: lock, validate, update, and persist reservation in the same transaction

Example using Spring for transaction management:

```java
package com.example.shop.application;

import com.example.shop.persistence.*;
import jakarta.persistence.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
public class StockReservationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long reserveStock(
            long itemId,
            String authorizedTenantId,
            int quantity,
            String requestKey
    ) {
        // Validations independent of contended state.
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (requestKey == null || requestKey.isBlank()) {
            throw new IllegalArgumentException(
                "Request key is required"
            );
        }

        // Select exact authorized item and acquire lock.
        List<InventoryItem> matches = em.createQuery(
            """
            select i
            from InventoryItem i
            where i.id = :id
              and i.tenantId = :tenant
            """,
            InventoryItem.class
        )
        .setParameter("id", itemId)
        .setParameter("tenant", authorizedTenantId)
        .setLockMode(LockModeType.PESSIMISTIC_WRITE)
        .getResultList();

        if (matches.isEmpty()) {
            throw new ItemNotFoundException(itemId);
        }

        InventoryItem item = matches.get(0);

        // Validation against current state, under the lock.
        item.reserve(quantity);

        // Persist reservation in the SAME transaction.
        StockReservation reservation =
            StockReservation.pending(
                authorizedTenantId,
                requestKey,
                item,
                quantity
            );

        em.persist(reservation);

        return reservation.getId();
    }
}
```

**Note:** With `GenerationType.IDENTITY`, `reservation`'s ID may not be available at every point if the INSERT has not executed yet. Depending on provider/strategy, `reservation.getId()` may be populated on `persist` or on `flush`. To make the example API more provider-independent, you can return `void`, use a business-generated reservation ID, or read the result after persist/flush per a verified strategy. Do not treat having an ID before commit as proof the INSERT committed.

`@Service` and `@Transactional` belong to Spring, not standard Jakarta Persistence. The method must be invoked across an effective transaction boundary (e.g., Spring proxy) using a transaction manager matched to the `EntityManager`.

### 5.1. What is guaranteed at the DB transaction level?

If only this transaction updates `InventoryItem#42` under these rules:

1. The transaction requests a lock on the item.
2. Once locked, the service checks quantity/status.
3. The service updates available/reserved.
4. The service creates the Reservation.
5. Successful commit persists all DB changes together.

If inserting the reservation violates a unique constraint and the transaction rolls back, the inventory modification in the same transaction must also roll back. This relies on properly configured transactions and error handling so it never commits despite a failure.

### 5.2. Locks do not automatically ensure requestKey idempotency

A request with `requestKey="R-123"` runs twice consecutively:

- The first call reserves 3 and commits.
- The second call also acquires the lock after the first finishes.
- If the code calls `reserve(3)` **before** attempting to INSERT the same `requestKey`, the second call hits a UNIQUE conflict on INSERT and rolls back the entire transaction.

The final database will not double-decrement if rollback works properly, yet the second attempt still causes lock/DB work and the API must distinguish a duplicate operation from a system error. **Do not catch a constraint exception and treat every case as "already succeeded" without comparing request payloads.**

A more mature idempotency design checks `requestKey` early to return the first outcome while **retaining the unique constraint** as a race guard; a separate transaction may be needed to read the stored outcome after a duplicate-key rollback.

### 5.3. Do not leak sensitive data via exceptions

Querying by `authorizedTenantId` only sees items within scope. If the ID belongs to another tenant, do not query outside scope just to return "ID exists but belongs to shop-b," unless permitted by security policy.

### 5.4. What should be validated before vs under the lock?

Before locking:

- `quantity` must be positive.
- `requestKey` is valid.
- Actor has "reserve inventory" permission per identity.
- Request size limits.

Under the lock:

- Item is still `ACTIVE`.
- `availableQuantity` suffices.
- Per-item limits remain valid.
- Business state is not cancelled/frozen.
- Invariants depending on mutable item state.

If authorization depends on **ownership/roles stored in a mutable row**, determine how to also protect that authorization state rather than trusting stale roles.

## 6. Standard sequence for a business transaction

General mental model:

```java
@Transactional
public Outcome execute(Command command) {

    validateCommandShape(command);

    Target target = loadWithPessimisticWriteLock(command.targetId());

    requireAuthorizedScope(target, command.actor());

    validateCurrentBusinessState(target, command);

    applyStateChange(target, command);

    persistDependentRecords(command, target);

    return buildProvisionalOutcome(target);
}
```

These method names are conceptual. An `Outcome` returned from the method body **does not confirm a successful commit** if the framework still performs the commit afterward.

### 6.1. Protect "read → check → write" as one unit

Never:

```text
Transaction A:
    read state
    commit

Transaction B:
    acquire lock
    use conclusion from transaction A
    update
    commit
```

Even though transaction B holds a lock, it decided based on state no longer guaranteed.

### 6.2. Do not split locking and writing into two transactions

```text
Tx 1: SELECT ... FOR UPDATE; COMMIT;
Tx 2: UPDATE afterward
```

The lock from Tx 1 was released before Tx 2 started. When atomicity of a business decision is required, keep **locking, validation, and writes** in the same transaction.

### 6.3. Distinguish errors before and after acquiring the lock

- **Invalid input:** reject before touching the database.
- **Target missing in scope:** no row to operate on.
- **Lock timeout:** unable to secure turn to proceed; usually transient.
- **Business precondition false:** evaluated current state and validly rejected.
- **DB constraint error:** a database invariant was violated; transaction may roll back.
- **Commit error:** entire DB outcome is not confirmed succeeded.

Designing distinct outcomes enables safe retries and clear messaging.

## 7. Must recheck when a transaction has waited for a lock

A realistic timeline:

```text
Database: Order#55 status=PAID

A: BEGIN
A: lock Order#55
A: transition PAID -> CANCELLED
A: COMMIT

B: sent "ship order" request before A committed
B: BEGIN
B: tries to lock Order#55, waits for A
B: granted lock after A commits
B: sees status=CANCELLED
B: MUST NOT transition to SHIPPED
```

Key point: Request B may have arrived while the order was still `PAID` on a screen or in a cache, yet **the authoritative state at execution time is the state inside the transaction after acquiring the lock**.

### 7.1. Do not treat client-sent state as truth

Client sends:

```json
{
  "orderId": 55,
  "currentStatus": "PAID",
  "action": "SHIP"
}
```

`currentStatus` in the payload cannot substitute for `order.getStatus()` checked inside the DB transaction.

Client data can serve as an **expected state/`If-Match` precondition**, yet the server must verify it itself rather than trusting the client for current state.

### 7.2. What if state from the first-level cache may be stale?

Suppose `EntityManager` loaded `Order` before locking. Calling `em.lock(order, PESSIMISTIC_WRITE)` **does not automatically refresh all persistent attributes**. For workflows needing fresh DB observation, consider:

```java
em.refresh(
    order,
    LockModeType.PESSIMISTIC_WRITE
);
```

bearing in mind `refresh` can overwrite unflushed local changes. A cleaner design usually loads the entity for the first time **with the lock** inside a short persistence context/transaction.

### 7.3. Isolation still matters

Even with explicit locks, database snapshots/isolation can affect observable state, deadlocks/serialization failures, and predicate scope. Do not assume every DB returns "latest committed state" identically across all isolation levels. Test on the target database and pick an appropriate transaction strategy.

---

## 8. Business conditions belong in domain methods

Poor pattern:

```java
if (item.getAvailableQuantity() >= quantity) {
    item.setAvailableQuantity(
        item.getAvailableQuantity() - quantity
    );
}
```

If another caller forgets to check, the invariant breaks. Arbitrary direct setter calls can miss `ACTIVE` status checks and negative-quantity guards.

Put rules inside the entity/domain method:

```java
public void reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("Invalid quantity");
    }

    if (status != ItemStatus.ACTIVE) {
        throw new ItemNotAvailableException();
    }

    if (availableQuantity < quantity) {
        throw new InsufficientStockException();
    }

    availableQuantity -= quantity;
    reservedQuantity += quantity;
}
```

Then the service handles **coordinating locks and transactions**, while the domain object enforces **its own state-change rules**.

### 8.1. Why not place locks inside the entity?

Entities generally should not call `EntityManager` or manage transactions directly:

```java
public void reserve(int quantity) {
    em.lock(this, PESSIMISTIC_WRITE); // Avoid.
}
```

Putting persistence infrastructure inside domain entities mixes responsibilities and makes unit tests and lifecycles unpredictable.

Services/repositories acquire locks; entities validate invariants and mutate state.

### 8.2. What if conditions depend on another entity?

If reserving depends on `Customer.creditLimit`, locking `InventoryItem` alone is not enough to guarantee credit limit did not change. The service must coordinate Customer state or the limit resource via its own transaction/locking/atomic strategy.

Domain methods clarify local invariants; **they do not expand lock scope**.

### 8.3. Do not treat validation as always side-effect-free

Some validations read the DB or call external APIs. If validation runs slowly while holding a lock, transactions stretch out. Categorize them:

- Pure validation: safe to run fast before/after locking if state-independent.
- DB-dependent validation: run inside the transaction with clear concurrency scope.
- External validation: keep outside the lock hold window when possible, or design a two-phase workflow with reconciliation if external state can change.

## 9. Can some conditions go directly in the locking query?

Example:

```jpql
select i
from InventoryItem i
where i.id = :id
  and i.tenantId = :tenant
  and i.status = :active
```

with:

```java
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
```

This fetches and locks only an `ACTIVE` item matching the query predicate. It can avoid hydrating ineligible entities, yet introduces an interpretation ambiguity:

- **Empty result**: does the item not exist?
- Belong to another tenant?
- Is it `SUSPENDED`?
- Is it `DISCONTINUED`?
- Did another predicate fail?

If the API must distinguish "not found in scope" from "ineligible," it is often better to query by ID+tenant to acquire the lock, and **then** evaluate status in the domain.

### 9.1. When to put conditions in WHERE?

- Conditions bounding exact query scope and efficiency.
- Tenant/authorization filtering.
- Claiming `READY` tasks via a designed atomic/locking strategy.
- Preconditions where the application accepts the same response on non-match.

### 9.2. When to check in the domain?

- Need to return distinct business errors.
- Multiple interdependent conditions.
- Rules varying by entity state.
- Need domain events/auditing for rejection reasons.
- Need logic preserved across multiple call sites.

### 9.3. Both can be combined

A service can:

1. Use `WHERE tenant + ID` to establish scope.
2. Lock the root.
3. Call the domain method evaluating status, availability, and limits.
4. Persist changes.

This is often the sweet spot balancing clarity, security, and concurrency control.

## 10. Order state machine: lock then validate transition

Suppose:

```text
NEW
 |
 v
PAID -----+--------------+
 |        |              |
 v        v              v
PICKING  CANCELLED     REFUND_PENDING
 |
 v
SHIPPED
```

Only valid transitions are allowed. Two workers may contend on the same `PAID` Order:

- Worker A starts `PICKING`.
- Worker B starts `REFUND_PENDING`.

### 10.1. Entity protects transitions itself

```java
@Entity
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @Version
    private Long version;

    protected SalesOrder() {
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void startPicking() {
        if (status != OrderStatus.PAID) {
            throw new InvalidOrderTransitionException(
                "Only PAID orders may start picking"
            );
        }

        status = OrderStatus.PICKING;
    }

    public void startRefund() {
        if (status != OrderStatus.PAID) {
            throw new InvalidOrderTransitionException(
                "Only PAID orders may start refund"
            );
        }

        status = OrderStatus.REFUND_PENDING;
    }
}
```

`InvalidOrderTransitionException` is a domain exception. Other enum values and Order mappings are simplified to focus on transitions.

### 10.2. Service locks before calling the domain method

```java
@Transactional
public void startPicking(
        long orderId,
        String authorizedTenantId
) {
    SalesOrder order = em.createQuery(
        """
        select o
        from SalesOrder o
        where o.id = :id
          and o.tenantId = :tenant
        """,
        SalesOrder.class
    )
    .setParameter("id", orderId)
    .setParameter("tenant", authorizedTenantId)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .getSingleResult();

    order.startPicking();

    // Can write audit/outbox DB record in the same transaction.
}
```

Once the lock is granted, the domain method checks `status == PAID`. A later worker cannot take the old branch if the earlier transaction committed a different status and transaction/isolation setup is sound.

### 10.3. Writing events inside the transaction

If needing to emit an `OrderPickingStarted` event, a durable option is writing an **outbox row** in the same transaction after a valid transition:

```text
BEGIN
  lock Order
  validate transition
  update Order status
  insert OutboxEvent(ORDER_PICKING_STARTED, orderId)
COMMIT
```

An outbox relay publishes after commit and retries. Do not send messages directly assuming that if the DB rolls back, the message rolls back too.

### 10.4. Simple transitions may use atomic UPDATE

If `PAID → PICKING` only changes one field:

```jpql
update SalesOrder o
set o.status = :picking,
    o.version = o.version + 1
where o.id = :id
  and o.tenantId = :tenant
  and o.status = :paid
```

with a numeric version, this can be cleaner than lock + load + dirty checking. Still, bulk JPQL does not run entity callbacks/domain methods/version management automatically like entity-level updates; handle those explicitly and interpret the affected count carefully.

**The choice depends on business requirements**, not aiming to add as many locks as possible.

## 11. Money transfer: checking balance under locks

Transferring money between two accounts requires:

1. Source and destination exist and are authorized.
2. Both accounts share the same currency or have an explicit conversion rule.
3. Source is `ACTIVE`.
4. Source has sufficient available balance.
5. Atomic debit and credit writes.
6. Ledger for auditing and request ID for deduplication.

### 11.1. Lock both accounts in a consistent order

```java
@Transactional
public void transfer(
        long sourceId,
        long targetId,
        String authorizedTenantId,
        BigDecimal amount,
        String transferKey
) {
    if (amount == null || amount.signum() <= 0) {
        throw new IllegalArgumentException(
            "Amount must be positive"
        );
    }
    if (sourceId == targetId) {
        throw new IllegalArgumentException(
            "Accounts must differ"
        );
    }

    long firstId = Math.min(sourceId, targetId);
    long secondId = Math.max(sourceId, targetId);

    Account first = em.find(
        Account.class,
        firstId,
        LockModeType.PESSIMISTIC_WRITE
    );

    Account second = em.find(
        Account.class,
        secondId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (first == null || second == null) {
        throw new AccountNotFoundException();
    }

    Account source =
        sourceId == firstId ? first : second;

    Account target =
        targetId == firstId ? first : second;

    requireSameAuthorizedTenant(
        source, target, authorizedTenantId
    );

    source.debit(amount);
    target.credit(amount);

    // Insert ledger/transfer record with unique transferKey
    // inside this transaction.
}
```

`Account`, `debit`, `credit`, and exceptions are illustrative domain types; do not use this code as a production banking system without full security controls, ledgering, currency, fees, fraud checks, idempotency, and reconciliation.

### 11.2. Why lock in ascending ID order?

If transaction A locks `Account#10` and waits on `#20`, while B locks `#20` and waits on `#10`, they can deadlock. When all workflows lock in the same order, wait-cycle likelihood drops.

```text
Wrong order:
  A: lock #10 -> wait #20
  B: lock #20 -> wait #10

Right convention:
  A: lock #10 -> lock #20
  B: lock #10 -> lock #20
```

Consistent ordering **reduces** deadlocks; it does not guarantee eliminating every deadlock from triggers, FKs/indexes, or other resources.

### 11.3. Is checking permissions after locking too late?

Preliminary authorization can run against the request before touching the DB. When verifying actual `Account` ownership/status, ensure the state informing the decision cannot shift via a race condition.

In multi-tenant systems, `find(id, lockMode)` may load another tenant's account before checking. If policy forbids accessing out-of-scope entities, use queries with `WHERE tenantId = :authorizedTenantId` for both IDs, keeping a clear lock order and handling non-matches.

### 11.4. Locks do not prevent duplicate transfers

Two commands with the same `transferKey` can run sequentially. Without uniqueness/idempotency, both still transfer funds. Enforce operation IDs and database uniqueness within the business workflow.

### 11.5. Do not call payment gateways while holding locks

An internal transfer between two accounts in the same database can be atomic in one transaction. Calling external banks/payment providers is a different problem: DB locks do not span external systems. Use state machines, idempotency, outbox, sagas, or an appropriate integration strategy.

---

## 12. Quotas and capacity limits: lock the true "source of truth"

Suppose an event only has 100 seats. There are two data models.

### 12.1. Single counter row model

```text
EventCapacity#900:
    availableSeats = 2
```

Service:

```java
@Transactional
public void reserveSeats(
        long eventId,
        int requestedSeats
) {
    EventCapacity capacity = em.find(
        EventCapacity.class,
        eventId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (capacity == null) {
        throw new EventNotFoundException();
    }

    capacity.reserve(requestedSeats);

    // persist TicketReservation(s) in this transaction.
}
```

The domain method checks `requestedSeats > 0` and `availableSeats >= requestedSeats` under the lock.

Because all writers operate on the quota through the same row, locking serializes competing decisions.

### 12.2. Counting across multiple reservation rows

An alternative:

```sql
SELECT COUNT(*)
FROM ticket_reservation
WHERE event_id = 900
  AND status = 'CONFIRMED';
```

followed by INSERT if count < 100. Two transactions can both read `count=99` and both INSERT, even if each locks a **different** reservation row.

Locking an existing row does not automatically prevent **future inserts** or **phantoms** across the entire predicate.

Solutions can include:

- A counter row representing quota that every writer locks/updates.
- Seat-specific unique constraints (one valid reservation per seat).
- Atomic conditional UPDATEs.
- `SERIALIZABLE` isolation and retries.
- An allocation/claim mechanism with explicit invariants.

**When an invariant spans a set of multiple rows, choose the right resource and concurrency control for the entire set.**

### 12.3. Why must business validation also check reservation status?

A seat may be `HELD`, `CONFIRMED`, `CANCELLED`, or `EXPIRED`. The "seats remaining" rule must define which states consume quota and when leases expire. Locks only coordinate access; they do not define that policy.

## 13. When does state expire? Check time under the lock

A reservation expires at `expiresAt`. The service receives a confirm command at 11:59:59, yet waits on the lock until 12:00:02.

If the rule is **only confirm if unexpired at the DB decision moment**, checking when the client sent the request is insufficient.

```java
@Transactional
public void confirm(long reservationId, Instant now) {
    StockReservation reservation = em.find(
        StockReservation.class,
        reservationId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (reservation == null) {
        throw new ReservationNotFoundException();
    }

    reservation.confirmIfNotExpired(now);
}
```

### 13.1. Which clock is the source of truth?

If rules depend on precise timestamps, determine:

- Application clock or database clock?
- Multiple app instances with timezone/clock drift?
- Was `Instant.now()` captured before or after waiting for the lock?
- How much clock skew is acceptable?
- Does the database provide a consistent transaction timestamp?

If evaluating "right after the lock is granted," capture **the appropriate clock time at that point**, not a timestamp recorded before a long lock wait.

### 13.2. Do not hold locks waiting for expiration

Never hold a row lock for 15 minutes "waiting for the customer to pay." Use a durable `RESERVED` status + `expiresAt` and scheduled expiration/reconciliation.

### 13.3. Multiple workers expiring the same reservation

An expiration worker and a user confirm request can contend on the same row. Both must use the same concurrency strategy—checking status and expiry under the lock or atomic predicates—so only valid transitions commit.

## 14. What makes a business condition truly "protected"?

A condition is only well-protected when:

1. All data determining the condition is fully identified.
2. Concurrent writers able to mutate that data coordinate under the chosen strategy.
3. The condition is evaluated at the right point inside the transaction.
4. Writes relying on the condition happen before the transaction finishes.
5. The transaction has a rollback policy on validation/DB failures.
6. No other writer bypasses the strategy via native SQL, batch scripts, or another service.
7. Database constraints enforce invariants expressible in the DB.

### 14.1. Locking one row does not protect variables outside that row

Suppose verifying reward eligibility:

```text
Customer.loyaltyTier = GOLD
Promotion.remainingUses = 1
Order.totalAmount = 300
```

Locking Order without locking Promotion still allows two different Orders to consume the last promotion use simultaneously. You must lock or atomically decrement **`Promotion.remainingUses`** or the quota-guarding resource.

### 14.2. Locking an entity root does not automatically lock children

```text
SalesOrder#55
  ├── OrderLine#1
  ├── OrderLine#2
  └── Shipment#8
```

`PESSIMISTIC_WRITE` on `Order` is not a "recursive graph lock." If domain invariants also rely on Lines/Shipments editable independently by other writers, ensure they participate in the same strategy or use an aggregate guard obeyed by **every writer**.

### 14.3. Local memory is not a database lock

`synchronized` blocks, `ReentrantLock`, or cache locks in one JVM do not coordinate other application instances. When multiple pods/servers share a relational DB, DB transaction locks can be the shared coordination point—though only for state and writers within that DB's scope.

## 15. JPA API: three common ways to acquire locks

### 15.1. Finding by primary key

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
```

Useful when ID is already known; however, in multi-tenant apps needing authorization filtering at SELECT time, use a JPQL entity query instead of bare `find`.

### 15.2. Query with multiple predicates

```java
List<InventoryItem> results = em.createQuery(
    """
    select i
    from InventoryItem i
    where i.id = :id
      and i.tenantId = :tenant
    """,
    InventoryItem.class
)
.setParameter("id", itemId)
.setParameter("tenant", authorizedTenantId)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getResultList();
```

This clarifies target and scope. Query results may be empty; do not equate empty results with "out of stock."

### 15.3. When entity is already managed

```java
em.lock(item, LockModeType.PESSIMISTIC_WRITE);
```

However, **do not assume the entity's Java state was refreshed**. If the entity was loaded before a concurrent update occurred, verify state freshness before making decisions.

### 15.4. Refreshing under a lock

```java
em.refresh(item, LockModeType.PESSIMISTIC_WRITE);
```

Can fit when intentionally reloading state. Warning: `refresh` can discard unflushed local changes. Keep a clear boundary between "loading fresh state to read" and "modifying a managed entity."

### 15.5. Do not treat a lock mode as a replacement for a transaction

Pessimistic lock operations require a valid transaction. Calling them outside an appropriate transaction can throw `TransactionRequiredException` or fail to preserve lock lifetime for the workflow.

## 16. PESSIMISTIC_WRITE, READ, and FORCE_INCREMENT: choosing the right intent

| JPA lock mode | Goal | Fits which business checks? |
|---|---|---|
| `PESSIMISTIC_WRITE` | Acquire a pessimistic lock for a transaction that reads and writes | Inventory reserve, debit, state transitions |
| `PESSIMISTIC_READ` | Request locked read protection per contract | Reading state used as a precondition for another change |
| `PESSIMISTIC_FORCE_INCREMENT` | Acquire pessimistic lock and request version increment | Managing aggregate roots with optimistic version tokens |
| `OPTIMISTIC` | Optimistic version check, no long DB write lock | Verifying stable state when conflicts are rare |
| `OPTIMISTIC_FORCE_INCREMENT` | Version check and requests version increment, not a pessimistic write lock | Advancing root revision without pessimistic write locking |

### 16.1. Why is PESSIMISTIC_WRITE clearest when modifying the same row?

The reserve workflow mutates `InventoryItem` itself, so the intent is read-modify-write. `PESSIMISTIC_WRITE` clearly signals preventing unauthorized concurrent writes.

`PESSIMISTIC_READ` may use shared/read locks depending on DB/provider, so do not assume it has the exact same effect as a write lock. When the transaction updates the row, pick the mode designed for writes.

### 16.2. Should you FORCE_INCREMENT when the entity has @Version?

`PESSIMISTIC_WRITE` does not always force-increment the version if no persistent state changed. `PESSIMISTIC_FORCE_INCREMENT` is used when the workflow needs to **require a version increment** on a versioned entity.

For example, a parent Order must record an optimistic revision bump when a child changes. Still, force-incrementing the root does not automatically lock or version-check every child if other writers ignore aggregate discipline.

### 16.3. Do not use FORCE_INCREMENT to "claim ownership forever"

Version is a concurrency token; another transaction can proceed after the current one commits under the new policy. It does not replace a durable post-commit lease/lock.

## 17. Transaction boundaries are mandatory

A service is only correct when locking, validation, and mutation belong to the same transaction.

Resource-local JPA example:

```java
EntityTransaction tx = em.getTransaction();

tx.begin();
try {
    InventoryItem item = em.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (item == null) {
        throw new ItemNotFoundException(itemId);
    }

    item.reserve(requestedQuantity);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

This is the **resource-local transaction** pattern. With JTA/container-managed `EntityManager` or Spring `@Transactional`, transaction lifecycles are coordinated by the transaction manager; never mix `em.getTransaction()` into a JTA-managed `EntityManager` environment.

### 17.1. Spring self-invocation

With proxy-based Spring transactions, if a `@Transactional` method is called from another method **in the same class** via `this.`, transaction advice may not execute.

```java
public void handle(Command command) {
    this.reserveWithLock(command); // May bypass Spring proxy.
}

@Transactional
public void reserveWithLock(Command command) {
    // ...
}
```

Do not assume an annotation alone guarantees an active transaction. Place transaction boundaries on public service methods invoked through the proxy, or use `TransactionTemplate`/an explicit AOP strategy.

### 17.2. Rollback when domain validation fails

If a domain method throws an unchecked exception and Spring uses default rollback rules, the transaction normally rolls back. For checked exceptions or custom configurations, verify rollback policies.

If a service catches a business error and proceeds to commit, ensure **no mutations occurred before the exception** or reset the transaction properly. Never let half-updated state commit because an exception was swallowed.

### 17.3. Method return is not final commit

A Spring `@Transactional` method can return from its body, after which the interceptor commits. Commit can still fail due to constraints, deadlocks, or connection issues. Callers should consider the operation complete only once the transaction manager reports success.

### 17.4. Flush is not commit

`em.flush()` can detect SQL/constraint/optimistic conflicts early, yet the transaction can still roll back. Never send emails or charge payments immediately after `flush` assuming commit is guaranteed.

---

## 18. Optimizing: which conditions run before, during, and after the transaction?

A request involves multiple conditions:

| Condition | Usually appropriate stage | Why |
|---|---|---|
| `quantity > 0` | Before transaction/lock | Independent of mutable state |
| Valid request key format | Before lock | Avoids taking DB locks for bad input |
| User authentication | Before lock | Identity doesn't require waiting on row locks |
| Item belongs to authorized tenant | In scoped query or under lock | Relies on trustworthy DB/security scope |
| Item `ACTIVE` | After lock | Mutable status |
| Sufficient `availableQuantity` | After lock | Heavily contended value |
| Order not `CANCELLED` | After lock | Mutable state transition |
| Sufficient quota | After lock on quota resource, or atomic predicate | Needs true source of truth |
| Foreign key/uniqueness | Database constraint | Enforced directly on DB writes |
| External payment success | Outside long DB transaction, workflow state | Remote systems cannot join DB row locks |
| Sending notification | Post-commit/outbox relay | Avoids un-rollbackable side effects |

### 18.1. Do not move every check before locking just to shrink lock duration

Shortening lock hold time is good, yet moving a state-dependent validation before locking breaks correctness.

### 18.2. Fail-fast "early" checks are fine if revalidated

For instance, reading a cache showing an item is `DISCONTINUED` can reject early if business policy permits. However, if the cache shows `ACTIVE` and the request proceeds, **real validation** must still run inside the transaction under proper concurrency control.

### 18.3. Authorization may need to be checked twice

If permissions depend on mutable data (such as an Account being `FROZEN`), an authenticated user having a trading role does not guarantee the account permits debiting when the lock is acquired. In that case:

- Authenticate the user first.
- Check basic action permissions.
- Acquire the lock on the right Account.
- Check `FROZEN` status and ownership per DB policy.
- Only then mutate.

---

## 19. Combining locks with @Version: is there a contradiction?

**No.** You can keep `@Version` on an entity and use `PESSIMISTIC_WRITE` for specific use cases.

```java
@Version
@Column(name = "row_version")
private Long version;
```

When a service modifies a managed entity, the provider can still apply versioning on updates. Pessimistic locking serializes access within the current transaction; versioning stays useful for optimistic workflows or detached forms.

### 19.1. Two strategies serving different moments

- **Optimistic locking:** multiple transactions read the same state; conflicts are detected on write/version check.
- **Pessimistic locking:** a transaction requests a lock before deciding/writing; conflicting transactions may wait.

If business logic accepts waiting until commit to detect rare conflicts, `@Version` usually suffices. If retries are costly or multiple DB decisions on one resource must serialize, pessimistic locking can fit.

### 19.2. When clients send expectedVersion, you can still check it under the lock

```java
if (!Objects.equals(
        item.getVersion(),
        request.expectedVersion())) {
    throw new StaleRequestException();
}
```

Under the lock, this distinguishes clients acting on stale state even if stock still suffices.

However, when the use case is **reserve(2) against current stock**, the business contract may permit acting on fresh state without pinning a client version. Do not force clients to send versions where semantics do not fit.

### 19.3. Locks do not replace authorization/idempotency

Versions and locks solve DB concurrency; they neither define who may use an item nor recognize two HTTP requests sharing an idempotency key.

## 20. Atomic UPDATE vs lock + domain validation?

If logic is simple:

```java
if (item.getAvailableQuantity() >= q) {
    item.setAvailableQuantity(item.getAvailableQuantity() - q);
}
```

an atomic conditional UPDATE may be better:

```jpql
update InventoryItem i
set i.availableQuantity = i.availableQuantity - :q,
    i.reservedQuantity = i.reservedQuantity + :q,
    i.version = i.version + 1
where i.id = :id
  and i.tenantId = :tenant
  and i.status = :active
  and i.availableQuantity >= :q
```

Execute in a transaction:

```java
int affected = em.createQuery(
    """
    update InventoryItem i
    set i.availableQuantity = i.availableQuantity - :q,
        i.reservedQuantity = i.reservedQuantity + :q,
        i.version = i.version + 1
    where i.id = :id
      and i.tenantId = :tenant
      and i.status = :active
      and i.availableQuantity >= :q
    """
)
.setParameter("q", quantity)
.setParameter("id", itemId)
.setParameter("tenant", authorizedTenantId)
.setParameter("active", ItemStatus.ACTIVE)
.executeUpdate();
```

With a numeric `@Version`, this statement **explicitly increments** version for bulk DML; JPQL bulk updates do not run entity-level versioning automatically.

### 20.1. Advantages of atomic UPDATE

- Single DML statement performs check + mutation.
- No need to load the entity.
- Database evaluates predicate and updates atomically.
- Less Java-side state.
- Affected-row count indicates outcome.
- Can shorten lock duration compared to multi-SELECT sequences.

### 20.2. Limitations

- Does not invoke the `reserve` domain method.
- Does not trigger per-entity lifecycle callbacks or cascades.
- Can leave managed entities in the persistence context stale.
- `affected == 0` does not pinpoint why: status, tenant, stock, or missing row.
- Quickly grows complex when validating multiple tables and rules.
- Requires manual handling of version increments, outbox, and auditing to stay aligned with entity workflows.

### 20.3. When is lock + domain method better?

- Many business conditions are hard to express in one SQL statement.
- Multiple entities must be updated in the same DB transaction.
- Domain methods are needed to enforce invariants.
- Entity-level callbacks/validations must run.
- State transitions require distinct, specific error responses.
- Each resource has reasonable contention levels.

### 20.4. Do not redundantly use "both"

`SELECT ... FOR UPDATE` immediately followed by an atomic UPDATE repeating all predicates on the same row can be redundant locking. If you need to retain read state for subsequent steps, there is a reason; if executing a single DML, measure and simplify.

## 21. Checking conditions across multiple rows: is locking one row enough?

Suppose the rule:

> Total value of a Customer's pending orders must not exceed their credit limit.

Related data:

```text
Customer#7 creditLimit = 10,000
    |
    +-- Order#101 pending = 5,000
    +-- Order#102 pending = 4,000
```

Two transactions both add a new Order for 1,000. Each reads pending sum = 9,000 and allows it, ending with total = 11,000.

### 21.1. Locking each new Order does not help

Two new Orders are distinct rows, so they do not contend on an existing row. Both can commit.

### 21.2. Using Customer as an aggregate guard

One design is:

1. Every workflow adding/modifying pending orders affecting credit limit must lock `Customer#7`.
2. After locking, read consistent quota/aggregate state per transaction/isolation.
3. Check the credit limit.
4. Write the Order/counter.
5. Commit.

Crucial condition: **all writers must obey the `Customer` guard lock**. An ETL job INSERTing Orders directly without locking Customer can break the invariant.

### 21.3. Counting multiple rows and phantom inserts

If you simply run `SELECT SUM(pending_amount)` after locking Customer, yet another writer skips locking Customer, it can still INSERT into Orders. Locking Customer does not physically block all Order inserts on every DB.

You may need:

- A counter/materialized aggregate on Customer updated atomically.
- `SERIALIZABLE` transactions with retries.
- Properly designed database constraints/triggers.
- Mandatory write paths routed through the aggregate root guard.

### 21.4. Write the sum invariant explicitly

```text
customer.pendingAmount + newOrderAmount <= customer.creditLimit
```

Storing `pendingAmount` on `Customer` and having every writer update it under the Customer lock in the same transaction as Order makes the invariant easier to protect than summing the whole table every time. Still, if counters drift due to bugs/legacy writers, reconciliation is needed.

## 22. "No row exists" is a special case

A request:

```text
If no coupon redemption exists yet for this customer:
    create a new redemption
```

If the lookup query finds nothing, **there is no existing redemption row to lock** in the normal sense.

### 22.1. Row locks do not automatically protect unique INSERTs

Two transactions can both see "none exists" and both INSERT. Usually you should use:

```sql
UNIQUE (tenant_id, customer_id, coupon_id)
```

matching the business uniqueness contract.

### 22.2. What if a total coupon quota is also needed?

Beyond unique redemption per customer, a `remainingUses` quota may require a `CouponCapacity` row to lock or atomically decrement. Thus one workflow may need **two constraints**:

- Unique key blocking one customer from using a coupon twice.
- Counter lock/atomic update blocking exceeding total coupon uses.

### 22.3. Gap/range locks are not portable

Some databases/isolation levels support key-range/gap locks preventing phantom inserts in specific ranges. However, do not assume `PESSIMISTIC_WRITE` on an empty query works identically across PostgreSQL, MySQL, Oracle, and SQL Server. When the invariant is uniqueness, a database `UNIQUE` constraint is far clearer.

## 23. Transaction isolation and checked data

Locking is one part of concurrency control; **isolation level** governs part of what state a transaction can observe.

| Isolation | Things to remember |
|---|---|
| `READ COMMITTED` | Normally each statement sees committed data per DB semantics |
| `REPEATABLE READ` | Preserves stability of certain reads; MVCC/snapshot/locking details differ across DBs |
| `SERIALIZABLE` | Aims for serializable schedule equivalence; can throw serialization failures requiring retries |
| DB-specific modes | Have proprietary behavior; check version-specific documentation |

### 23.1. PESSIMISTIC_WRITE does not replace SERIALIZABLE

Locking one `InventoryItem` row can protect that item's quantity, yet does not automatically protect:

- Total Orders in a day.
- Predicate "no overlapping appointments."
- Aggregate limits across multiple accounts.
- No duplicate SKU inserted.
- Data referenced in another database.

### 23.2. SERIALIZABLE does not mean zero rollbacks

A serializable transaction can be rolled back by the DB when a serialization anomaly is detected. If business rules require, the service must retry the whole transaction **in a fresh context** and re-run validation.

### 23.3. Do not deduce locking semantics from isolation name alone

MySQL/InnoDB, PostgreSQL, and SQL Server differ substantially in snapshots, locking reads, predicates, and phantom protection. For critical invariants, integration tests on the target database are mandatory.

### 23.4. B waiting for A does not ensure all of B's data is fresh

If B already loaded several entities before waiting on a row lock, those other managed instances can still be stale. Identify what state needs refreshing/reloading after locking, or avoid preloading before the critical section.

---

## 24. Locking multiple entities: ordering is part of design

A transaction needs to lock:

- `Order#200`.
- `InventoryItem#42`.
- `Coupon#9`.

Another transaction locks `Coupon` first and `Order` second; a wait cycle can form.

### 24.1. Establish a lock-ordering convention

Example:

```text
Rule A:
  Account: order by account ID ascending.

Rule B:
  Checkout workflow:
    1. Order
    2. Inventory items sorted by (tenant, ID)
    3. Coupon capacity
```

Every related workflow must obey the same order, not just one method.

### 24.2. Locking a list of items in ID order

```java
List<Long> itemIds = requestedLines.stream()
    .map(RequestLine::itemId)
    .distinct()
    .sorted()
    .toList();

for (Long id : itemIds) {
    InventoryItem item = em.find(
        InventoryItem.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (item == null) {
        throw new ItemNotFoundException(id);
    }

    // Do not validate before protecting the full needed state set.
}
```

After acquiring all locks, check all quantities and apply changes. If the same item appears multiple times in the request, **sum quantities per ID** before validating to prevent over-reservation from inconsistent line-by-line checks.

### 24.3. Locking everything upfront can be costly

For a 1,000-item cart, locking 1,000 rows only to discover the last item is out of stock is expensive. Consider:

- Preliminary lock-free validation to reject obvious failures.
- Capping items per cart.
- Conditional atomic batch updates.
- Splitting reservation workflows.
- Reducing hot-item contention.
- Accepting whole-batch rollback if the invariant requires all-or-nothing.

No single strategy fits every volume.

### 24.4. Deadlocks can still occur

FK checks, triggers, indexes, and auxiliary tables can create wait cycles beyond explicit locks. Lock ordering lowers risk; it does not eliminate every deadlock.

## 25. Lock scope on associations: do not lock the whole graph

Suppose:

```text
SalesOrder
  ├── Customer
  ├── Lines
  └── ShippingRequest
```

When calling:

```java
em.lock(
    order,
    LockModeType.PESSIMISTIC_WRITE
);
```

do not assume `Customer`, every `Line`, and `ShippingRequest` are also locked for safe business validation.

### 25.1. JPA characteristics

JPA provides `PessimisticLockScope` and a lock scope hint:

```java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED
);
```

Still, `EXTENDED` is not a recursive mechanism locking the entire object graph. Spec scope primarily covers mappings such as owned join/collection tables; exact behavior depends on provider/database.

### 25.2. When validating dependent relationships

If `Order.ship()` checks that no Lines are cancelled, while another service can edit Lines independently, enforce a convention:

- Lock the `Order` root for any Line change; or
- Lock the required Line rows; or
- Use optimistic versioning/aggregate revisions; or
- Use appropriate database-level constraints/isolation.

**Never write `JOIN FETCH` and think every fetched entity is locked.**

### 25.3. Fetch plan and locking plan are different

`JOIN FETCH` governs which associations load. `PESSIMISTIC_WRITE` governs locking semantics for query/entity roots per JPA/provider. SQL joins and locking interact, yet fetching does not mean "lock every joined row."

## 26. When validation needs COUNT/SUM aggregates

A service checks:

```jpql
select count(r)
from StockReservation r
where r.item.id = :itemId
  and r.status = :pending
```

and decides if count < limit.

Locking `InventoryItem` alone can act as a **guard row** if all reservation-creating writers lock `InventoryItem` first. Yet if another writer skips locking the guard, it can still INSERT.

### 26.1. Do not rely on `setLockMode` on scalar COUNT

A count query returns `Long`, not entity roots for JPA to lock under standard entity locking contracts. Do not treat:

```java
em.createQuery(
    "select count(r) from StockReservation r",
    Long.class
).setLockMode(LockModeType.PESSIMISTIC_WRITE);
```

as a portable way to lock every `r` row while counting.

### 26.2. Pick a resource representing the invariant

For instance, a `ReservationQuota` entity holding `remaining`. All quota-consuming operations update the same row under locking/atomic DML. That model provides a much clearer synchronization point.

### 26.3. When no guard row is feasible

`SERIALIZABLE` isolation, DB exclusion constraints, per-slot uniqueness, or domain-specific designs may fit better. Design from the invariant, not from JPA syntax.

## 27. Locks and duplicate requests: idempotency is required

Suppose a client sends `reserve(2)` with `requestKey=ABC`; the server succeeds, yet the HTTP response is lost. The client retries.

Without idempotency:

```text
Request ABC #1:
  lock Item
  reserve(2)
  commit

Request ABC #2:
  lock Item
  reserve(2) again
  commit
```

Both requests run sequentially—**locking worked properly**—yet the workflow still reserved four units instead of two.

### 27.1. Unique request key

A table having:

```sql
UNIQUE (tenant_id, request_key)
```

enforces uniqueness in the database.

### 27.2. Sample idempotency flow

```text
Receive requestKey
      |
      v
Check if outcome exists for this key in authorized tenant?
   /             \
 Yes              No
 |                  |
 v                  v
Return stored     Begin transaction
outcome             |
                    v
               Lock item/quota
                    |
                    v
               Validate state
                    |
                    v
               Update + INSERT record with UNIQUE key
                    |
                    v
                  Commit
```

If two requests with the same key arrive simultaneously, both may see "not found" in the first step. `UNIQUE` constraints and transaction handling must handle the race. After a duplicate-key error, read the stored outcome in a new transaction (once rollback finishes) and verify payload/tenant match before returning the idempotent result.

### 27.3. Do not treat every duplicate key as a valid retry

If the same `requestKey` carries a different item/quantity, that may be a business conflict or abuse. Store an appropriate payload fingerprint/metadata and reject key reuse with altered content.

### 27.4. Locks do not make remote payments exactly once

Payment providers do not join DB row locks, so you need idempotency keys on payment APIs or separate reconciliation workflows.

## 28. Locks and external side effects: do not hold transactions too long

Avoid:

```java
@Transactional
public void payAndReserve(...) {
    InventoryItem item = lockItem(...);

    paymentGateway.charge(...); // Slow HTTP, doesn't roll back with DB.

    item.reserve(...);

    emailClient.send(...);      // Email doesn't roll back either.
}
```

Problems:

- Database row locks and connections are held across network waits.
- Payment may succeed while the DB transaction rolls back.
- Emails may be sent while the reservation fails to commit.
- Retrying the transaction can double-charge without idempotency.
- Lock contention and deadlocks/timeouts surge.

### 28.1. Split workflows into short transactions

One approach:

```text
Transaction 1:
  lock item/quota
  validate
  create PENDING reservation
  decrement available / increment reserved
  insert outbox event
  COMMIT

Outside transaction:
  process payment via idempotent API

Transaction 2:
  lock related reservation/order
  check payment outcome & current status
  CONFIRM or RELEASE/CANCEL
  COMMIT
```

Steps may need sagas/compensation, expiration, reconciliation, and idempotency. This design has more states, yet properly reflects the boundary between database transactions and external services.

### 28.2. "Just use after-commit" is not enough for every use case

An after-commit callback prevents sending before DB commit, yet if the process crashes between commit and callback, the notification can be lost. For durable delivery, transactional outbox + relay/retry is usually better.

### 28.3. Write outbox events after validation in the same transaction

Do not emit an `OrderShipped` outbox event if state-transition validation fails. Events must reflect **the exact changes about to commit**, and still require consumer idempotency.

---

## 29. Lock duration, connection pools, and contention

The longer a transaction holds a lock, the more other transactions needing that resource must wait.

```text
Thread A: lock Item#42 --- validate --- update --- external call --- commit
Thread B:                  wait Item#42 -----------------------> ...
Thread C:                  wait Item#42 -----------------------> ...
```

If an external call takes seconds, one hot item can back up many requests.

### 29.1. Shorten the critical section

- Validate request shape/identity beforehand.
- Precompute parts independent of mutable DB state.
- Never make network calls while holding locks.
- Do not serialize huge responses inside the transaction.
- Never call `Thread.sleep` inside a transaction to "handle races."
- Do not lock too many rows.
- Update and commit as soon as essential DB work finishes.

### 29.2. Key metrics

| Metric | Question |
|---|---|
| Lock wait p95/p99 | How long are requests waiting for locks? |
| Transaction duration | How long does the critical section stay open? |
| Deadlock count | Are there resource wait cycles? |
| Lock timeout rate | How many requests fail to acquire locks? |
| DB connection pool wait | How are threads occupying/waiting on connections? |
| Business rejection count | How many requests are rejected for genuinely invalid state? |
| Retry count | Is there a retry storm? |
| Successful reservations/sec | Is useful throughput rising? |
| Hot item IDs | Is one resource overly contended? |
| SQL rows examined | Are lock-lookup queries scanning broadly? |

### 29.3. Do not count only SQL statements

A workflow with one `SELECT FOR UPDATE` and one `UPDATE` can stall for seconds waiting on locks. Low SQL counts do not prove good performance.

## 30. Indexes: find the exact row before locking

Query:

```jpql
select i
from InventoryItem i
where i.tenantId = :tenant
  and i.sku = :sku
```

needs a suitable index on the business key. If the DB must scan many rows to locate the target, cost and lock footprint can grow depending on engine/isolation.

The sample schema has:

```sql
UNIQUE (tenant_id, sku)
```

which both enforces uniqueness and provides an efficient access path for tenant+SKU queries.

However:

- Indexes carry write-maintenance overhead.
- Composite index column order/selectivity matters.
- Query plans depend on statistics and DB optimizers.
- Indexes do not guarantee physical lock scope is strictly one row across all databases/isolations.

Inspect execution plans and lock diagnostics in your target environment.

## 31. Lock timeout: failing to acquire the lock means business rules could not be evaluated

Example adding the hint:

```java
TypedQuery<InventoryItem> q = em.createQuery(
    """
    select i
    from InventoryItem i
    where i.id = :id
      and i.tenantId = :tenant
    """,
    InventoryItem.class
);

q.setParameter("id", itemId);
q.setParameter("tenant", authorizedTenantId);
q.setLockMode(LockModeType.PESSIMISTIC_WRITE);
q.setHint("jakarta.persistence.lock.timeout", 1000);

InventoryItem item = q.getSingleResult();
```

The value typically expresses lock wait time in milliseconds. **Hint support depends on database/provider/dialect**; it is not an exact 1,000 ms SLA guarantee across all stacks.

### 31.1. Timeout differs from "out of stock"

If the lock could not be acquired:

- No state was successfully verified under the lock.
- You cannot conclude stock is empty.
- You cannot treat the request as reserved.
- You can return a temporary/retryable error per API contract.

If `availableQuantity` is insufficient after acquiring the lock, that is a completely different **business rejection**.

### 31.2. PessimisticLockException and LockTimeoutException

JPA provides:

```java
jakarta.persistence.PessimisticLockException
jakarta.persistence.LockTimeoutException
```

Under the JPA contract:

- `PessimisticLockException` typically indicates a lock failure leading to transaction-level rollback.
- `LockTimeoutException` describes a lock failure rolling back only the statement rather than automatically rolling back the whole transaction.

In real environments, database/provider/Spring exception translation and transaction status may add wrappers; inspect root causes and rollback state rather than catching one class and continuing blindly.

### 31.3. Do not fall back to unlocked access

Wrong:

```java
try {
    return findWithLock(id);
} catch (RuntimeException ex) {
    return em.find(InventoryItem.class, id);
}
```

If locking is required to protect the business invariant, dropping the lock on timeout removes protection. Roll back, retry, queue, or return a temporary error per policy.

## 32. Deadlocks and lock ordering

Two transfers:

```text
A holds Account#1, wants Account#2
B holds Account#2, wants Account#1
```

cause a deadlock. When detected by the database, one transaction is typically picked as victim and rolled back. The application must anticipate this.

### 32.1. Lock ordering reduces deadlocks

Choose a consistent order:

```java
long firstId = Math.min(accountA, accountB);
long secondId = Math.max(accountA, accountB);
```

and always lock in that order.

### 32.2. Not all deadlocks can be avoided by ordering alone

Indexes, foreign keys, triggers, background jobs, and other transactions can create unpredictable lock orders. Hence logs, metrics, retry policies, and testing on a real database are required.

### 32.3. When retrying, re-run validation

After a deadlock/lock timeout, never continue the failed transaction. For valid retries:

1. Roll back the current attempt.
2. Start a new transaction/persistence context.
3. Re-acquire locks.
4. Read current state.
5. **Re-check** all business conditions.
6. Mutate and commit if still valid.

Never replay a balance/quantity snapshot computed before the failure.

## 33. Retry policy: do not retry all errors the same way

| Outcome | Retry? | What to do before retrying |
|---|---|---|
| Temporary lock timeout | Possibly, bounded | New transaction, backoff/jitter, reload/revalidate |
| Deadlock victim | Usually yes, bounded | Roll back, new transaction |
| Serialization failure | Yes | Re-run entire unit of work |
| Optimistic conflict | Domain-dependent | Reload state, re-evaluate |
| Insufficient inventory | Do not auto-retry infinitely | Wait for restock/event or return business rejection |
| Order already `CANCELLED` | Usually no | Return transition conflict |
| Duplicate idempotency key | Do not execute twice | Read stored outcome, verify payload |
| `UNIQUE`/`FK` violation | Not by default | Classify constraint/business error |
| SQL syntax/config error | No | Fix code/config |
| Payment provider timeout | Unknown outcome | Reconciliation/idempotency, never double-charge |

### 33.1. Retry coordinator outside @Transactional

A Spring structure:

```text
API Controller
     |
     v
ReservationCoordinator (manages retry attempts)
     |
     v
ReservationAttemptService.reserveOnce(...)
     |   @Transactional
     v
Lock -> revalidate -> mutate -> commit
```

Each attempt must have a fresh transaction. With Spring proxies, avoid placing `@Transactional` on a method called internally via `this.` where the annotation won't apply.

### 33.2. Backoff does not replace correctness

Retrying after 200 ms must still **re-read** state. Waiting longer does not automatically guarantee the request is permitted to proceed.

### 33.3. Cap retries to prevent load catastrophes

Many workers contending on a hot item can trigger a retry storm. Set max attempts, jitter, or queues per strategy. Measure useful throughput, not just retry counts.

## 34. Common pitfall: waiting long for a lock and using stale request state

Suppose a client sends:

```json
{
  "orderId": 55,
  "expectedStatus": "PAID",
  "action": "SHIP"
}
```

By the time the service acquires the lock, Order may already be `REFUND_PENDING`. Business validation must rely on **the current Order**, not just `expectedStatus` from the client.

One check:

```java
if (order.getStatus() != OrderStatus.PAID) {
    throw new InvalidOrderTransitionException(
        "Order is no longer PAID"
    );
}
```

If the API supports optimistic preconditions, you can also check expected status/version under the lock, yet client values are **preconditions**, never the source of truth.

## 35. Common pitfall: locking after already calling an external callback

Wrong:

```java
if (inventoryLooksAvailable()) {
    paymentClient.charge();
    lockInventory();
    reserve();
}
```

If insufficient stock is discovered after charging, refunds/compensation are needed.

Locking before charging also creates problems by holding a DB transaction over network I/O. Use a two-phase workflow:

- Reserve inventory in a short transaction.
- Commit pending reservation.
- Call idempotent payment outside the lock.
- Confirm/release reservation in a new transaction.
- Handle timeouts/reconciliation.

Do not try to solve everything inside one DB transaction.

## 36. Common pitfall: entity already in the persistence context

Suppose:

```java
InventoryItem item = em.find(InventoryItem.class, id);

// Some time later:
em.lock(item, LockModeType.PESSIMISTIC_WRITE);

item.reserve(q);
```

Acquiring a lock does not automatically reload managed Java state. If another transaction modified the row in between, validation can read a stale snapshot. You must either:

- Load with the lock initially, or
- Refresh under the lock when appropriate, or
- Use a fresh context/transaction with clear isolation.

Caution: `em.refresh` can overwrite local unflushed changes, and `em.clear` detaches all managed entities.

## 37. Common pitfall: locking only one resource in a multi-resource invariant

Example:

```text
Order#55: status=PAID
InventoryItem#42: available=1
ShippingCapacity#7: remaining=1
```

Two different Orders may both want to reserve `ShippingCapacity#7`. Locking separate Orders does not serialize quota contention.

Proper design identifies participating resources:

```text
Order
  + Inventory
  + ShippingCapacity
```

You may need locks/atomic updates on each resource within the same transaction and in an order standardized across workflows.

### 37.1. Do not lock the whole graph blindly

Locking every association simply because ORM links exist creates contention and poor performance. Protect states that **genuinely affect the invariant**, not all data reachable in the object graph.

## 38. Common pitfall: checking "empty" then INSERTing

Example:

```java
boolean noBooking = checkNoBookingForSlot(slot);

if (noBooking) {
    insertBooking(slot);
}
```

If two transactions both see empty, both can INSERT. Locking an existing Booking row does not protect a slot with no Booking yet.

Possible solutions:

- `UNIQUE (slot_id)` if a slot allows only one valid booking.
- Atomic claim on the `Slot` row.
- Exclusion constraints for time ranges (DB-specific).
- `SERIALIZABLE` isolation with retries.
- An existing guard row obeyed by all writers.

**Do not use pessimistic locking as a universal substitute for uniqueness.**

## 39. Common pitfall: testing only the happy path

A unit test calling the service with one EntityManager and one request:

```java
service.reserve(42, 2);
assertEquals(8, loadAvailable(42));
```

tests inventory subtraction logic, yet **does not test concurrency**.

You must test two real transactions contending on the same row, final data state, and failure modes.

---

## 40. Concurrency testing: designing a two-transaction scenario

### 40.1. Fixture

```text
Item#42
  tenant = shop-a
  status = ACTIVE
  available = 5
  reserved = 0
```

Two requests both want to `reserve(4)`.

Expected valid outcomes:

- One request succeeds.
- The other sees `available=1` and is rejected for insufficient stock.
- Final `available` = 1.
- Final `reserved` = 4.
- Only one `StockReservation` commits across the two competing business operations.
- Never two "reservation succeeded" notifications.

### 40.2. Use two independent EntityManagers

```java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();
```

Never share the same `EntityManager` concurrently across threads; it has no thread-safety contract for that usage.

### 40.3. Coordinating transactions A and B

```text
Thread A                              Thread B
-----------------------------------------------------------------
begin txA
find Item#42 PESSIMISTIC_WRITE
signal A_HAS_LOCK

                                      begin txB
                                      try find Item#42
                                      PESSIMISTIC_WRITE
                                      wait for A (or timeout)

A reserve(4)
commit txA

                                      after A commits:
                                      B granted lock
                                      B sees available=1
                                      B reserve(4) -> reject
                                      rollback/no state change
-----------------------------------------------------------------
Open emC to verify available=1, reserved=4
```

### 40.4. Example test skeleton with latches

```java
CountDownLatch aHasLock = new CountDownLatch(1);
CountDownLatch releaseA = new CountDownLatch(1);
CountDownLatch bAboutToLock = new CountDownLatch(1);

ExecutorService pool = Executors.newFixedThreadPool(2);

Future<?> aFuture = pool.submit(() -> {
    try (EntityManager a = emf.createEntityManager()) {
        EntityTransaction tx = a.getTransaction();
        tx.begin();
        try {
            InventoryItem item = a.find(
                InventoryItem.class,
                42L,
                LockModeType.PESSIMISTIC_WRITE
            );
            aHasLock.countDown();

            if (!releaseA.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Test synchronization timeout"
                );
            }

            item.reserve(4);
            tx.commit();
        } catch (Exception e) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw new RuntimeException(e);
        }
    }
});

Future<?> bFuture = pool.submit(() -> {
    try (EntityManager b = emf.createEntityManager()) {
        if (!aHasLock.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "A never acquired lock"
            );
        }

        EntityTransaction tx = b.getTransaction();
        tx.begin();
        try {
            bAboutToLock.countDown();

            InventoryItem item = b.find(
                InventoryItem.class,
                42L,
                LockModeType.PESSIMISTIC_WRITE
            );

            // If A committed, B must evaluate the fresh state.
            item.reserve(4);

            tx.commit();
        } catch (InsufficientStockException expected) {
            if (tx.isActive()) {
                tx.rollback();
            }
        } catch (Exception e) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw new RuntimeException(e);
        }
    }
});

try {
    if (!bAboutToLock.await(10, TimeUnit.SECONDS)) {
        throw new IllegalStateException(
            "B did not start lock attempt"
        );
    }

    // Do not take bAboutToLock as proof B is already blocked
    // by the database: it only signals B is about to call find().
    // Rigorous tests need real DB wait instrumentation/timeouts.
} finally {
    releaseA.countDown();
}

aFuture.get(15, TimeUnit.SECONDS);
bFuture.get(15, TimeUnit.SECONDS);
pool.shutdown();
```

This illustrative code needs `java.util.concurrent.*` imports, JUnit/`EntityManagerFactory` setup, domain exceptions, and a transaction provider. The purpose of the skeleton is demonstrating **two contexts, two transactions, and coordination checkpoints**. It does **not** by itself prove B waited on the lock: `bAboutToLock` is signaled before the DB call. For rigorous tests, add lock-wait probes or bounded `Future.get(timeout)` with real barriers/instrumentation to verify B did not pass the lock before A released.

### 40.5. Avoid tests relying solely on Thread.sleep

`Thread.sleep(100)` does not guarantee scheduling: on slow CI, thread B may not have started yet; on fast local machines, the event already happened. Use latches/barriers/DB instrumentation and explicit timeouts, plus database lock diagnostics when needed.

### 40.6. Use a production-matching database

H2/in-memory DBs can differ from PostgreSQL/MySQL/Oracle/SQL Server in `FOR UPDATE`, lock timeouts, MVCC, and deadlocks. For critical correctness, run integration tests against the target database/provider/dialect; Testcontainers can help if supported by your stack.

### 40.7. Verify final state with a fresh context

`emC.find(...)` in a new transaction/context after A and B finish reflects the committed DB properly. Never use objects from a rolled-back transaction to verify final state.

---

## 41. Testing business validation under lock contention

Beyond the scenario where both requests initially see enough stock, add:

### 41.1. Item became SUSPENDED when lock is acquired

A transitions `ACTIVE → SUSPENDED` and commits. B waits, then acquires the lock. B must reject the reservation because current status is no longer `ACTIVE`.

### 41.2. Item was just restocked

A increases `available` from `1 → 10`. B waits for the lock and wants `reserve(5)`. If business policy allows, B can succeed upon seeing the fresh state.

This proves **conditions must be re-evaluated**, not blindly rejected simply because a request had to wait.

### 41.3. Two customers consuming shared quota

A and B both want the last `ShippingCapacity` slot from two different Orders. The test must detect that locking Orders alone is insufficient, whereas locking/atomically updating Capacity protects the invariant.

### 41.4. Validation exception occurs after an auxiliary mutation

Suppose a service updates a Customer counter and then discovers Item stock is insufficient. The whole transaction must roll back, and final state must contain no partial counter update.

### 41.5. Unique requestKey race

Two transactions send the same `requestKey`. Assert only one `StockReservation` commits, quantity decrements once, and response/reconciliation handles the duplicate key cleanly. Enforce via DB constraint, not just `existsByRequestKey`.

### 41.6. Lock timeout

A holds the lock long; B configures a short timeout and fails to acquire the lock. Assert B **does not** mutate the item and does not return "out of stock." Inspect the exception/cause chain for the target provider.

### 41.7. Deadlock

Two operations lock two Accounts in opposite orders. Test simulates deadlock or bounded timeout; switch code to a consistent lock order and observe concurrent behavior.

### 41.8. External side effects

Roll back a reserve transaction after writing a pending outbox row (before commit). Assert no committed event exists and the relay worker emits no event for the failed reservation.

### 41.9. Retry must reload

A reserves 4 first. B retries after conflict; assert B reloads `available=1` and rejects rather than replaying calculations from `available=5`.

### 41.10. Multi-tenant isolation

`Item#42` belongs to `shop-a`. Requests from `shop-b` must neither read nor update that row; errors returned must not leak ownership against policy.

## 42. Designing API responses by outcome

| Outcome | Example response | Notes |
|---|---|---|
| Reservation commits successfully | `200`/`201` per API contract | Includes stable reservation ID/outcome |
| Identical request key already processed | Return stored outcome | No double-reserve |
| Insufficient stock | `409` or domain-specific code | Business rejection |
| Item not `ACTIVE` | `409`/`422` per API contract | Invalid state |
| Not found in authorized scope | `404` per policy | Do not leak other tenants |
| Lock timeout | `409`/`423`/`503` or retryable code per contract | Do not equate with out of stock |
| Deadlock/serialization failure | Internal retry or appropriate error | Do not leak sensitive technical exceptions |
| Input validation failure | `400`/`422` per API contract | Can handle before DB lock |
| Commit failed | Never return success | Transaction outcome did not succeed |

HTTP codes in the table are **design suggestions**, not a mandatory mapping defined by JPA. `423 Locked` carries specific meaning in HTTP/WebDAV contexts; do not assume every lock timeout must return 423. APIs should distinguish business conflicts from infrastructure contention and avoid leaking unauthorized resource details.

### 42.1. Do not declare success too early

If Spring `@Transactional` commits outside the method body, a success response must depend on the transaction invocation actually finishing cleanly, not merely returning from an inner method.

### 42.2. External workflows may be in a pending state

If the reservation committed while payment is unconfirmed, the API should expose a `PENDING_PAYMENT` state or similar rather than claiming the entire checkout is complete.

## 43. Consolidated anti-patterns

### 43.1. Checking before locking

```java
boolean enough = item.getAvailableQuantity() >= q;
em.lock(item, PESSIMISTIC_WRITE);
if (enough) item.reserveUnchecked(q);
```

Wrong because the decision relied on pre-lock data.

### 43.2. Lock in one transaction, save in another

```text
tx1: SELECT ... FOR UPDATE; COMMIT
tx2: validate/write
```

The lock no longer exists in `tx2`.

### 43.3. Skipping domain validation because a lock exists

Locks do not enforce `quantity > 0`, `ACTIVE` status, or correct tenant.

### 43.4. Assuming a managed entity is fresh after em.lock

`lock` is not a promise to refresh all state. Load with the lock initially or refresh intentionally.

### 43.5. Locking root while the invariant lives in another child/counter

Wrong scope; guard the right resource.

### 43.6. Missing unique constraint for idempotency

Two requests with duplicate keys running sequentially under locks can still produce two side effects.

### 43.7. Putting payments/emails inside the critical section

Prolongs locks; external systems do not join DB rollbacks.

### 43.8. Catching lock timeout and continuing unlocked

Breaks concurrency contract; risks overselling/lost updates.

### 43.9. Retrying with stale data

A new attempt must reload and revalidate, not replay an old computed balance.

### 43.10. Using `PESSIMISTIC_WRITE` on every SELECT

Creates needless contention for read-only use cases.

### 43.11. Using scalar COUNT + lock mode to lock counted rows

Not portable; scalar query results lack entity-locking semantics.

### 43.12. Using `JOIN FETCH` and thinking the whole graph is locked

Fetch plans and lock scopes differ.

### 43.13. Missing indexes for locking lookups

Increases scan/lock footprints and wait durations.

### 43.14. Locking rows in different orders across workflows

Prone to deadlocks.

### 43.15. Confusing locks with post-commit leases

DB row locks vanish when the transaction finishes; long jobs need leases/fencing.

### 43.16. Using one EntityManager across multiple threads

Violates safe usage; persistence contexts are not thread-safe shared objects.

### 43.17. Failing to distinguish business rejection from infrastructure failure

A lock timeout does not prove a business condition failed.

### 43.18. Measuring SQL counts while ignoring lock waits

One query waiting seconds can break SLAs despite a single statement.

### 43.19. Testing only sequentially

Does not verify state under contention.

### 43.20. Treating @Version as replacing all row locks

Optimistic and pessimistic handle conflicts at different times. Choose by invariant and workload.

### 43.21. Using atomic UPDATE while forgetting version/cache implications

Bulk DML does not automatically sync managed entities and versioning like entity-level updates.

### 43.22. Checking quota via COUNT and locking only an unrelated row

Does not protect against phantom inserts or aggregate invariants.

### 43.23. Publishing events before commit

Transaction can roll back; use outbox/after-commit matching durability needs.

### 43.24. Always retrying on out-of-stock

"Insufficient stock" is a business state, not a transient deadlock.

### 43.25. Forgetting tenant in locks/validation

Locks do not provide authorization; filter and verify scope.

## 44. Quick decision table

| Problem | First consideration | Why |
|---|---|---|
| Read-only product listing | Read-only query/DTO, no pessimistic lock | No need to serialize writes |
| Two requests simple stock decrement | Atomic conditional UPDATE | Checks and mutates in one statement |
| Inventory reserve with multiple domain rules | `PESSIMISTIC_WRITE` + validation under lock | Keeps state stable within transaction |
| Complex Order state transitions | Lock Order + domain state machine | Only one valid transition proceeds |
| Single-field, single-predicate transition | Conditional UPDATE + count | Simpler than fetch+lock |
| Long form edits, rare conflicts | `@Version` + `expectedVersion`/`If-Match` | Avoids holding transactions across think time |
| Money transfer between two accounts | Lock right accounts, fixed order, transaction + ledger | Protects multi-row read-modify-write |
| Quota from a counter row | Lock/atomically update counter | Guards true source of truth |
| Quota from `COUNT` across many rows | Counter/constraint/`SERIALIZABLE` | Locking an arbitrary row is insufficient |
| Unique email/coupon redemption | `UNIQUE` constraint | Blocks concurrent `INSERT`s |
| Claiming short jobs | Atomic claim or lock + status check | Prevents two workers claiming the same job |
| Processing long jobs | Lease/fencing/idempotency | Avoids holding DB locks for minutes/hours |
| Payments/emails | Outbox/idempotency/sagas | DB locks do not roll back external effects |
| High-contention hot row | Benchmark atomic DML/partitioning/lock strategy | Pessimistic waits can bottleneck |
| Reports/analytics | Snapshot/isolation/reporting DB | Locking rows for reads is usually unnecessary |
| Client retry after timeout | Idempotency key + stored outcome | Locks do not recognize duplicate requests |

## 45. Guided practice exercises

### Exercise 1 — Does locking make quantity valid?

Item has 2 left, request wants `reserve(5)`, transaction acquired `PESSIMISTIC_WRITE` successfully.

**Answer:** No. Locks do not replace domain validation; reject because `2 < 5`.

### Exercise 2 — Checking before locking

Code reads `available=10`, sees enough for 6, then waits for lock. Another transaction reserves 7 and commits.

**Hint:** After acquiring the lock, re-read current state (or use loaded-with-lock/fresh context) and recheck; only 3 remain.

### Exercise 3 — Validations allowed beforehand

Among `quantity > 0`, `item.status == ACTIVE`, `item.available >= quantity`, which should be checked before locking?

**Answer:** `quantity > 0`; the other two depend on mutable DB state and must be checked under concurrency control.

### Exercise 4 — Calling find with lock

```java
InventoryItem item = em.find(
    InventoryItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE
);
```

**Question:** Is a transaction required?

**Answer:** Yes, an appropriate transaction is required for pessimistic locking.

### Exercise 5 — Tenant query

Write JPQL fetching an item by ID and authorized tenant, with locking.

**Hint:** `select i from InventoryItem i where i.id=:id and i.tenantId=:tenant`, `setLockMode(PESSIMISTIC_WRITE)`.

### Exercise 6 — Status violation

A transaction locks Item and finds `SUSPENDED`.

**Hint:** Reject reserve; do not try changing status to bypass the check unless the workflow owns that transition.

### Exercise 7 — Domain method

Write `reserve(int q)` checking positive `q`, `ACTIVE` status, and sufficient stock.

**Hint:** Put invariants inside the entity/domain object; service manages locks and transactions.

### Exercise 8 — Rollback when reservation INSERT fails

Stock was decremented in the managed entity, yet `INSERT Reservation` violates a `UNIQUE` constraint.

**Answer:** Must roll back the entire transaction; stock must not commit decremented.

### Exercise 9 — Locking in repository, updating outside transaction

**Question:** Is this right?

**Hint:** No; lock → validate → write must share the same transaction boundary.

### Exercise 10 — Spring self-invocation

A `@Transactional` method is called via `this.reserve()` from the same bean.

**Hint:** Under Spring proxy strategy, advice may not apply; adjust the service boundary.

### Exercise 11 — Order picking

Two workers try to transition a `PAID` Order to `PICKING` and `REFUND_PENDING`.

**Hint:** Lock Order, read status under the lock, and execute only valid transitions.

### Exercise 12 — Single field only

Transition `PAID → PICKING` with no extra domain logic.

**Hint:** An atomic conditional UPDATE may suffice without `SELECT FOR UPDATE` first.

### Exercise 13 — Two accounts

A transfers `Account#10 → #20`, B transfers `#20 → #10`.

**Hint:** Lock in ascending ID order to reduce deadlocks.

### Exercise 14 — Quota counter

Event has 1 seat left; two requests book 1 seat.

**Hint:** Lock or atomically update the `EventCapacity` row; validate remaining under the lock.

### Exercise 15 — Quota counting multiple rows

Compute `COUNT(reservations)=99` and two transactions both INSERT.

**Hint:** Locking one reservation row does not protect the predicate; use a guard counter, constraint, or `SERIALIZABLE`.

### Exercise 16 — Non-existent booking

Two requests both create a booking for one slot.

**Answer:** `UNIQUE`/constraint on the right business key is usually the natural protection; locking a non-existent row is not portable.

### Exercise 17 — Client-sent state

Client claims Order is `PAID`; DB under lock shows `CANCELLED`.

**Hint:** Trust the verified DB state; reject shipping.

### Exercise 18 — em.lock and stale state

Entity was already managed before locking.

**Hint:** Do not assume `em.lock` refreshes state; consider load-with-lock or an explicit refresh.

### Exercise 19 — PESSIMISTIC_READ

Preparing to modify the `InventoryItem` row itself.

**Hint:** `PESSIMISTIC_WRITE` expresses read-modify-write intent more clearly.

### Exercise 20 — FORCE_INCREMENT

Want to lock root and force version to advance even if root fields do not change.

**Hint:** `PESSIMISTIC_FORCE_INCREMENT` on a versioned entity, understanding lock scope.

### Exercise 21 — Nested associations

Lock Order while Customer changes credit limit concurrently.

**Hint:** Locking Order does not automatically protect Customer; define a strategy for Customer/credit resources.

### Exercise 22 — Idempotency

Two requests with the same `requestKey` run sequentially under locks.

**Hint:** Locks do not identify duplicates; use unique keys and stored outcomes.

### Exercise 23 — Duplicate key with different payload

Same `requestKey`, yet one asks `reserve(2)` and one asks `reserve(5)`.

**Hint:** Do not blindly return idempotent success; verify payload fingerprint/conflict.

### Exercise 24 — Payment API

A service plans to call a payment provider while holding an `InventoryItem` lock.

**Hint:** Split into short transactions, pending reservation/outbox, and idempotent payment outside locks.

### Exercise 25 — Lock timeout

Failed to acquire lock; can you conclude "item is out of stock"?

**Answer:** No; current stock was not checked. Handle as a transient error.

### Exercise 26 — Unlocked fallback

On `PessimisticLockException`, service falls back to a normal `find`.

**Hint:** Wrong; drops concurrency guarantees.

### Exercise 27 — Retry

An attempt hit a deadlock; should you re-run the calculation made from the old balance?

**Hint:** No. New transaction, reload/recheck, and recompute.

### Exercise 28 — Database CHECK

Locking and domain checks exist, yet DB lacks `CHECK available>=0`.

**Hint:** Constraints provide defense-in-depth against out-of-band writers; consider adding them.

### Exercise 29 — Bulk UPDATE

JPQL decrements quantity directly; entity has `@Version`.

**Hint:** Bulk DML does not run entity-level version handling automatically; add manual increments/checks and watch stale contexts.

### Exercise 30 — Locking multiple IDs

Cart contains items 42, 10, 99.

**Hint:** Sort IDs and lock in consistent order; aggregate quantities for duplicate IDs.

### Exercise 31 — Hot row

One product receives thousands of concurrent reserve requests.

**Hint:** Measure lock waits, throughput, atomic UPDATE/partitioning; do not assume long locks are optimal.

### Exercise 32 — Lock scope

`JOIN FETCH o.lines` with `setLockMode(PESSIMISTIC_WRITE)`.

**Question:** Are all Lines guaranteed write-locked?

**Answer:** Do not assume so; fetch plans and lock scopes differ and depend on JPA/provider/database.

### Exercise 33 — Concurrency test

Item has 5 left; A and B both `reserve(4)`.

**Hint:** Use two EntityManagers/transactions, latches, and verify final result in a fresh context.

### Exercise 34 — Reading under lock after waiting

A switches `ACTIVE → SUSPENDED`; B waits for lock and then reserves.

**Hint:** B must reject because current status is `SUSPENDED`.

### Exercise 35 — State improved while waiting

A restocks from `1 → 10`; B waits for lock wanting `reserve(5)`.

**Hint:** If semantics allow, B can succeed after revalidation; "having waited" is not automatically a business error.

### Exercise 36 — Mutable permissions

User had a valid role, yet Account became `FROZEN` while waiting for the lock.

**Hint:** Authentication can happen early; `Account`/`FROZEN` state must be checked under the right concurrency strategy.

### Exercise 37 — External notifications

Transaction updates stock, sends email before commit, then rolls back.

**Hint:** Email does not roll back; use outbox/after-commit with appropriate durability.

### Exercise 38 — Lock wait metrics

After deploy, oversell errors dropped yet p99 latency increased.

**Hint:** Measure lock hold duration, lock waits, hot keys, connection pool; optimize transactions or switch to atomic UPDATE.

### Exercise 39 — Serializable

Can `SERIALIZABLE` protect multi-row invariants?

**Hint:** Can fit with proper design and serialization-failure retries; do not treat it as never rolling back.

### Exercise 40 — API outcomes

Should lock timeouts and `InsufficientStockException` return identical responses?

**Hint:** Not by default; one is transient concurrency infrastructure, the other is a business rejection.

## 46. Practical design checklist

Before merging a service using pessimistic locking, verify:

- [ ] Business invariant is stated clearly.
- [ ] Locked resource/row truly represents the state the invariant depends on.
- [ ] DB-independent input validation runs before acquiring locks.
- [ ] Lock is acquired **before** reading/deciding on contended state.
- [ ] Business validation re-runs under the lock against current state.
- [ ] Mutations and related DB records belong to the same transaction.
- [ ] Transaction boundary is effective, not bypassed by Spring self-invocation.
- [ ] Domain methods protect state transitions and local invariants.
- [ ] No long external I/O inside the critical section.
- [ ] Consistent multi-lock ordering across workflows when multiple locks are needed.
- [ ] Tenant/authorization scope enforced properly without leaking info.
- [ ] Appropriate `UNIQUE`/`FK`/`CHECK` constraints protect the DB layer.
- [ ] Writers via native SQL/batch jobs also follow the concurrency contract.
- [ ] Pessimistic lock scope is not confused with fetch graphs.
- [ ] Stale managed state read prior to locking is never used.
- [ ] Timeout/deadlock/rollback policy exists; never fall back to unlocked access.
- [ ] Retries create a new transaction, reload, and revalidate.
- [ ] Duplicate requests handled via idempotency keys/unique outcomes.
- [ ] Notifications/payments designed post-commit/outbox/reconciliation.
- [ ] Two-transaction integration tests exist on the target database.
- [ ] Tests verify final DB state, not just exception counts.
- [ ] Monitoring measures lock waits, transaction duration, hot rows, and useful throughput.
- [ ] Compared against atomic conditional DML and optimistic `@Version`.

## 47. Summary

Key points to remember:

1. **Pessimistic locking and business condition checks are two complementary responsibilities.** Locks coordinate concurrency; domain validation decides whether the operation is valid.
2. **The right order is acquire lock → read protected state → re-validate → update → commit.**
3. **Never check mutable DB state before locking and reuse the stale conclusion** after waiting on another transaction.
4. **`PESSIMISTIC_WRITE` fits multi-step read-modify-write**; use it in short transactions with the right `EntityManager`/Query APIs.
5. **Not every operation needs `SELECT FOR UPDATE`.** An atomic conditional UPDATE can be simpler and faster when the invariant fits in one statement.
6. **`@Version` catches stale writes when conflicts are rare**; pessimistic locking can be better when decisions must serialize or retries are too expensive.
7. **Locking must match the invariant's scope.** Locking Order does not automatically protect CreditLimit, Inventory, ShippingCapacity, or non-existent inserts.
8. **For multi-row invariants**, guard rows, constraints, `SERIALIZABLE` isolation, or explicit aggregate designs may be needed.
9. **`UNIQUE` constraints and idempotency remain essential**, because locks neither detect duplicate requests nor enforce uniqueness when no row exists yet.
10. **Never hold DB locks while waiting on users/payments/emails**, and do not expect row locks to govern systems outside the database.
11. **Timeouts/deadlocks differ from business rejections**; handle rollbacks, retries, and responses according to the real cause.
12. **When retrying, start a new transaction and re-evaluate state**, never replaying decisions from an old snapshot.
13. **Test concurrency with two real persistence contexts/transactions**, contended fixtures, and post-commit state verification.
14. **Monitor lock waits, deadlocks, and latency**, because accurate data with excessive lock hold times can still make a system unscalable.

**Conclusion:** Combining pessimistic locking with business condition checks in JPA is more than adding `setLockMode(PESSIMISTIC_WRITE)` to a query. The essence is identifying **which data determines validity**, acquiring the lock before relying on that data, **re-checking conditions after the lock is granted**, and completing DB changes within a short transaction. When combined with domain methods, database constraints, idempotency, retries, and concurrent testing, applications avoid race conditions causing overselling, invalid state transitions, or inconsistent updates—without mechanically locking every query.
