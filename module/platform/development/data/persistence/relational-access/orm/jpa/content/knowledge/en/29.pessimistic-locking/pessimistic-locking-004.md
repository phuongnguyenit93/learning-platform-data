# Transaction Scope Required to Hold Locks in JPA

When multiple users concurrently book seats, decrement inventory, approve a payment, or update a limited resource, simply reading data and deciding in Java may not be safe enough. Two transactions can both see "available," both decide to reserve, and write conflicting results. One way to control this is **pessimistic locking**: asking the database to place a lock on the appropriate record/resource before making an update decision.

In Jakarta Persistence (JPA), a typical operation looks like:

~~~java
Seat seat = em.find(
    Seat.class,
    seatId,
    LockModeType.PESSIMISTIC_WRITE);
~~~

A common misconception is thinking "simply calling `find()` with a lock mode keeps the lock alive as long as Java still uses the entity." **Not so.** Locks are managed by the database, tied to an **actually active transaction**, and typically held until that transaction **commits or rolls back**, according to the corresponding lock/DBMS semantics. A Java object still existing after commit does not mean the database record remains locked.

Conversely, returning from a Java method, calling `em.flush()`, `em.clear()`, or `em.detach()` also **does not automatically release database locks belonging to an unfinished transaction**.

~~~text
Service starts transaction
      |
      v
BEGIN TRANSACTION
      |
      +--> SELECT Seat ... FOR UPDATE
      |          |
      |          +--> Database holds lock during transaction
      |
      +--> Check Seat AVAILABLE?
      |
      +--> Change Seat to RESERVED
      |
      +--> INSERT Booking
      |
      v
COMMIT or ROLLBACK
      |
      +--> Lock released per DBMS semantics
~~~

**Lesson objective:** understand precisely which transaction boundary must encompass the lock-holding period, how to invoke locks via JPA, how to avoid incorrect transaction boundaries in Spring/JTA, how to handle lock waits/deadlocks/timeouts, and how to test with two real transactions.

## 1. Transaction scope is the heart of pessimistic locking

There are three distinct things:

1. **Java scope:** the method body or `try` block in source code.
2. **Persistence context:** the set of entities managed by an `EntityManager`, along with its first-level cache/dirty checking.
3. **Database transaction:** the `BEGIN–COMMIT/ROLLBACK` boundary where the database controls locks, visibility, and atomicity.

They may overlap in a simple example, but they are **not synonymous**.

Example:

~~~java
@Transactional
public void reserveSeat(long seatId) {
    Seat seat = em.find(
        Seat.class,
        seatId,
        LockModeType.PESSIMISTIC_WRITE);

    seat.reserve();
}
~~~

With a properly configured Spring transaction proxy, the method body executes inside a Spring-managed transaction. When the call goes through the proxy:

~~~text
Spring Transaction Interceptor
    BEGIN/participate transaction
         |
         v
    reserveSeat() body
       find(..., PESSIMISTIC_WRITE)
       seat.reserve()
         |
         v
    return from method body
         |
         v
    flush/commit transaction
         |
         v
    proxy returns result to caller
~~~

For a new transaction owned by the interceptor, the lock can continue to exist **after the return statement in the method body**, until the interceptor actually finishes committing or rolling back.

If the method joins an existing **outer transaction**, the lock can continue to be held **after the inner method returns**, until the outer transaction ends. This often surprises developers when code has multiple service/repository layers.

## 2. Where does a pessimistic lock actually lock?

JPA provides an abstract interface:

~~~java
LockModeType.PESSIMISTIC_READ
LockModeType.PESSIMISTIC_WRITE
LockModeType.PESSIMISTIC_FORCE_INCREMENT
~~~

The provider translates the request into the appropriate database mechanism, such as a form of `SELECT ... FOR UPDATE`, `FOR SHARE`, or dialect/driver-specific locking syntax.

### Layer diagram

~~~text
Java code
   em.find(Seat.class, id, PESSIMISTIC_WRITE)
                 |
                 v
JPA provider / persistence context
   - Identifies entity and version
   - Requests appropriate lock
                 |
                 v
JDBC / transaction-bound connection
                 |
                 v
Database engine
   - Coordinates row/key/range/table locks per implementation
   - Waits or rejects competing transactions
   - Releases locks on transaction end or special rules
~~~

### Is a lock a Java object?

No. A Java reference:

~~~java
Seat seat = em.find(...);
~~~

is merely an object managed in the persistence context. The lock is coordinated by the **database**, regardless of whether a local variable still points to `seat`.

### Is it guaranteed to lock strictly one row?

That cannot be promised for every DBMS/query. The database may use row locks, key-range locks, page/table locks, index locking, or lock escalation depending on engine, isolation, execution plan, and SQL statement type.

JPA describes **concurrency semantics**, not the exact physical locks the database must acquire and hold.

## 3. When does holding the lock begin?

A typical scenario:

~~~text
T0: tx.begin()
T1: em.find(Seat, 10, PESSIMISTIC_WRITE)
T2: Provider executes locking SQL
T3: Database grants lock in the corresponding mode
T4: Java code checks and updates
T5: tx.commit()
T6: Database releases lock
~~~

In this example, the lock only begins protecting the row **when the database has executed the locking request and granted the lock**, not when Java merely declares a `LockModeType` value.

### Lock acquisition may wait

If another transaction holds a conflicting lock:

~~~text
Transaction A                      Transaction B
--------------------------------   -----------------------------------
BEGIN                              BEGIN
Lock Seat#10 succeeds
                                   Request lock Seat#10
                                   -> WAIT
Modify Seat
COMMIT
                                   DB grants lock to B
                                   B reads/checks new state per DB rules
~~~

Depending on the DBMS/isolation, B may wait, time out, hit a deadlock, or fail due to conflict. It is not guaranteed that B always waits until A commits.

## 4. Locks are typically held until the transaction ends

With transactional databases and write-level pessimistic locks, the practical rule is:

> **Ensure the entire phase of reading data, checking business conditions, modifying data, and writing related entities resides in an active transaction.** Do not split them across multiple transactions if the decision must rely on locked state.

Correct example:

~~~text
BEGIN
  SELECT seat ... FOR UPDATE
  IF seat.available
      UPDATE seat = RESERVED
      INSERT booking
  ELSE
      report already booked
COMMIT
~~~

Incorrect example:

~~~text
Transaction 1:
  SELECT seat ... FOR UPDATE
COMMIT  <-- Lock is released.

Application computes for a long time.

Transaction 2:
  UPDATE seat = RESERVED
COMMIT
~~~

Between the two transactions, another request may have already booked the seat.

### A lock is not a token carried into a subsequent transaction

The Java entity may still hold `status=AVAILABLE` in RAM, but the lock from the previous transaction is gone. Using that state to decide in a later transaction without re-reading/re-locking/re-checking creates a race condition.

## 5. TransactionRequiredException when calling pessimistic lock outside a transaction

JPA requires an appropriate active transaction for pessimistic lock operations.

~~~java
EntityManager em = emf.createEntityManager();

// No transaction begun.
Seat seat = em.find(
    Seat.class,
    seatId,
    LockModeType.PESSIMISTIC_WRITE);
~~~

With a `RESOURCE_LOCAL` EntityManager and no active transaction, an operation requesting a pessimistic lock may throw `jakarta.persistence.TransactionRequiredException` under the JPA contract.

Similarly:

~~~java
em.lock(seat, LockModeType.PESSIMISTIC_WRITE);
~~~

or:

~~~java
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
query.getResultList();
~~~

requires an appropriate transaction at the moment locking is performed.

### Why can a normal SELECT run outside a transaction while locking cannot?

A read-only SELECT can be executed by the provider under the environment's connection/autocommit mechanism. However, a pessimistic lock needs a **transaction long enough to protect the operation sequence**. If the database autocommits immediately after SELECT, the lock may be released before Java code checks and updates, defeating the protection.

Therefore, JPA does not consider "just run `SELECT FOR UPDATE` outside a transaction and hope the connection keeps the lock" to be a portable solution.

## 6. The three main pessimistic lock modes

| Lock mode | General meaning | Notes |
| --- | --- | --- |
| `PESSIMISTIC_READ` | Requests preventing certain conflicting updates during reading | Not every DBMS has identical shared row locks |
| `PESSIMISTIC_WRITE` | Requests a lock supporting exclusive updates / write contention | Commonly used for read-check-update |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock and increments version of a versioned entity | Introduces additional write/version conflicts per contract |

### PESSIMISTIC_READ

Suitable when a transaction needs to read state without wanting another transaction to make conflicting modifications within the read scope.

~~~java
Seat seat = em.find(
    Seat.class,
    seatId,
    LockModeType.PESSIMISTIC_READ);
~~~

The DBMS/provider may use a shared lock if supported, or a stronger measure. Do not deduce that two readers are always allowed to lock concurrently across every provider/DBMS.

### PESSIMISTIC_WRITE

Suitable when the transaction will **decide and then update** based on the row's state:

~~~java
Seat seat = em.find(
    Seat.class,
    seatId,
    LockModeType.PESSIMISTIC_WRITE);
seat.reserveFor(userId);
~~~

### PESSIMISTIC_FORCE_INCREMENT

When an entity has `@Version` and business rules need the version to advance in a locking transaction, consider:

~~~java
Seat seat = em.find(
    Seat.class,
    seatId,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT);
~~~

This is not a universal requirement for every update; incrementing version can create extra conflicts and must be designed around the aggregate/concurrency policy.

## 7. APIs to request locks in JPA

JPA supports multiple approaches.

### find() with LockModeType

~~~java
Seat seat = em.find(
    Seat.class,
    seatId,
    LockModeType.PESSIMISTIC_WRITE);
~~~

This is convenient when the primary key is known.

### lock() on a managed entity

~~~java
Seat seat = em.find(Seat.class, seatId);

em.lock(
    seat,
    LockModeType.PESSIMISTIC_WRITE);
~~~

You must understand the window **between the unlocked `find` and `lock`**: another transaction may have modified the row, and the provider may need to validate state/version when acquiring the lock. If business logic demands state be protected from the very first read, request the lock **immediately on find/query**.

### TypedQuery.setLockMode()

~~~java
List<Seat> seats = em.createQuery(
        "SELECT s FROM Seat s " +
        "WHERE s.eventId = :eventId " +
        "AND s.status = :status " +
        "ORDER BY s.id",
        Seat.class)
    .setParameter("eventId", eventId)
    .setParameter("status", SeatStatus.AVAILABLE)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .setMaxResults(10)
    .getResultList();
~~~

This is a **JPA query** applying a lock mode to entity results. How the database locks matching rows, lock scope, and behavior with pagination/JOINs depend on the provider/dialect.

### Do not arbitrarily apply lock modes to bulk updates or scalar projections

`setLockMode()` has semantics for appropriate queries returning entities; it is not a way to "wrap" any native SQL, aggregate, or bulk UPDATE into an automatic locking transaction. For scalar queries or native queries, support and generated SQL locking must be verified per JPA/provider/DBMS.

## 8. End-to-end example: reserving a seat for an event

Consider an event table with numbered seats:

~~~text
events
  id

event_seats
  id
  tenant_id
  event_id
  seat_code
  status (AVAILABLE / RESERVED)
  reserved_by_user_id
  version

bookings
  id
  tenant_id
  event_seat_id
  user_id
  status
~~~

Business rules:

1. One seat cannot be booked by two people at the same time.
2. Only book seats within the authorized tenant/event.
3. Updating seat status and creating the booking must commit/roll back in the **same transaction**.
4. Do not hold locks while a user takes minutes to enter payment details.

### Race scenario

~~~text
Seat A01: AVAILABLE

Request A                         Request B
--------------------------------  --------------------------------
SELECT seat AVAILABLE             SELECT seat AVAILABLE
decide to reserve                 decide to reserve
UPDATE RESERVED by user A         UPDATE RESERVED by user B
INSERT booking A                  INSERT booking B
COMMIT                            COMMIT
~~~

Without a concurrency protocol or database constraints, final state and booking records may violate the invariant.

### Expected behavior with PESSIMISTIC_WRITE

~~~text
Request A                         Request B
--------------------------------  --------------------------------
BEGIN TX_A                        BEGIN TX_B
Lock A01 succeeds                 Lock A01 -> WAIT
Check AVAILABLE
Set RESERVED by A
Create Booking A
COMMIT TX_A
                                  Lock A01 granted after A ends
                                  Check seat is now RESERVED
                                  Reject duplicate booking
                                  ROLLBACK TX_B
~~~

**Important point:** B rechecks the seat status **after acquiring B's own transaction lock**, rather than using stale state from an earlier query/cache/HTTP request.

## 9. Illustrative DDL and database constraints

Example PostgreSQL DDL:

~~~sql
CREATE TABLE event_seats (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    event_id BIGINT NOT NULL,
    seat_code VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL,
    reserved_by_user_id BIGINT,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_event_seat
        UNIQUE (tenant_id, event_id, seat_code),
    CONSTRAINT ck_seat_status
        CHECK (status IN ('AVAILABLE', 'RESERVED')),
    CONSTRAINT ck_reserved_user
        CHECK (
            (status = 'AVAILABLE'
                AND reserved_by_user_id IS NULL)
            OR
            (status = 'RESERVED'
                AND reserved_by_user_id IS NOT NULL)
        )
);

CREATE TABLE bookings (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    event_seat_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT fk_booking_seat
        FOREIGN KEY (event_seat_id) REFERENCES event_seats(id)
);
~~~

### What constraint is still missing?

If business rules allow multiple historical bookings for a seat, you need a constraint on **active bookings** (for example, a DBMS-supported partial unique index) or a booking-status model ensuring only one active reservation exists. In this minimal DDL, the source of truth is `event_seats.status`, updated under the lock.

Database constraints provide the **last line of defense**; do not assume locking code is always used properly by every writer (legacy SQL, batch jobs, stored procedures, other services).

### Why still add @Version?

Pessimistic locks and optimistic versions can coexist. Version helps detect other update paths using versioned entities without early locking, and supports stale-form preconditions. Not every native SQL statement automatically increments version, so the protocol must be unified across all writers.

## 10. Seat entity

~~~java
package com.example.booking;

public enum SeatStatus {
    AVAILABLE,
    RESERVED
}
~~~

~~~java
package com.example.booking;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "event_seats")
public class Seat {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "event_id", nullable = false)
    private Long eventId;

    @Column(name = "seat_code", nullable = false)
    private String seatCode;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private SeatStatus status;

    @Column(name = "reserved_by_user_id")
    private Long reservedByUserId;

    @Version
    @Column(nullable = false)
    private Long version;

    protected Seat() {
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public Long getEventId() {
        return eventId;
    }

    public SeatStatus getStatus() {
        return status;
    }

    public Long getVersion() {
        return version;
    }

    public void reserveFor(long userId) {
        if (userId <= 0) {
            throw new IllegalArgumentException(
                "userId must be positive");
        }

        if (status != SeatStatus.AVAILABLE) {
            throw new SeatUnavailableException(
                "Seat is no longer available");
        }

        status = SeatStatus.RESERVED;
        reservedByUserId = userId;
    }
}
~~~

Business exception:

~~~java
package com.example.booking;

public class SeatUnavailableException
        extends RuntimeException {

    public SeatUnavailableException(String message) {
        super(message);
    }
}
~~~

### Why must reserveFor() recheck status?

A lock does not inherently know that a `RESERVED` seat is invalid for booking. Locks only coordinate concurrent access; once the lock is acquired, the service/domain **must still read and validate the latest available state within the transaction**.

Another transaction may have booked the seat earlier and committed. By the time your transaction gets the lock, the state is no longer `AVAILABLE`.

## 11. Booking entity

~~~java
package com.example.booking;

public enum BookingStatus {
    CONFIRMED,
    CANCELLED
}
~~~

~~~java
package com.example.booking;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "bookings")
public class Booking {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "event_seat_id", nullable = false)
    private Seat seat;

    @Column(name = "user_id", nullable = false)
    private Long userId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private BookingStatus status;

    protected Booking() {
    }

    public Booking(long tenantId, Seat seat, long userId) {
        this.tenantId = tenantId;
        this.seat = java.util.Objects.requireNonNull(seat);
        this.userId = userId;
        this.status = BookingStatus.CONFIRMED;
    }

    public Long getId() {
        return id;
    }
}
~~~

In the example, `Seat` and `Booking` share the same database transaction. The `@ManyToOne(fetch=LAZY)` mapping does not determine Seat's lock type: locking is explicitly requested in the service via `LockModeType.PESSIMISTIC_WRITE`.

### Points outside the example scope

A real ticketing system also needs timed holds, payment, booking cancellation, seat reclamation on timeout, idempotency keys, permission checks, and historical data. **Do not extend database locks across a multi-minute payment process** in place of a stateful reservation workflow.

## 12. RESOURCE_LOCAL: transaction spanning lock and update

With a `RESOURCE_LOCAL` persistence unit:

~~~java
package com.example.booking;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.LockModeType;
import java.util.Objects;

public class BookingService {

    private final EntityManagerFactory emf;

    public BookingService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Long reserve(
            long tenantId,
            long eventId,
            long seatId,
            long userId) {

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            Seat seat = em.find(
                Seat.class,
                seatId,
                LockModeType.PESSIMISTIC_WRITE);

            if (seat == null
                    || !Objects.equals(
                        seat.getTenantId(), tenantId)
                    || !Objects.equals(
                        seat.getEventId(), eventId)) {
                throw new IllegalArgumentException(
                    "Seat not found in requested scope");
            }

            // This state is checked while holding the lock.
            seat.reserveFor(userId);

            Booking booking =
                new Booking(tenantId, seat, userId);
            em.persist(booking);

            // Send SQL, detect errors early when possible.
            em.flush();

            tx.commit();
            return booking.getId();

        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

### Key boundaries

~~~text
tx.begin()
  |
  v
em.find(... PESSIMISTIC_WRITE)
  |
  +-- DB grants lock on Seat
  |
  v
validate tenant/event/status
  |
  v
seat.reserveFor(...)
  |
  v
em.persist(booking)
  |
  v
em.flush()
  |
  v
tx.commit() / tx.rollback()
  |
  +-- DB completes transaction and handles lock release
~~~

### Why not start the transaction after find()?

Because `find(..., PESSIMISTIC_WRITE)` itself requests the lock. An appropriate transaction must be active **before** invoking the lock and remain open through the related checks and updates.

### Why return after commit?

The method only returns the booking ID once the transaction has committed successfully. `flush()` sends SQL but does not guarantee commit, and certain errors may appear at commit time.

### Does rollback release locks?

Under standard transactional locking models, rollback ends the transaction and releases transaction-held locks. Specific engines have their own resources/lock types and rules, but the application must **end failed transactions**, not leave them hanging by merely logging exceptions.

## 13. Wrong pattern: locking read in one transaction, writing in another

Suppose a repository has:

~~~java
@Transactional(readOnly = true)
public Seat loadAndLock(long id) {
    return em.find(
        Seat.class,
        id,
        LockModeType.PESSIMISTIC_WRITE);
}
~~~

Service:

~~~java
public void reserve(long id, long userId) {
    Seat seat = repository.loadAndLock(id);

    // Repository transaction has ended.
    // The lock may already have been released.

    if (seat.getStatus() == SeatStatus.AVAILABLE) {
        repository.updateSeat(id, userId);
    }
}
~~~

This is a **transaction boundary** bug:

1. Repository transaction loads/locks `Seat`.
2. Repository method returns; its transaction ends if no outer transaction exists.
3. Service checks seat status while the lock is no longer held.
4. Another repository starts a new transaction to UPDATE.

Between steps 2 and 4, a competing transaction can update the seat.

### How to fix

Wrap **read-lock, validate, update, persist Booking, and commit** in a single transaction at the application service layer.

Having `@Transactional` on the repository does not guarantee the caller's entire workflow is protected.

## 14. Spring: transaction boundary at the service

In Spring Data JPA, a service can look like:

~~~java
package com.example.booking;

import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceContext;
import java.util.Objects;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SpringBookingService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long reserve(
            long tenantId,
            long eventId,
            long seatId,
            long userId) {

        Seat seat = em.find(
            Seat.class,
            seatId,
            LockModeType.PESSIMISTIC_WRITE);

        if (seat == null
                || !Objects.equals(
                    seat.getTenantId(), tenantId)
                || !Objects.equals(
                    seat.getEventId(), eventId)) {
            throw new IllegalArgumentException(
                "Seat not found in tenant/event");
        }

        seat.reserveFor(userId);

        Booking booking =
            new Booking(tenantId, seat, userId);
        em.persist(booking);

        // Optional since commit flushes,
        // but can surface errors inside the method.
        em.flush();

        return booking.getId();
    }
}
~~~

Here `@Transactional` is `org.springframework.transaction.annotation.Transactional`. When the method is called through a proper transaction proxy:

- Spring creates/joins a transaction per propagation.
- The transaction-bound EntityManager enlists in the managed resource.
- Locks and changes belong to that transaction scope.
- If Spring **creates a new transaction for the method**, the transaction commits after the method body returns and before the proxy returns to the caller.
- If the method joins an **outer transaction**, commit happens later, at the outer boundary.

### Do not call em.getTransaction() in this service

With an EntityManager managed by Spring via a transaction manager:

~~~java
em.getTransaction().commit();
~~~

is not the right way to end the transaction. Let the Spring transaction manager own commit/rollback.

### Rollback rules

Spring rolls back by default on unchecked exceptions (and `Error`), whereas checked exceptions require explicit rules like `rollbackFor` if rollback is desired. If a service throws a checked business exception and the transaction manager commits instead, the lock is released after commit and prior changes may be confirmed—usually unintended.

**Design exception propagation alongside transaction boundaries.**

## 15. Method return does not necessarily release the lock

Consider the flow:

~~~java
@Transactional
public void checkout(long seatId) {
    bookingService.reserveSeat(seatId);
    paymentRecordRepository.persist(...);
    auditRepository.persist(...);
}
~~~

And:

~~~java
@Transactional
public void reserveSeat(long seatId) {
    em.find(
        Seat.class,
        seatId,
        LockModeType.PESSIMISTIC_WRITE);

    // Modify status...
}
~~~

If both service methods use the same transaction manager/resource and default `REQUIRED` propagation:

~~~text
checkout BEGIN TX
    |
    +-- reserveSeat() JOIN TX
    |     -> lock Seat
    |     -> method return
    |     -> TX still open, lock may still be held
    |
    +-- paymentRecordRepository...
    |
    +-- auditRepository...
    |
checkout COMMIT TX
    -> lock is released
~~~

**This is why you should not place slow or unnecessary operations after acquiring a lock** inside the same outer transaction.

## 16. @Transactional self-invocation: the annotation may not be applied

Example:

~~~java
@Service
public class BookingFacade {

    public void checkout(long seatId) {
        this.reserveInternal(seatId);
    }

    @Transactional
    public void reserveInternal(long seatId) {
        em.find(
            Seat.class,
            seatId,
            LockModeType.PESSIMISTIC_WRITE);
    }
}
~~~

In standard proxy-based Spring AOP, `this.reserveInternal()` is an **internal call on the same object** and does not pass through the transaction proxy. The annotation on the inner method may not take effect as expected.

Consequences can include:

- No active transaction when requesting the pessimistic lock.
- Receiving `TransactionRequiredException`.
- Or joining an existing outer transaction from another caller, not because of this inner method's annotation.

### How to fix

Put `@Transactional` on the **entrypoint invoked through the Spring proxy**, or extract the transactional service into an injected bean called through the appropriate proxy. Never evaluate transaction boundaries solely by spotting an annotation in source code without knowing the actual call path.

## 17. Propagation.REQUIRED holds locks until the outer boundary

Spring's `Propagation.REQUIRED`:

- If no transaction exists: open a new transaction.
- If a transaction already exists: join the current transaction.

Example:

~~~text
Outer service A @Transactional(REQUIRED)
  BEGIN TX_1
      |
      +-- service B @Transactional(REQUIRED)
      |       PESSIMISTIC_WRITE Seat
      |       return B
      |
      +-- service C writes additional data
      |
  COMMIT TX_1
~~~

The lock requested in B **is not automatically released when B returns**, because B's actual transaction is `TX_1`.

### Define "lock scope" by the actual physical transaction

Do not only ask:

> Which method has `@Transactional`?

Ask:

> At the moment the lock is called, **which physical database transaction** is active, and **where is that transaction actually committed or rolled back**?

That determines how long the lock is held.

## 18. Propagation.REQUIRES_NEW creates an independent transaction

A service:

~~~java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void reserveSeat(...) {
    // Lock Seat and UPDATE.
}
~~~

normally suspends the outer transaction and starts a new physical transaction when supported by the transaction manager.

~~~text
Outer TX_A
   |
   +-- Inner TX_B (REQUIRES_NEW)
   |      Lock Seat
   |      Update Seat
   |      COMMIT TX_B
   |      -> TX_B's lock is released
   |
   +-- Outer later ROLLBACK TX_A
~~~

### When is it dangerous?

If the business requires **Seat reservation and Order/payment records to commit or roll back together**, `TX_B` committing independently leaves inconsistent state if `TX_A` rolls back.

### When can it fit?

When you genuinely need an independent operation, such as writing an audit attempt that should persist even if the outer transaction rolls back. However, that is a **different contract**, not a default way to improve lock efficiency.

### Outer lock can block inner REQUIRES_NEW

If `TX_A` already holds a lock on a row that `TX_B` also tries to lock, they are two separate transactions. `TX_B` may **wait on `TX_A`'s lock**, while the thread waits for `TX_B` to finish before returning to `TX_A`. This design can cause timeouts, deadlocks, or resource exhaustion.

**Do not treat `REQUIRES_NEW` as a "lock refresh" or "safely release then re-lock" mechanism within a workflow.**

## 19. Other propagations and transaction availability

| Spring propagation | Impact to note when calling pessimistic locks |
| --- | --- |
| `REQUIRED` | Creates new if absent; joins outer if present |
| `REQUIRES_NEW` | Independent transaction; can break outer atomicity |
| `MANDATORY` | Requires caller to already have a transaction; useful to enforce contract |
| `SUPPORTS` | Joins if present, runs non-transactionally if absent; **insufficient guarantee for locks** |
| `NOT_SUPPORTED` | Runs outside any current transaction; unsuitable when method requests pessimistic locks |
| `NEVER` | Errors if a transaction is active; unsuitable for pessimistic locking |
| `NESTED` | Depends on savepoint/manager, not an independent physical transaction by default |

### MANDATORY for adapters that must only be called inside a transaction

If you want to enforce that a locking read method is only called from a service that already opened a transaction:

~~~java
@Transactional(propagation = Propagation.MANDATORY)
public Seat lockSeat(long id) {
    return em.find(
        Seat.class,
        id,
        LockModeType.PESSIMISTIC_WRITE);
}
~~~

When invoked through the proxy, Spring throws an error if no current transaction exists instead of accidentally running a repository operation without an outer unit of work.

Note: returning a managed entity from the adapter **does not protect** the caller if the transaction ends immediately afterward; `MANDATORY` ensures a transaction already exists, and the caller must keep that transaction alive across the logic needing protection.

## 20. Flush does not release locks

Suppose:

~~~java
Seat seat = em.find(
    Seat.class, id,
    LockModeType.PESSIMISTIC_WRITE);

seat.reserveFor(userId);
em.flush();

performOtherDatabaseWork();
~~~

`flush()` synchronizes pending changes from the persistence context to the database, yet **does not commit the transaction**.

~~~text
BEGIN
  SELECT FOR UPDATE -> lock acquired
  UPDATE Seat
  FLUSH -> SQL executed in transaction
  ... more operations ...
COMMIT -> transaction ends, lock released
~~~

Do not write:

~~~java
em.flush(); // "Released lock so others can proceed."
~~~

because that is a misconception.

### Can flush cause locks to appear earlier?

The provider may flush pending changes before certain queries/locks to maintain consistency, depending on flush mode, query type, and implementation. A flush can also emit UPDATEs and acquire **additional write locks** right before the intended lock step. Actual SQL ordering must be observed at the database.

## 21. clear(), detach(), refresh() are not unlock APIs

These APIs:

~~~java
em.clear();
em.detach(seat);
em.refresh(seat);
~~~

manage persistence context state:

- `clear()` detaches all managed entities.
- `detach(entity)` removes one entity from the managed context.
- `refresh(entity)` reloads the entity's persistent state.

They are **not** portable database `UNLOCK ROW` commands.

### Scenario

~~~text
BEGIN TX
    find Seat + PESSIMISTIC_WRITE
    em.clear()
    // Java context no longer manages Seat
    // Database transaction is still open.
COMMIT
    -> transaction-held locks are released
~~~

### Do not confuse with close()

`EntityManager.close()` should not be used as a mechanism to actively release a lock in a transaction managed by an external container/transaction manager. In `RESOURCE_LOCAL`, closing an `EntityManager` while a transaction is active is a lifecycle management bug; provider cleanup/rollback behavior varies and is not a safe design.

**Properly end transactions via commit/rollback**, rather than relying on side effects of closing the context.

## 22. A persistence context can remain open after the transaction ends

A `RESOURCE_LOCAL` `EntityManager` can live across more than one transaction. An extended persistence context in some environments also keeps entities longer than a single transaction. This leads to:

~~~text
EntityManager open
  |
  +-- Transaction 1
  |     Lock Seat
  |     Commit
  |     -> TX1 DB lock is gone
  |
  +-- Java Seat remains managed/detached depending on lifecycle
  |
  +-- Transaction 2
        If locking is needed again, must request lock in TX2.
~~~

**Managed state does not mean the database lock still exists.**

### LockModeType in EntityManager is not proof of a physical lock

JPA has APIs like `em.getLockMode(entity)` to inspect the lock mode associated with an entity in the appropriate context, yet do not use this value to prove a DB transaction still holds a row lock on the server after the transaction ends.

To observe real contention, use database lock views/monitoring and integration tests.

## 23. JTA: who manages lock-holding scope?

In Jakarta EE/JTA, transactions can be container-managed:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceContext;
import jakarta.transaction.Transactional;

public class SeatApplicationService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void reserveSeat(long id, long userId) {
        Seat seat = em.find(
            Seat.class,
            id,
            LockModeType.PESSIMISTIC_WRITE);

        seat.reserveFor(userId);
    }
}
~~~

Here `@Transactional` belongs to `jakarta.transaction`. The container/JTA transaction manager decides begin/commit/rollback.

### Do not use getTransaction() on a JTA-managed EntityManager

Wrong:

~~~java
EntityTransaction tx = em.getTransaction();
tx.begin();
~~~

That is a `RESOURCE_LOCAL` API, not how you manage a JTA-managed persistence context.

### Unsynchronized persistence context

An unsynchronized `EntityManager` may need `joinTransaction()` in appropriate cases to enlist in a JTA transaction. Merely having an active JTA transaction elsewhere **does not automatically ensure every EntityManager, DataSource, or JDBC connection is properly enlisted**.

If pessimistic locking is not executed on the right transactional resource, the goal of holding the lock across the entire unit of work may fail.

## 24. Same database, different connection: same lock scope?

Do not assume two connections to the same JDBC URL share the same transaction.

~~~text
JPA EntityManager
  -> Connection A
  -> Transaction A
  -> Lock Seat#10

JdbcTemplate / DriverManager
  -> Connection B
  -> Transaction B or auto-commit
  -> UPDATE Seat#10
~~~

If Connection B is not enlisted in transaction A, the UPDATE may:

- Be blocked by A's lock.
- Time out/deadlock because B waits for A while the thread waits for B to complete.
- Commit independently and break atomicity if operating on another row.

### How to coordinate

- Use the same transaction-bound `EntityManager` when work belongs to the JPA unit of work.
- If mixing with JDBC, ensure the `DataSource` and transaction manager are configured so JDBC joins the corresponding transaction/resource.
- If spanning multiple databases, design JTA/XA or saga/outbox appropriately; a single `@Transactional` annotation does not automatically put all connections into one physical transaction.

### Do not open a separate autoCommit Connection to "hold a lock"

A `SELECT ... FOR UPDATE` on an auto-commit connection can release the lock as soon as the statement transaction ends, failing to protect subsequent Java logic. This is not a portable substitute for a proper JPA transaction boundary.

## 25. Pessimistic locking and isolation levels

Database isolation levels govern what other transactions can read/see and how anomalies are handled. Pessimistic locking is an **explicitly requested** mechanism for specific rows/resources.

| Isolation | What to understand when using locks |
| --- | --- |
| READ COMMITTED | Statements can see different committed versions; locks help coordinate the row being modified |
| REPEATABLE READ | Snapshot/locking semantics vary by DBMS; still need to understand conflicts and predicate reads |
| SERIALIZABLE | DBMS may reject transactions causing non-serializable histories; requires retries per rules |

### Can you drop locks if isolation is SERIALIZABLE?

There is no single answer for every use case. `SERIALIZABLE` can protect many invariants by forcing a transaction to roll back, at a cost and depending on the DBMS. If the application needs to **proactively claim a resource**, pessimistic locking may still be a sensible design choice.

### Locks do not make every query in a transaction stable

Locking one `Seat` does not automatically lock every `Booking`, `Event`, or other `Seat`. An invariant involving **multiple rows or a predicate** may require wider lock scope, unique constraints, isolation, or a different write model.

## 26. A JPA lock on an entity does not lock every association

Suppose:

~~~text
Event#10
  |
  +-- Seat#1
  +-- Seat#2
  +-- Seat#3
~~~

A call like:

~~~java
Event event = em.find(
    Event.class,
    eventId,
    LockModeType.PESSIMISTIC_WRITE);
~~~

does not let you claim "all Seats of Event are locked" across every provider/DBMS. Typical pessimistic lock scope applies to the entity and relevant database rows per JPA rules, **without automatically locking the entire object graph of all relationships**.

### Why is this dangerous?

If the business invariant is "Event only has 100 unsold seats," locking an Event row while other writers update Seats without following the same protocol can break the invariant.

### How to design

- Lock the exact Seat row the operation intends to claim.
- Or have every writer lock one Event row before adjusting a shared counter.
- Or use an atomic UPDATE on counter/seat state alongside constraints.
- Or use other tested transaction isolation/invariant mechanisms.

**A lock is only meaningful when competing transactions touch resources/conditions coordinated by the database.**

## 27. Lock scope NORMAL and EXTENDED

JPA defines pessimistic lock scopes such as `PessimisticLockScope.NORMAL` and `PessimisticLockScope.EXTENDED` in applicable versions/APIs.

Lock hint example:

~~~java
Map<String, Object> hints = new HashMap<>();
hints.put(
    "jakarta.persistence.lock.scope",
    PessimisticLockScope.EXTENDED);

Seat seat = em.find(
    Seat.class,
    seatId,
    LockModeType.PESSIMISTIC_WRITE,
    hints);
~~~

### Idea

- **NORMAL:** focuses on row(s) tied to the locked entity's identity/state per JPA semantics.
- **EXTENDED:** can extend to certain collection/association structures stored in join tables or collection tables per the spec contract, rather than only root rows.

### Do not interpret EXTENDED as "lock everything"

`EXTENDED` **does not turn an arbitrary EntityGraph into a lock for the entire tree of linked entities**. Applicability and exact semantics still depend on provider, mapping, and DBMS. Unsupported hints may be ignored by providers.

### When to use?

Only after clarifying which structures the invariant touches and verifying SQL/lock behavior on the real provider. When needing to protect a complex graph, it is often clearer to lock an aggregate root obeyed by all writers or apply constraints/locks to an explicit list of rows.

## 28. Locking when queries have JOINs

Example:

~~~jpql
SELECT s
FROM Seat s JOIN s.event e
WHERE e.id = :eventId
  AND s.status = :status
ORDER BY s.id
~~~

When attaching:

~~~java
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
~~~

do not assume every `Event` row and all JOINed tables receive the same lock. Generated SQL, lock aliases, WHERE predicates, row granularity, and database support vary.

Some DBMSs restrict `FOR UPDATE` in queries with `DISTINCT`, `GROUP BY`, outer joins, or pagination. The provider may use secondary locking SELECTs or throw an error.

### Practical approach

For claiming a Seat with a known ID:

~~~java
em.find(Seat.class, id, PESSIMISTIC_WRITE);
~~~

is easier to reason about than a complex JOIN query that searches, sorts, and locks many rows simultaneously.

If claiming one of many free resources, design the locking query and transaction around DBMS semantics, potentially using `SKIP LOCKED` or atomic conditional UPDATEs.

## 29. Timeout while waiting for a lock

A transaction may have to wait for a lock:

~~~text
TX_A: Lock Seat#10, processes for 2 seconds
TX_B: requests Lock Seat#10
      -> waits for TX_A
~~~

To avoid waiting too long, JPA has a common hint:

~~~java
Map<String, Object> props = Map.of(
    "jakarta.persistence.lock.timeout", 2_000);

Seat seat = em.find(
    Seat.class,
    seatId,
    LockModeType.PESSIMISTIC_WRITE,
    props);
~~~

The example value is **milliseconds** per the corresponding JPA hint contract. However, JPA providers/DBMSs do not always support all timeout hints identically.

### Is the timeout guaranteed to be exactly 2 seconds?

No. Lock timeouts can be bounded by:

- Driver/database support.
- Provider mapping of timeouts to SQL/JDBC/session settings.
- Transaction timeout from the transaction manager.
- Statement/query timeout.
- Network, scheduling, and DB queueing time.

**Test on the actual DBMS/provider/version**, rather than setting a hint and treating it as a strict SLA.

### Special values

Some JPA/providers/DBMSs use `0` to request no waiting and other values for wait policies; semantics are not fully portable when the backend lacks support. Do not guess that "-1 always means wait forever" across every combination without verifying.

## 30. Distinguishing lock timeout and query timeout

Two common hints:

~~~java
query.setHint("jakarta.persistence.lock.timeout", 1000);
query.setHint("jakarta.persistence.query.timeout", 3000);
~~~

| Hint | Goal |
| --- | --- |
| `jakarta.persistence.lock.timeout` | Limits lock wait time as supported |
| `jakarta.persistence.query.timeout` | Limits query execution time as supported |

A query can be slow because of:

- Waiting on a lock.
- Scanning/sorting many rows.
- Missing database indexes.
- Large data transfers.
- External resources or overloaded DB server.

Do not treat every query timeout as "another transaction is holding a lock" without inspecting database wait events.

## 31. PessimisticLockException and LockTimeoutException

JPA provides lock-related exceptions:

| Exception | General meaning |
| --- | --- |
| `TransactionRequiredException` | Lock requested without an appropriate transaction |
| `PessimisticLockException` | Pessimistic lock acquisition failure resulting in transaction-level rollback per contract |
| `LockTimeoutException` | Lock error classified by provider as statement-level rollback per contract |
| `OptimisticLockException` | Version check invalid; can also appear on versioned entities with locking |

### Why distinguish them?

JPA distinguishes cases where the database/provider rolls back **the entire transaction** versus rolling back only the **statement** when locking fails. Yet applications should not conclude solely from the exception name that every database still permits safely continuing the transaction.

Example:

~~~java
try {
    em.find(
        Seat.class, seatId,
        LockModeType.PESSIMISTIC_WRITE);
} catch (LockTimeoutException ex) {
    // Evaluate transaction status per provider/manager.
    // Do not blindly continue all business writes.
}
~~~

For an all-or-nothing seat booking workflow, a simple policy is **roll back the attempt, return conflict/busy, or retry in a new transaction when appropriate**.

### Spring exception translation

In Spring Data JPA, provider exceptions may be translated into `DataAccessException` or equivalent exception types. If retrying by error type, the classifier must understand the actual stack configuration rather than catching only a single JPA class.

## 32. Deadlock: two transactions locking resources in reverse order

Suppose moving a seat between two zones:

~~~text
TX_A                               TX_B
--------------------------------   --------------------------------
Lock Seat#10 succeeds              Lock Seat#20 succeeds
Wants Lock Seat#20                 Wants Lock Seat#10
  -> waits for TX_B                  -> waits for TX_A

                DEADLOCK
~~~

The database can detect the wait cycle and choose one transaction as a victim, forcing a rollback or error per engine semantics.

### Reducing risk

If multiple rows must be locked in one transaction, request locks in a **stable order**:

~~~text
Seat IDs = [20, 10, 30]
Sort -> [10, 20, 30]
Acquire locks in ascending ID order
~~~

Java example:

~~~java
List<Long> sortedIds = seatIds.stream()
    .distinct()
    .sorted()
    .toList();

for (Long id : sortedIds) {
    em.find(
        Seat.class,
        id,
        LockModeType.PESSIMISTIC_WRITE);
}
~~~

### Does this guarantee no deadlocks?

No. Deadlocks also arise from FK constraints, triggers, index operations, other tables, and provider-generated SQL. Consistent lock ordering **reduces risk**; it does not eliminate all deadlocks.

## 33. Do not hold transactions open while calling slow external systems

An anti-pattern:

~~~text
BEGIN TRANSACTION
  Lock Seat#10
  Call payment gateway over HTTP (3–30 seconds)
  Wait for email service
  Call customer verification API
  Update Seat
COMMIT
~~~

Meanwhile, other requests may have to wait for the lock, and the connection/transaction occupies resources. If the external API hangs, the lock may be held for a very long time.

### Replace with a multi-phase workflow

~~~text
Transaction 1 (short):
  Lock Seat
  If available -> create HELD reservation, expires_at
  COMMIT, release lock

Outside transaction:
  Call payment gateway

Transaction 2 (short):
  Lock related reservation/Seat
  Check payment/reservation not expired
  CONFIRM or RELEASE per state machine
  COMMIT
~~~

States like `HELD`/`CONFIRMED`/`EXPIRED` and expiration release are **business rules stored in the database**, not a database lock held continuously from Transaction 1 to Transaction 2.

### Atomicity with payments

A payment gateway does not automatically participate in a database transaction. When a failure occurs between payment and booking confirmation, idempotency/compensation/reconciliation per policy is required. Pessimistic locking does not turn HTTP into an XA transaction.

## 34. Do not hold locks across multiple HTTP requests

User opens the UI:

~~~text
GET /seats/10 -> status AVAILABLE
User thinks for 2 minutes
POST /bookings -> book Seat#10
~~~

**Do not hold a database transaction open from GET to POST** just to "keep the lock for the user."

Reasons:

- User think time is unbounded.
- Connections/transactions and locks are held too long.
- Other requests are blocked.
- The app node may restart or network may drop.
- DB timeouts will release the lock on failure, so the UI has no reliable contract.

### Correct approach

In POST, start a **short transaction**, acquire a pessimistic lock, verify Seat is still `AVAILABLE`, confirm the booking, and commit. If a timed hold is needed, use a **reservation record with `expires_at`**, not a transaction lock as a timer.

## 35. Open Session in View is not a lock-holding transaction

In some Spring web applications, Open Session/EntityManager in View can keep the persistence context open through response rendering.

~~~text
Request begins
  |
  +-- Service @Transactional BEGIN
  |      Lock Seat
  |      Update Seat
  |      COMMIT -> database lock is released
  |
  +-- Controller/Serializer
  |      EntityManager may still be open for lazy-loading
  |
Request ends
~~~

**An EntityManager remaining open does not mean the transaction and lock are still held.**

Conversely, if code holds an outer transaction across multiple operations and only returns a response at the very end, the lock may live longer than you think. Inspect actual transaction boundaries rather than inferring from "session open/closed."

## 36. Is a read-only transaction appropriate for PESSIMISTIC_WRITE?

A method:

~~~java
@Transactional(readOnly = true)
public Seat getSeatWithLock(long id) {
    return em.find(
        Seat.class,
        id,
        LockModeType.PESSIMISTIC_WRITE);
}
~~~

creates a contradiction in intent: `readOnly=true` usually signals **read intent**, whereas `PESSIMISTIC_WRITE` requests a lock intended for writes/exclusivity.

### Is it guaranteed to fail?

You cannot state that across every stack. Spring's `readOnly` can affect flush mode and JDBC connection hints; the DBMS may or may not block locking/writes in a read-only transaction.

### Recommendation

If a method wants **read-check-write**, use a normal writable transaction. For read-only `PESSIMISTIC_READ`, you still need an active transaction of sufficient length and must understand the specific DBMS's read-only semantics/lock support.

**Do not use `readOnly=true` as a strategy to reduce lock contention.**

## 37. Lock scope of queries and pagination

When needing to lock any available seat:

~~~java
List<Seat> candidate = em.createQuery(
        "SELECT s FROM Seat s " +
        "WHERE s.eventId = :eventId " +
        "AND s.status = :available " +
        "ORDER BY s.id",
        Seat.class)
    .setParameter("eventId", eventId)
    .setParameter("available", SeatStatus.AVAILABLE)
    .setLockMode(LockModeType.PESSIMISTIC_WRITE)
    .setMaxResults(1)
    .getResultList();
~~~

It sounds like "lock just the first seat," yet providers/databases can execute pagination + locking differently; some databases restrict combining `LIMIT/OFFSET` with complex locking SQL. Locking predicates/rows depend on plan and dialect.

### When to look into SKIP LOCKED?

If multiple workers need to claim different records/jobs without waiting on locked rows, some DBMSs support **`SKIP LOCKED`**. However, this is not default portable `PESSIMISTIC_WRITE` behavior.

### Do not use OFFSET to claim work in a mutating set

One worker updating status from `AVAILABLE` to `RESERVED` shifts the filtered result set. If another worker increments offset between claims, rows can be skipped. For queue/claim workflows, prefer atomic claims or DBMS `SKIP LOCKED` over standard UI pagination.

## 38. NOWAIT and SKIP LOCKED are DBMS/provider-dependent features

Some databases support SQL such as:

~~~sql
-- PostgreSQL example, not portable JPQL.
SELECT id, status
FROM event_seats
WHERE event_id = :eventId
  AND status = 'AVAILABLE'
ORDER BY id
FOR UPDATE SKIP LOCKED
LIMIT 1;
~~~

Or:

~~~sql
SELECT id, status
FROM event_seats
WHERE id = :seatId
FOR UPDATE NOWAIT;
~~~

**`NOWAIT`** typically requests not waiting for a lock already held by another transaction; **`SKIP LOCKED`** skips locked rows to find another row. Syntax and semantics differ across PostgreSQL, Oracle, SQL Server, MySQL, and JPA providers.

### Appropriate cases

- Multi-worker job queues.
- A worker claiming an unprocessed task.
- Batch processing wanting to avoid waiting on the same row.

### Inappropriate cases

- A user wanting to book **specifically Seat A01** while another transaction holds its lock. "Skipping" this row and picking Seat B01 violates the user's request unless confirmed by permissions/UX.

Do not apply `SKIP LOCKED` out of habit without understanding the semantics of "skipping held resources."

## 39. Locking one row does not enforce a multi-row predicate

Suppose the invariant:

~~~text
The event may sell at most 500 tickets.
~~~

Two transactions both count:

~~~text
SELECT COUNT(*) FROM bookings
WHERE event_id = 10 AND status = 'CONFIRMED';
~~~

both see 499, and both insert a `Booking` into **two different rows**. Locking each transaction's own Seat **does not protect the total cap of 500**.

### Solutions

- Use a counter row on Event that all writers must lock/update.
- Use an atomic conditional UPDATE `sold_count < capacity`.
- Use constraints or pre-allocated finite slot records.
- Or `SERIALIZABLE` isolation with transaction retries on an appropriate DBMS.

This is an example of a **dataset-level invariant**, not a single-row invariant.

### Rule

> Lock the resources that truly protect the invariant you are checking, not merely whichever entity is easiest to pass to `em.find()`.

## 40. Pessimistic locking and @Version can work together

A Seat has:

~~~java
@Version
private Long version;
~~~

and a transaction reads:

~~~java
Seat seat = em.find(
    Seat.class, id,
    LockModeType.PESSIMISTIC_WRITE);
~~~

The two mechanisms are not mutually exclusive:

- **Pessimistic lock:** coordinates when competing transactions are allowed to access/write per DB lock semantics.
- **Optimistic version:** verifies that the versioned entity stays consistent with the state being written.

JPA can perform related version checks when acquiring a pessimistic lock on a versioned entity and report a conflict if stale state is detected.

### After commit

The lock is released with the DB transaction, while `version` is **persistent data** reflecting writes per provider rules. Version is not a lock. A client holding an old version may still need precondition checks when submitting a subsequent request.

### Native SQL needs a protocol

A stored procedure/native UPDATE changing Seat status without bumping version can prevent other optimistic writers from detecting the change as expected. All writers must follow the same constraints/versioning/locking policy.

## 41. Atomic conditional UPDATE as an alternative

For the simple task "claim a Seat if still available," a conditional SQL statement can avoid check-then-act:

~~~sql
UPDATE event_seats
SET status = 'RESERVED',
    reserved_by_user_id = :userId,
    version = version + 1
WHERE id = :seatId
  AND tenant_id = :tenantId
  AND event_id = :eventId
  AND status = 'AVAILABLE';
~~~

Result:

~~~text
affectedRows = 1 -> claim succeeded.
affectedRows = 0 -> no matching seat or not AVAILABLE.
~~~

The database checks the condition and updates in the **same statement** per DBMS isolation/locking semantics, shrinking the race window between SELECT and UPDATE.

### Does it replace the transaction for Booking too?

No. If after the UPDATE you must INSERT a Booking, **both must reside in one transaction** to guarantee atomicity. An auto-committed native UPDATE followed by a failing JPA INSERT can still leave a `RESERVED` seat with no `Booking`.

### Trade-offs

- Fewer round trips when simply claiming a row.
- Avoids loading full entities when no domain object is needed.
- Must handle `affectedRows`, version, tenant, and stale persistence contexts manually.
- Does not automatically run entity lifecycle callbacks like managed dirty checking.

Choose between `PESSIMISTIC_WRITE` and atomic conditional SQL based on **business complexity, performance, invariant protection, and portability**, not on slogans like "stronger locks are always safer."

## 42. Errors can surface before or at commit

In a booking transaction:

~~~java
Seat seat = em.find(
    Seat.class, id,
    LockModeType.PESSIMISTIC_WRITE);
seat.reserveFor(userId);
em.persist(new Booking(...));
em.flush();
tx.commit();
~~~

Errors can occur at:

| Phase | Examples |
| --- | --- |
| Lock acquisition | Lock timeout, deadlock, `TransactionRequiredException` |
| Domain validation | Seat unavailable, tenant mismatch |
| Flush | FK/UNIQUE/CHECK constraint, optimistic version conflict |
| Commit | Deferred constraint, serialization, DB resource failure |

Do not declare success immediately when `find()` returns an entity or when `flush()` throws no error. **A successful commit confirms the unit of work**, apart from ambiguous outcomes due to network/resource errors requiring reconciliation.

## 43. Which errors can be retried?

A transaction can fail due to:

- Deadlock victim.
- Lock timeout.
- Serialization failure.
- Optimistic version conflict.
- Database resource timeout.
- Business rejection because Seat is already `RESERVED`.

Do not lump all of them into "retry three more times."

### Classification

| Case | Typically appropriate handling |
| --- | --- |
| Seat already `RESERVED` | Business conflict; do not immediately retry on the same seat |
| Brief lock timeout due to contention | Can retry in a new transaction with bounds |
| Deadlock | Can retry entire new transaction, keeping stable lock order |
| Serialization failure | Retry entire unit of work when idempotent |
| Invalid input/tenant | Do not retry |
| SQL syntax/mapping error | Do not retry |
| Ambiguous commit outcome | Verify idempotency/outcome before retrying |

### Where to retry properly?

When retrying after a database failure, typically:

1. Roll back the failed transaction.
2. Do not continue with a dirty or rollback-only EntityManager/context.
3. Back off outside the transaction if needed.
4. Start a new transaction and fresh context.
5. Re-acquire locks.
6. Read/check fresh state.
7. Re-execute the **entire unit of work** if business rules allow.

Do not retry only `em.find(... PESSIMISTIC_WRITE)` inside a failed transaction while keeping decisions made from a prior snapshot.

## 44. Transaction timeout and lock timeout are not the same thing

Suppose:

~~~text
Transaction timeout: 5 seconds
Lock wait timeout: 2 seconds
Query timeout: 3 seconds
~~~

These limits can interact depending on framework/DBMS/provider, but are not synonymous:

- **Transaction timeout**: limits how long the entire transaction may live/complete.
- **Lock wait timeout**: limits waiting to acquire a lock.
- **Query timeout**: limits executing a query/statement.

If transaction timeout fires before lock timeout, the transaction may roll back even though the lock hint still had time remaining. Conversely, a lock timeout may occur while the transaction manager still allows certain handling per supported semantics.

### Do not set timeouts and forget cleanup

After a timeout, Java code must handle the exception and close/finish the transaction properly. Hanging locks or transactions can spread contention; applications need monitoring and connection pool handling.

## 45. Testing with two EntityManagers and two transactions

A unit test mocking a repository does not prove the database held a row lock. You need an integration test with **two real transactions**.

Fixture:

~~~text
Seat#10:
  status = AVAILABLE
  version = 1
~~~

Test:

~~~text
Thread A / EM_A / TX_A            Thread B / EM_B / TX_B
--------------------------------  -----------------------------------
BEGIN                             BEGIN
find Seat#10 with WRITE lock
  -> lock acquired
                                  find Seat#10 with WRITE lock
                                    -> waits or times out per policy
reserveFor(userA)
flush()
                                  Must NOT "book successfully"
                                  before seeing protected state.
COMMIT
                                  After acquiring lock:
                                  sees RESERVED or conflict
                                  ROLLBACK
~~~

Expected result: **only one confirmed/active Booking for Seat#10**, Seat state is consistent with Booking, and no two users both receive success confirmation.

### Do not expect default H2 tests to simulate every production DBMS

Lock modes, transaction isolation, timeouts, and SQL dialects vary by database. To verify essential behavior, run integration tests on a **DBMS/dialect/version matching production**, such as PostgreSQL Testcontainers if that is the real stack.

## 46. JUnit-style skeleton: holding a lock in transaction A

A test harness can use two `EntityManager`s, run B in a separate thread, and coordinate via latches:

~~~java
// Illustrative pseudocode; use appropriate JUnit executor/latches/fixtures.
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    emA.getTransaction().begin();

    Seat a = emA.find(
        Seat.class,
        seatId,
        LockModeType.PESSIMISTIC_WRITE);

    // At this point transaction A has requested the lock.

    Future<SeatStatus> future = executor.submit(() -> {
        emB.getTransaction().begin();
        try {
            Seat b = emB.find(
                Seat.class,
                seatId,
                LockModeType.PESSIMISTIC_WRITE);

            SeatStatus observed = b.getStatus();
            emB.getTransaction().commit();
            return observed;
        } catch (RuntimeException ex) {
            if (emB.getTransaction().isActive()) {
                emB.getTransaction().rollback();
            }
            throw ex;
        }
    });

    // Use a barrier/latch to confirm B started,
    // do not just Thread.sleep and assume B is blocked.

    a.reserveFor(userA);
    emA.flush();
    emA.getTransaction().commit();

    SeatStatus seenByB =
        future.get(5, TimeUnit.SECONDS);

    assertEquals(SeatStatus.RESERVED, seenByB);

} finally {
    if (emA.getTransaction().isActive()) {
        emA.getTransaction().rollback();
    }
    if (emB.getTransaction().isActive()) {
        emB.getTransaction().rollback();
    }
    emA.close();
    emB.close();
}
~~~

This is an illustrative skeleton, not a standalone runnable test file. `executor`, `seatId`, `userA`, and assertions must be provided by the test harness, and the executor must be awaited/cancelled/closed properly.

### Risks in the test

- B might not reach the locking query before A commits if the scheduler is slow.
- `Future.get()` timing out does not equal a database lock timeout.
- `emB` must not be accessed concurrently by the main thread and worker thread; cleanup must happen after the task completes.
- Query plans/providers may emit different SQL.
- A proper test controls lock acquisition points and transaction states rather than relying on accidental timing.

### How to increase confidence

Use latches/barriers right before/at lock calls, along with JDBC/database instrumentation proving B actually waited, or configure an explicit DB lock timeout and assert the error type. Final verification must read via a fresh `EntityManager` after commit/rollback to avoid stale first-level caches.

## 47. Testing lock release on commit or rollback

Two independent tests:

### A. On commit

~~~text
TX_A:
    Lock Seat#10
    Reserve
    COMMIT

TX_B:
    Acquire lock Seat#10
    Check sees RESERVED
    Do not reserve again
    ROLLBACK
~~~

### B. On rollback

~~~text
TX_A:
    Lock Seat#10
    Reserve
    ROLLBACK

TX_B:
    Acquire lock Seat#10
    Check sees AVAILABLE
    Reserve if business rules permit
    COMMIT
~~~

**Expectation:** transaction B does not hang forever after A ends. Yet when A rolls back, B's observed state depends on the fixture/previously committed state and isolation/database rules; do not infer intermediate uncommitted updates from A are visible.

### Do not use the same EntityManager in tests

Both transactions must have **two independent contexts**; sharing one `EntityManager` or one transaction does not test two-transaction contention.

## 48. Testing Spring service boundaries

A Spring integration test should verify:

- The entry service is actually invoked through the proxy.
- A transaction is active when `PESSIMISTIC_WRITE` is called.
- Repositories/helpers use the same transaction manager/resource.
- Locks are not released between an inner method and the outer commit.
- `REQUIRES_NEW` does not unintentionally split atomicity.
- `readOnly` flag is not accidentally applied to write workflows.
- Timeouts/deadlocks trigger rollbacks per policy.

### Be careful with @Transactional on tests

Many Spring tests default to running inside a test-managed transaction that rolls back at the end. If a test wants to create **two competing physical transactions**, do not accidentally wrap the fixture/test operations in one outer transaction that prevents the test surface from reflecting production flow.

Use transaction templates/executors/test transaction controls to establish clear boundaries, and verify committed state in a fresh context.

## 49. Transaction visibility while a lock is held

Holding a lock does not mean other transactions can never read the row:

~~~text
TX_A:
    Lock Seat#10 FOR UPDATE
    Change Seat.status to RESERVED
    not yet COMMITted

TX_B:
    SELECT Seat#10 without lock
~~~

In many MVCC DBMSs, `TX_B` can still read the **previously committed version** of the row instead of blocking. With a locking SELECT or an UPDATE, `TX_B` may have to wait.

### Why does this matter?

A GET screen might still show `AVAILABLE` while `TX_A` hasn't committed. That does not prove the lock was lost. When the user clicks Reserve, **POST must acquire its own lock and recheck inside its own transaction**.

### Do not use an earlier GET read as the sole condition for POST

Values shown to the user are reference state at read time. They cannot protect a write decision executed seconds or minutes later.

## 50. How does lock contention affect throughput?

Suppose a hot Seat:

~~~text
One transaction holds a lock for 100 ms.
100 other requests want to lock the same row.
~~~

Depending on the DBMS and scheduling, those other requests may queue/wait, increasing latency. If a transaction holds the lock for 5 seconds calling an external service, latency spikes and connection pools fill up.

### Ways to reduce contention

1. Minimize the time between lock acquisition and commit.
2. Run validations **independent of locked state** before acquiring the lock.
3. Never call HTTP/SMTP/payment gateways inside a lock-holding transaction.
4. Use appropriate indexes to locate target rows.
5. Lock in a consistent order when multiple rows are needed.
6. Only lock resources actually protecting the invariant.
7. Consider atomic conditional UPDATEs instead of complex read-check-write when suitable.
8. Use queues/partitioning/sharding when a row becomes a hotspot.
9. Monitor wait times, timeouts, deadlocks, and lock-holder transactions.
10. Retry with bounds and backoff by error type.

### Holding locks longer is not safer

Holding locks too long may protect a local invariant while rendering the system **unable to handle load**, even increasing timeout and cascading failure risks.

## 51. Common mistakes when defining lock hold scope

| Mistake | Why dangerous | Resolution |
| --- | --- | --- |
| Calling `find(...PESSIMISTIC_WRITE)` outside a transaction | JPA may throw `TransactionRequiredException` | Begin/join transaction before locking |
| Repository has its own transaction; service checks after method returns | Lock released before decision | Place transaction at application service |
| Thinking Java variable still in scope means lock is held | Locks belong to DB transactions | Define `begin`/`commit`/`rollback` |
| Thinking `flush()` releases locks | Flush does not commit | Commit/roll back at transaction boundary |
| Thinking `clear()`/`detach()` unlocks rows | Only alters persistence context | End transaction |
| Thinking `close()` replaces commit | Cleanup is not explicit transaction semantics | Commit/roll back explicitly or via manager |
| Nested Spring method returns while outer TX remains open | Lock still held, increasing wait | Shorten outer transaction |
| Self-invocation of `@Transactional` | Annotation may bypass proxy | Call through appropriate entrypoint/proxy |
| `SUPPORTS` when requesting a lock | Can run without a TX | Use `REQUIRED`/`MANDATORY` per contract |
| `REQUIRES_NEW` inside outer checkout | Inner commits separately, breaking atomicity | Keep entire unit in same TX |
| Using `readOnly=true` for a locking write operation | Unpredictable flush/write/lock behavior | Use writable transaction |
| Using `getTransaction()` on a JTA EntityManager | Wrong transaction API type | Let JTA/container manage |
| Different JDBC connection from JPA | Not in same transaction; easy deadlock/split commit | Enlist proper resource |
| Locking Event and assuming all Seats are locked | Associations are not automatic graph-wide locks | Identify rows/invariants needing locks |
| Locking one Seat when enforcing a 500-ticket total cap | Predicate/count invariant unprotected | Shared counter/constraint/isolation |
| Catching `LockTimeoutException` and continuing all SQL | Transaction may no longer be safe to use | Check status, roll back per policy |
| Retrying inside the failed transaction | Rollback-only/stale context | Fresh TX/context |
| No timeout | Requests can wait indefinitely on locks | Configure timeouts and monitoring |
| Too-low timeout with aggressive retries | Retry storm | Backoff/jitter, bounds |
| Holding locks while calling payment API | Contention/timeouts | Multi-TX short reservation workflow |
| Holding TX between GET and POST | Users wait long; resources tied up | Re-lock in POST |
| Testing only with mocked JPA | Does not verify DB lock behavior | Integration test with two real TXs |
| Testing two threads sharing one EntityManager | Not thread-safe/wrong scope | One EM per thread |
| OSIV session remains open, assuming lock held | EM lifetime differs from TX lifetime | Observe transaction manager |
| Missing tenant scope when locking by ID | Risk of acting on unauthorized resources | Validate tenant/ACL before deciding |
| Commit fails yet API reports success | Side effect not confirmed | Only confirm after boundary succeeds |

## 52. Process for defining transaction boundaries before writing code

When a service needs pessimistic locking, follow these steps in order:

1. **Define the invariant** to protect, e.g., "one Seat has at most one active Booking."
2. **Identify the resource** to lock, typically the Seat row or shared counter.
3. **Identify the entrypoint** of the unit of work, e.g., `POST /bookings`.
4. **Place the transaction boundary around** all related read-lock, validate, update, and persist steps.
5. **Verify EntityManager enlistment**, DataSource, and transaction manager are aligned.
6. **Acquire the lock before making decisions** dependent on mutable state.
7. **Re-check state after acquiring the lock**.
8. **Apply domain logic and DB constraints**.
9. **Keep slow network operations out** of the lock-holding window.
10. **Commit/roll back as a whole** per business semantics.
11. **Set timeouts and classify errors**, avoiding infinite retries.
12. **Test with two transactions** on a real database.

### Decision diagram

~~~text
Need to read state then write without another transaction interleaving?
                           |
                           v
Does the invariant live on a single specific row?
               |                       |
              Yes                      No
               |                       |
               v                       v
PESSIMISTIC_WRITE row             Identify counter/aggregate,
or atomic conditional UPDATE      predicate, constraints/isolation
               |                       |
               +-----------+-----------+
                           |
                           v
Does an appropriate transaction already cover the operation?
               |                       |
               No                     Yes
               |                       |
               v                       |
Open transaction at service            |
               +-----------+-----------+
                           |
                           v
Request lock on transaction-bound resource
                           |
                           v
Lock acquired?
           |                             |
           No                           Yes
           |                             |
           v                             v
Timeout/deadlock policy           Re-read/check current state
roll back/retry if safe                  |
                                         v
                                  Apply changes + constraints
                                         |
                                         v
                                  Commit or roll back
                                         |
                                         v
                                  Lock is released
~~~

## 53. Practice exercises

### Exercise 1 — Is there a transaction?

A `RESOURCE_LOCAL` `EntityManager` calls:

~~~java
em.find(Seat.class, 10L, LockModeType.PESSIMISTIC_WRITE);
~~~

before `tx.begin()`. What can happen?

**Hint:** `TransactionRequiredException` because pessimistic locks require an active transaction.

### Exercise 2 — When is the lock released?

A service begins a transaction, acquires `PESSIMISTIC_WRITE`, updates Seat, calls `em.flush()`, and then executes three more queries before commit. Until when is the lock normally held?

**Hint:** until the database transaction commits or rolls back, not until flush.

### Exercise 3 — Repository method returns

A repository method has `@Transactional`, opens its own transaction to run `SELECT FOR UPDATE`, and returns Seat to a service with no outer transaction. The service then decides to book the seat. Where is the concurrency gap?

**Hint:** the lock was released when the repository transaction ended; the service's decision relies on unprotected state.

### Exercise 4 — Outer REQUIRED

Outer `CheckoutService` has a transaction; inner `SeatService` (`REQUIRED`) acquires a lock and returns. Is the lock automatically released when the inner method returns?

**Hint:** no; it joined the outer transaction.

### Exercise 5 — REQUIRES_NEW

Outer Order transaction calls inner `REQUIRES_NEW` to reserve a Seat; inner commits, outer rolls back. Why can state become inconsistent?

**Hint:** the reservation committed in a separate transaction.

### Exercise 6 — Clear

After `em.lock(seat, PESSIMISTIC_WRITE)`, the code calls `em.clear()` and sleeps. Are other transactions guaranteed to be allowed to UPDATE Seat immediately?

**Hint:** no; `clear` does not end the database transaction.

### Exercise 7 — Close

Should `em.close()` be called instead of `tx.commit()` to actively release locks?

**Hint:** no; end transactions explicitly or via the transaction manager.

### Exercise 8 — JTA

Should a JTA-managed `EntityManager` call `em.getTransaction().begin()`?

**Hint:** no; use JTA/container transaction boundaries.

### Exercise 9 — Pessimistic read/write

Does `PESSIMISTIC_READ` guarantee the DBMS uses a shared row lock allowing all readers to run concurrently?

**Hint:** no; providers/DBMSs may implement it differently.

### Exercise 10 — Lock timeout

A query has hint `jakarta.persistence.lock.timeout=2000`. Is it promised to fail in strictly 2 seconds?

**Hint:** no; depends on provider/driver/DBMS and other timeouts.

### Exercise 11 — Exception

A `PessimisticLockException` occurs. Should you continue other operations and commit the old transaction as if no error occurred?

**Hint:** no; handle rollback/transaction state per contract.

### Exercise 12 — Deadlock

A locks Seat#10 then Seat#20; B locks Seat#20 then Seat#10. What is the risk and how do you reduce it?

**Hint:** deadlock; lock in a stable ID order.

### Exercise 13 — HTTP

A user keeps the Seat page open for three minutes. Should you hold `PESSIMISTIC_WRITE` from GET to POST?

**Hint:** no; lock inside a short POST transaction or use a reservation status with expiry.

### Exercise 14 — OSIV

`EntityManager` remains open during JSON serialization. Is the lock from the committed service transaction still held by default?

**Hint:** no; `EntityManager` lifetime differs from database transaction lifetime.

### Exercise 15 — Checking status

After Transaction B waits for A to commit and then gets the lock, can it immediately decide using the Seat status read before waiting?

**Hint:** no; it needs protected/current state per transaction and DB rules.

### Exercise 16 — Locking Event

Does locking the Event root with `PESSIMISTIC_WRITE` automatically lock every Seat in its collection?

**Hint:** no; inspect lock scope/mapping/DBMS and protect the right invariant.

### Exercise 17 — Extended scope

Is `PessimisticLockScope.EXTENDED` a promise to lock the entire entity graph indefinitely?

**Hint:** no; it has specific semantics and is provider-dependent.

### Exercise 18 — COUNT(*) invariant

Two transactions lock two different Seats, both read `COUNT(booking)=499`, and both insert, exceeding the 500 limit. Why wasn't locking Seat enough?

**Hint:** the invariant is a multi-row predicate/sum; a shared resource or constraint/isolation is required.

### Exercise 19 — Atomic SQL

Write SQL to claim a Seat if still `AVAILABLE` and tenant matches. Why is `affectedRows=1` meaningful?

**Hint:** `UPDATE ... WHERE status='AVAILABLE' AND tenant_id=?` performs check-and-set in a single statement.

### Exercise 20 — Atomicity

Atomic UPDATE sets Seat to `RESERVED` and auto-commits; `INSERT Booking` afterward fails. Is the transaction boundary correct?

**Hint:** not yet; Seat and Booking must be in the same transaction when atomicity is required.

### Exercise 21 — Spring proxy

A bean calls `this.lockSeat()`, where `lockSeat` has `@Transactional`. Is a transaction guaranteed to be created per the annotation?

**Hint:** no under normal proxy mode.

### Exercise 22 — Read-only

A `@Transactional(readOnly=true)` method calls `PESSIMISTIC_WRITE` and modifies Seat. Should this be treated as a valid default setup?

**Hint:** no; use a writable transaction and verify DB behavior.

### Exercise 23 — Different connection

JPA Transaction A holds a Seat lock; a helper uses another `DriverManager` connection to UPDATE that same Seat and waits. Thread A waits for the helper to return before committing. What can happen?

**Hint:** lock wait causing timeout/deadlock across two separate transactions.

### Exercise 24 — Testing

A test uses two Java threads sharing the same `EntityManager`. Does it properly test pessimistic locking between two transactions?

**Hint:** no; each thread/transaction needs its own `EntityManager`.

### Exercise 25 — Timeout test

Why is `Thread.sleep(100)` in a test insufficient to prove transaction B is blocked on a database row?

**Hint:** scheduling varies; use latches/instrumentation/DB observation or controlled timeout policies.

### Exercise 26 — Lock and version

Seat has both `@Version` and `PESSIMISTIC_WRITE`. When the transaction commits, does version stay stored in the DB, and what about the row lock?

**Hint:** version persists per update rules; transaction-held locks are released.

### Exercise 27 — JOIN query

Does a JPQL JOIN of Event and Seat with `setLockMode(PESSIMISTIC_WRITE)` automatically lock all entities in FROM/JOIN?

**Hint:** no; check provider SQL, alias lock scope, and DBMS semantics.

### Exercise 28 — SKIP LOCKED

A worker queue wants to claim another task if the first is locked. How can `SKIP LOCKED` help? Is it portable JPA?

**Hint:** can skip locked rows on supporting DBMSs; not default portable JPA behavior.

### Exercise 29 — Side effects

A service acquires `PESSIMISTIC_WRITE` and sends a "booking confirmed" email, then commit fails. What is wrong?

**Hint:** the sent email does not roll back; use outbox/confirm after commit.

### Exercise 30 — Transaction duration

In a seat booking service, can validations independent of contended data be moved before locking?

**Hint:** yes; reduces lock duration. However, validations depending on seat state must be checked while protected.

## 54. Quick reference table

| Question | Rule |
| --- | --- |
| What does pessimistic locking require? | Active transaction, properly enlisted resource |
| Where is the lock held? | Database transaction, not Java object |
| When is the lock released? | Typically at `COMMIT`/`ROLLBACK` of the lock-holding transaction |
| Does inner method return release locks? | No if an outer transaction remains open |
| Does `em.flush()` release locks? | No |
| Do `em.clear()`/`detach()` release locks? | No |
| Can `EntityManager.close()` replace commit? | No, manage transactions properly |
| Calling `PESSIMISTIC_WRITE` without transaction? | `TransactionRequiredException` |
| Is `PESSIMISTIC_READ` always a shared lock? | No, DBMS/provider-dependent |
| Is `PESSIMISTIC_WRITE` a fixed SQL string? | No; provider/dialect chooses execution |
| Does Spring `REQUIRED` join outer TX? | Yes when an outer transaction exists |
| Does `REQUIRES_NEW` preserve outer atomicity? | Not by default |
| Can `MANDATORY` be useful? | Yes, requires caller to already have a transaction |
| Spring self-invocation? | Can bypass transaction proxy |
| Does JTA EntityManager use `getTransaction()`? | No |
| Does locking Event lock all Seats? | Not by default |
| Is the lock timeout hint always supported? | Not fully portable |
| How are deadlocks handled? | Roll back/retry new transaction when safe, lock ordering |
| Hold locks across HTTP user think time? | No; reservation workflow |
| Does OSIV staying open mean locks stay held? | No; context and TX differ |
| Is locking one row enough for multi-row invariants? | Not necessarily |
| Atomic UPDATE to claim a seat? | Good option if logic is simple |
| What do booking Seat and creating Booking need? | Same transaction if atomic |
| How to test properly? | Two EMs, two TXs, real DBMS, observable locking |

## Conclusion

**The transaction scope required to hold a lock** is the foundation of pessimistic locking in JPA. Whenever requesting `LockModeType.PESSIMISTIC_WRITE` or `PESSIMISTIC_READ`, the application must have an **active appropriate transaction**, and every business decision requiring protection must happen **inside that same transaction**. Locks are managed by the database; they are not bound to the lifetime of a Java variable, a method, or an `EntityManager`. `flush()`, `clear()`, `detach()`, and returning from an inner method do not release database locks. The actual commit/rollback boundary is what matters.

With Spring or JTA, determine **who owns the transaction**, which transaction repositories/helpers join, and whether an outer boundary exists. `REQUIRED` can keep locks held until the outer commit; `REQUIRES_NEW` can commit a step independently and break atomicity if misused. Moreover, locking does not automatically protect every association or multi-row invariant, so it must be combined with domain validation, database constraints, sensible lock scope, and appropriate isolation.

A reliable design **starts the transaction before locking, acquires the right lock for the resource/invariant, rechecks state once protected, updates the entire unit of work, and commits or rolls back as soon as possible**. Keeping transactions short, avoiding waiting on users or external APIs while holding locks, setting timeouts, and testing with two real transactions will prevent double bookings without creating unnecessary lock contention.
