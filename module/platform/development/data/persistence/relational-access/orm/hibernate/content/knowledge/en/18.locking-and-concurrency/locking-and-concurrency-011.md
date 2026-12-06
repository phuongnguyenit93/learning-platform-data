# Multi-Row Invariants and the Role of Database Constraints

A Hibernate system can use entities, transactions, and locking to update data consistently. Yet when a business rule depends on **multiple database rows**, merely checking conditions in Java before persisting entities is usually insufficient. Two concurrent transactions can both read valid state, each conclude its write is permitted, and together produce state that violates the rule.

A rule that data must always satisfy is called an **invariant**. Examples: an email belongs to at most one account; an order must reference an existing customer; a seat can only be booked once; total active bookings must not exceed capacity; two bookings for the same resource must not overlap in time. **Database constraints** such as primary keys, unique constraints, foreign keys, check constraints, and exclusion constraints protect these rules right where data is written, even when multiple requests, workers, applications, or SQL scripts operate concurrently.

This lesson situates the topic within Hibernate ORM and the **Locking and Concurrency** chapter. The focus is understanding the boundary between application-level validation, transaction isolation/locking, and database-enforced constraints. Advanced SQL syntax varies by DBMS; PostgreSQL examples are explicitly noted where PostgreSQL-specific features are used.

## 1. What is an invariant, and why do multiple rows make it harder?

An invariant is a condition that data must satisfy after every committed transaction. It can involve:

- A value on a single row: non-negative balance, status within an allowed set.
- Multiple rows in the same table: unique emails, at most one active booking per seat.
- Multiple tables: orders referencing existing customers, every order line belonging to an order.
- A dataset or aggregate: total reservations not exceeding capacity, total budget allocations not exceeding a cap.
- Time intervals: two room schedules must not overlap.

Example: a room booking system with capacity 10. Rule:

~~~text
Active reservations for a room <= room capacity
~~~

For a single request, the logic looks simple:

1. Count active reservations.
2. If space remains, insert a reservation.
3. Commit.

Yet two concurrent requests can both see 9 reservations, both conclude one spot remains, and both insert a row. After both commits, the reservation count is 11.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: COUNT active reservations = 9
    B->>DB: COUNT active reservations = 9
    A->>A: 9 < capacity 10, allowed
    B->>B: 9 < capacity 10, allowed
    A->>DB: INSERT reservation A
    B->>DB: INSERT reservation B
    A->>DB: COMMIT
    B->>DB: COMMIT
    Note over DB: Total reservations = 11, invariant broken
~~~

This is a **race condition**. Each transaction individually executed its check properly, yet interleaving operations broke the overall outcome. It is also close to **write skew**: two transactions rely on the same read dataset and then write different rows, violating a shared invariant.

### 1.1. Application checks and database guarantees play different roles

| Mechanism | Purpose | Protects all write paths? |
| --- | --- | --- |
| Service validation | Returns clear business errors, rejects early | No; protects only paths going through that service |
| Hibernate mapping | Describes entities, associations, nullability, and metadata | Physically enforced only if the schema enforces matching constraints |
| Transaction | Groups operations into an atomic commit/rollback unit | Does not by itself prevent all race conditions |
| Isolation/locking | Coordinates how concurrent transactions read/write data | Can protect invariants if scope is right and all writers obey |
| Database constraint | Rejects invalid data states right at the DB | Yes; applies to all writes governed by the constraint |
| Trigger/stored procedure | Executes DB-side data logic when standard constraints fall short | Can centralize enforcement, yet needs careful design and testing |

Good designs combine multiple layers: application checks provide friendly feedback; transactions/locking coordinate concurrency; database constraints act as the final barrier for invariants expressible in the DB.

## 2. Classifying invariants to pick the right constraint

Not every business rule fits inside a `CHECK`. Before writing Hibernate annotations or SQL, classify which category the rule belongs to.

| Invariant type | Example | Typical database mechanism |
| --- | --- | --- |
| Unique identity | No two accounts share an ID | `PRIMARY KEY` |
| Unique business key | Emails cannot duplicate | `UNIQUE` or unique index |
| Valid reference | `purchase_orders.customer_id` must exist | `FOREIGN KEY` |
| Valid single-row value | `quantity > 0` | `CHECK` and `NOT NULL` as needed |
| Unique multi-column combination | One row per product per warehouse | `UNIQUE(warehouse_id, product_id)` |
| Non-overlapping ranges | Two bookings for the same room cannot overlap in time | Exclusion constraint or suitable locking/checking mechanism |
| Aggregate limit across rows | Total reservations within capacity | Parent row lock, atomic counter update, serializable, or different data model |
| Complex cross-table rule | Parent must have at least one child | Transaction/application logic, trigger, or appropriate schema design |

**Pick the mechanism closest to the invariant.** If a rule is merely "one column must be positive," use CHECK. If two columns must be unique together, use a composite unique constraint. If total rows must stay below capacity, a row-level CHECK on each reservation cannot count other rows; another concurrency design is required.

## 3. Core constraints and their meaning in Hibernate

### 3.1. Primary key: one unique identifier

`PRIMARY KEY` guarantees each row has a unique, non-null identifier. Hibernate declares it with `@Id` or `@EmbeddedId`:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    protected Customer() {}
}
~~~

Hibernate needs a primary key to manage entity identity in the persistence context, create associations, and update/delete rows. However, a `Session`'s identity map does not replace a physical primary key. If the database lacks proper constraints or accepts writes outside the ORM, uniqueness must still be enforced at the DB.

### 3.2. Unique constraint: uniqueness across one or more columns

One email cannot be used by two accounts:

~~~java
@Entity
@Table(
    name = "accounts",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uk_accounts_email",
            columnNames = "email"
        )
    }
)
public class Account {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 254)
    private String email;

    protected Account() {}
}
~~~

Or SQL migration:

~~~sql
alter table accounts
add constraint uk_accounts_email unique (email);
~~~

For multi-column unique keys:

~~~java
@Entity
@Table(
    name = "warehouse_stock",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_stock_warehouse_product",
        columnNames = {"warehouse_id", "product_id"}
    )
)
public class WarehouseStock {
    @Id
    private Long id;

    @Column(name = "warehouse_id", nullable = false)
    private Long warehouseId;

    @Column(name = "product_id", nullable = false)
    private Long productId;
}
~~~

This guarantees at most one row per warehouse/product pair. You cannot replace this with `if (repository.existsByEmail(email)) ... save()` and assume safety against concurrent requests.

**Nulls and UNIQUE:** how DBMSs treat multiple null values inside a unique constraint varies across database engines and may have options. If email is mandatory, combine `NOT NULL` with `UNIQUE` rather than relying on default null handling.

### 3.3. Foreign key: ensuring referenced rows actually exist

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_order_customer")
    )
    private Customer customer;
}
~~~

A DB foreign key guarantees every non-null `customer_id` references a valid customer row. `optional = false` and `nullable = false` describe mapping/DDL metadata, while the live schema must actually enforce the constraint and NOT NULL column. Annotations do not automatically repair legacy databases.

Foreign keys not only prevent orphan references; they also define behavior on parent deletion or key updates via `ON DELETE`/`ON UPDATE` per DBMS. Hibernate cascades are an ORM entity-lifecycle mechanism, not synonymous with FK constraints or `ON DELETE CASCADE`.

### 3.4. Check constraint: validating conditions on a single row

For example, quantity must be positive and discount within a valid range:

~~~sql
create table order_items (
    id bigint primary key,
    quantity integer not null,
    discount_percent numeric(5,2) not null,
    constraint ck_item_quantity_positive
        check (quantity > 0),
    constraint ck_item_discount_range
        check (discount_percent >= 0
           and discount_percent <= 100)
);
~~~

Hibernate has a dedicated `org.hibernate.annotations.Check` annotation in supporting versions:

~~~java
import org.hibernate.annotations.Check;

@Entity
@Table(name = "order_items")
@Check(
    constraints = "quantity > 0 and discount_percent between 0 and 100"
)
public class OrderItem {
    @Id
    private Long id;

    @Column(nullable = false)
    private int quantity;

    @Column(name = "discount_percent", nullable = false)
    private BigDecimal discountPercent;
}
~~~

`@Check` is Hibernate-specific, whereas `CHECK` is a SQL constraint. When schemas are managed via Flyway/Liquibase, create constraints in migrations and keep mappings aligned. `CHECK` normally evaluates expressions on **the single row being inserted/updated**; it is not a portable tool to run `COUNT(*)` across other tables or sum multiple rows.

Also watch SQL's three-valued logic: CHECK expressions usually pass when evaluating to UNKNOWN due to NULL, depending on DBMS rules. If a column is required, declare `NOT NULL` explicitly.

### 3.5. Exclusion constraints and specialized indexes

A rule "two bookings for the same room must not overlap in time" is not merely checking `start_at < end_at` on one row. It compares one row's time range against many other rows.

PostgreSQL supports **exclusion constraints** with range operators; conceptual example:

~~~sql
-- PostgreSQL-specific; requires appropriate extension/operator class.
create extension if not exists btree_gist;

alter table room_bookings
add constraint ex_room_booking_no_overlap
exclude using gist (
    room_id with =,
    tstzrange(start_at, end_at, '[)') with &&
)
where (status = 'CONFIRMED');
~~~

This constraint rejects two confirmed rows with the same `room_id` and overlapping time ranges. This is a PostgreSQL-specific feature; verify versions, extensions, and column types — you cannot copy this SQL verbatim across all DBMSs.

If your DBMS lacks exclusion constraints, use suitable locking/transaction mechanisms or an alternative model like a slot table with unique keys. Checking overlaps purely in Java suffers the same race condition as the capacity problem.

## 4. Why is check-then-act unsafe?

A common service pattern:

~~~java
@Transactional
public void registerEmail(String email) {
    if (accountRepository.existsByEmail(email)) {
        throw new EmailAlreadyUsedException(email);
    }

    accountRepository.save(new Account(email));
}
~~~

The code is readable and helpful for returning errors early, yet does not guarantee uniqueness under concurrency:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: SELECT exists(email) → false
    B->>DB: SELECT exists(email) → false
    A->>DB: INSERT account(email)
    B->>DB: INSERT account(email)
    A->>DB: COMMIT
    B->>DB: COMMIT
    Note over DB: Without UNIQUE, email duplicates
~~~

If the DB has a unique constraint, one insert succeeds; the other is rejected. The application can catch the failure at the transaction boundary and translate it into "email already in use."

**Pre-constraint checks remain useful** for user-friendly feedback and avoiding wasted work. Yet the unique constraint is what enforces the invariant when two requests both pass the check.

### 4.1. Distinguishing business validation from database guarantees

~~~java
@Transactional
public void registerEmail(String email) {
    if (email == null || email.isBlank()) {
        throw new IllegalArgumentException("Email is required");
    }

    // Early check provides clear feedback.
    if (accountRepository.existsByEmail(email)) {
        throw new EmailAlreadyUsedException(email);
    }

    accountRepository.save(new Account(email));
}
~~~

The service should still validate format, normalize email per domain rules, and verify authorization. The DB unique constraint ensures no two rows violate the defined key. Ensure consistent **normalization**: if the domain treats `User@Example.com` and `user@example.com` as identical, the constraint must cover the normalized representation or use an appropriate collation/expression index. A unique constraint on raw text may not match business equality.

### 4.2. On constraint violations, errors may surface only at flush/commit

Hibernate might not send `INSERT` at `save`/`persist`. SQL is usually sent at flush or commit, though IDENTITY generators or specific operations can force earlier execution. Therefore:

~~~java
try {
    service.registerEmail(email);
} catch (DataIntegrityViolationException ex) {
    // Handle outside the appropriate transaction boundary.
}
~~~

Actual catching depends on Spring transaction proxies and repositories. Never swallow a constraint exception inside a transaction and keep using the same persistence context; after a write failure, the transaction may be rollback-only and the Session should not be reused.

## 5. Multi-row invariant: total reservations within capacity

This is a classic case where a simple CHECK is insufficient.

### 5.1. Table model

~~~sql
create table rooms (
    id bigint primary key,
    capacity integer not null,
    reserved_count integer not null default 0,
    constraint ck_room_capacity_nonnegative
        check (capacity >= 0),
    constraint ck_room_reserved_within_capacity
        check (reserved_count >= 0
           and reserved_count <= capacity)
);

create table reservations (
    id bigint primary key,
    room_id bigint not null references rooms(id),
    guest_name varchar(120) not null,
    status varchar(20) not null
);
~~~

CHECK on `rooms` ensures `reserved_count` never exceeds `capacity` **on that rooms row**. It does not prove `reserved_count` equals the actual reservation count. That cross-table invariant requires synchronized update procedures, triggers, or another model.

If every request only runs:

~~~sql
select count(*)
from reservations
where room_id = :roomId
  and status = 'ACTIVE';
~~~

and then inserts if count is below capacity, two transactions can still both observe the last open spot. Checking and claiming a spot must be **serialized or made atomic**.

### 5.2. Approach A: lock the parent row before checking and writing

In Hibernate/JPA, you can lock the `Room` row with a pessimistic write lock:

~~~java
import jakarta.persistence.LockModeType;
import jakarta.persistence.EntityManager;
import jakarta.transaction.Transactional;

@Transactional
public void reserve(long roomId, String guestName) {
    Room room = entityManager.find(
        Room.class,
        roomId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (room == null) {
        throw new RoomNotFoundException(roomId);
    }

    long activeCount = entityManager.createQuery(
        "select count(r) from Reservation r " +
        "where r.room.id = :roomId and r.status = :status",
        Long.class
    )
    .setParameter("roomId", roomId)
    .setParameter("status", ReservationStatus.ACTIVE)
    .getSingleResult();

    if (activeCount >= room.getCapacity()) {
        throw new RoomFullException(roomId);
    }

    entityManager.persist(
        new Reservation(room, guestName, ReservationStatus.ACTIVE)
    );
}
~~~

`Room`, `Reservation`, enum, and exception are illustrative domain types. Spring projects usually import `org.springframework.transaction.annotation.Transactional`; the JTA annotation import above is just to highlight transaction boundaries — pick the exact API matching your runtime.

Idea:

1. Every request locks the same `rooms(id)` row.
2. The second transaction must wait until the first releases the lock.
3. The first transaction counts, inserts the reservation, and commits.
4. Only then does the second acquire the lock, read committed state, and recount.
5. If capacity is full, the second request rejects.

**Critical condition:** all reservation write paths must follow the convention of locking the same parent row **before** counting/writing. If a batch job or another app inserts directly without locking the room, the invariant can still be broken. Locking a parent row is an **application-level concurrency protocol**, not an automatic DB-level aggregate constraint.

When locking multiple rooms, acquire locks in consistent ID order to reduce deadlocks. Handle lock timeouts/deadlocks via fresh transactions and bounded retries if business rules allow.

### 5.3. Approach B: optimistic locking on the aggregate row

Another option is holding a counter on `Room` and using `@Version`:

~~~java
@Entity
@Table(name = "rooms")
public class Room {
    @Id
    private Long id;

    @Column(nullable = false)
    private int capacity;

    @Column(name = "reserved_count", nullable = false)
    private int reservedCount;

    @Version
    private long version;

    public boolean hasSpace() {
        return reservedCount < capacity;
    }

    public void reserveOne() {
        if (!hasSpace()) {
            throw new IllegalStateException("Room is full");
        }
        reservedCount++;
    }

    public int getCapacity() { return capacity; }
    public int getReservedCount() { return reservedCount; }
}
~~~

Inside the transaction:

~~~java
@Transactional
public void reserve(long roomId, String guestName) {
    Room room = entityManager.find(Room.class, roomId);

    if (room == null) {
        throw new RoomNotFoundException(roomId);
    }

    room.reserveOne();
    entityManager.persist(new Reservation(room, guestName));
}
~~~

Two transactions both load `Room` version 4 and increment the counter from 9 to 10. On commit, both attempt to update the same row with the old version predicate. One succeeds and increments version; the other matches zero rows and hits an optimistic-lock conflict. The entire failed transaction must roll back, including its reservation insert.

This approach requires **every operation changing reservation counts to update the same Room row** and version. Simply counting child rows without dirtying the parent means `@Version` on Room cannot protect the invariant.

After an optimistic-lock conflict, if retrying is permitted, open a new transaction, reload Room/version, and re-check conditions. Never retry using the failed entity/context.

### 5.4. Approach C: atomic conditional update

A single SQL statement can combine the capacity check with the counter update:

~~~sql
update rooms
set reserved_count = reserved_count + 1,
    version = version + 1
where id = :roomId
  and reserved_count < capacity;
~~~

If the updated row count is 1, a spot was claimed; if 0, the room does not exist or is full. The UPDATE is atomic in the DBMS: two requests cannot both succeed on the last spot once capacity is reached.

Then insert the reservation in the **same transaction**:

~~~text
BEGIN
  UPDATE rooms ... WHERE reserved_count < capacity
  if updateCount != 1: report room full
  INSERT reservations(...)
COMMIT
~~~

If the child insert fails, rollback also undoes the counter increment. If running bulk/native updates inside a Hibernate persistence context that already loaded Room, the Room entity may hold stale counter/version values because bulk DML does not auto-sync managed state. Flush before the statement and clear/refresh or avoid holding stale entities in the context, per your integration design.

This counter still has a secondary invariant: `reserved_count` must match active reservation rows. Enforce this by routing all create/cancel/reactivate operations through the same transaction protocol, or using appropriate triggers/stored procedures. If non-application write paths cannot comply, consider a slot/constraint model instead.

### 5.5. Approach D: modeling seats as individual slots with unique keys

If a room has 10 numbered seats from 1 to 10, you can pre-create 10 slot rows:

~~~sql
create table room_slots (
    room_id bigint not null references rooms(id),
    slot_number integer not null,
    reservation_id bigint unique,
    primary key (room_id, slot_number)
);
~~~

Only one slot row exists per room/seat pair. Two requests claiming seat 5 cannot create two slot rows with the same PK. When updating `reservation_id` from null, a conditional statement can be used:

~~~sql
update room_slots
set reservation_id = :reservationId
where room_id = :roomId
  and slot_number = :slotNumber
  and reservation_id is null;
~~~

Only one transaction can successfully update the open slot. This **models the invariant via data structure**, rather than counting a row set. It fits when the domain genuinely has discrete slots/resources; not every numeric capacity should be converted into slot rows.

## 6. Why doesn't `@Version` on one entity protect every invariant?

`@Version` supports optimistic locking for **the versioned row/entity**. It does not automatically enforce all aggregate rules.

For instance, a room has capacity 10 and two transactions add two separate reservations. If each transaction only inserts a `Reservation` without updating `Room`, both can commit because neither touches the same row/version.

~~~text
Room#7 (capacity=10, version=4)
Active reservations = 9

Tx A: reads count=9, inserts Reservation#A
Tx B: reads count=9, inserts Reservation#B

Two transactions write two different Reservation rows.
No Room update => Room.version stays unchanged.
~~~

**Version works only when contending operations actually update/check the same entity version.** For an invariant tied to an aggregate root, you can force all child edits through a root/counter update or root lock. This is an architectural convention that must be applied uniformly.

### 6.1. When is optimistic locking enough?

- All relevant changes update the same versioned row.
- Transactions handle conflicts by rolling back and reloading state.
- No non-ORM write path bypasses version.
- The invariant can be expressed via the loaded and updated aggregate state.

### 6.2. When are DB constraints or stronger isolation needed?

- Multiple applications/scripts write concurrently.
- Unique/foreign-key rules can be expressed via constraints.
- Invariants span multiple rows with no shared aggregate root to version.
- Write skew is possible even though each transaction updates separate rows.
- Protection is needed even when application code has bugs.

## 7. Isolation levels, write skew, and phantom rows

Transaction isolation defines which changes a transaction can observe from others. Stronger levels prevent certain anomalies, though not every DBMS implements them identically.

| Isolation level (common name) | High-level concept | Notes |
| --- | --- | --- |
| READ UNCOMMITTED | May permit dirty reads in supporting engines | Many DBMSs do not implement it literally or behave differently |
| READ COMMITTED | Each statement reads committed data per DBMS rules | Two statements in one transaction can see different snapshots |
| REPEATABLE READ | Preserves repeatability of reads per DBMS semantics | Not every implementation prevents phantoms/write skew |
| SERIALIZABLE | DBMS aims for equivalence to a serial schedule | May abort transactions; application must handle serialization failures/retries |

### 7.1. Write skew

A ward has a rule that at least one doctor must be on call. Doctors A and B are both on call; each transaction reads two doctors active. Transaction A turns off A's shift; transaction B turns off B's shift. The two transactions update **two different rows**, so optimistic versions on individual doctors detect no conflict. The result leaves zero doctors on call.

This is write skew. It can be solved by:

- Placing the invariant on a shared aggregate/root row and versioning/locking that row.
- Using appropriate range locks before reading/writing.
- Using SERIALIZABLE if the DBMS/driver supports required semantics, and handling aborted transactions.
- Modeling state so unique/check constraints enforce it.
- Using stored procedures/triggers if the invariant must be enforced centrally in the DB.

Never pick SERIALIZABLE merely because its name sounds "safest"; evaluate lock contention, retry rates, query plans, and DBMS implementation details. A SERIALIZABLE transaction can still fail and require restarting from scratch in a fresh transaction.

### 7.2. Phantom rows

One transaction counts active reservations. Another inserts a new matching row. The new row is a **phantom** relative to the first query's result set.

Locking an existing reservation row does not necessarily prevent inserting a new row. You need to lock a shared parent row, use DBMS-supported range/predicate locking, SERIALIZABLE, constraints, or another model. Never assume `PESSIMISTIC_WRITE` on an arbitrary entity locks all future rows matching a query predicate.

## 8. Pessimistic locking in Hibernate/JPA

JPA offers `LockModeType.PESSIMISTIC_READ` and `PESSIMISTIC_WRITE`. Hibernate translates them into dialect/DBMS-appropriate locking, typically using SQL like `SELECT ... FOR UPDATE` when supported.

~~~java
Room room = entityManager.find(
    Room.class,
    roomId,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

The lock is held per transaction and the DBMS determines blocking/timeout policies. It is useful when multiple transactions must synchronize through a shared guard row.

### 8.1. Locking one row does not lock the entire invariant

If the invariant is "no two bookings with overlapping time intervals," locking an existing booking might not block a new booking for the same interval. Without a shared guard row, two transactions can both see zero conflicting bookings.

You can lock the resource/room row before checking overlaps and require all booking operations to obey the same protocol. Or use exclusion constraints/serializable depending on the DBMS. Choose based on how thoroughly you control all writers.

### 8.2. Lock timeouts and deadlocks

When a lock cannot be acquired within the deadline, Hibernate/JPA can raise a lock timeout or related exception; DBMS-detected deadlocks can also abort transactions. After a transaction failure, roll back and discard the affected persistence context. If retrying, use a new transaction, backoff, and bounded attempts.

If an operation locks multiple rows, keeping a consistent lock order (e.g., ascending ID) reduces deadlocks. Keep transactions short; avoid waiting on users or calling external HTTP services while holding DB locks whenever unnecessary.

## 9. Composite constraints and business invariants

### 9.1. Composite unique constraints

Each product has at most one inventory row per warehouse:

~~~sql
alter table warehouse_stock
add constraint uk_stock_warehouse_product
unique (warehouse_id, product_id);
~~~

This naturally enforces the invariant "at most one row per key pair." In Hibernate, use `@Table(uniqueConstraints = ...)` for DDL generation if Hibernate creates schemas; production migrations should remain the schema source of truth.

### 9.2. Conditional unique indexes (partial/filtered unique indexes)

A user has at most one active login session per device:

~~~sql
-- PostgreSQL-specific partial unique index.
create unique index uq_active_device_session
on device_sessions(user_id, device_id)
where status = 'ACTIVE';
~~~

This index applies only to rows with status ACTIVE. SQL Server has filtered indexes and other DBMSs have their own mechanisms; this is not portable JPA syntax. Ordinary `@UniqueConstraint` annotations cannot express partial index predicates. Create via migrations and test on the target DBMS.

### 9.3. No-overlap constraints

For room schedules, `CHECK(start_at < end_at)` only validates each interval individually. It does not ensure intervals do not overlap other rows. You need an exclusion constraint, locking a resource row before overlap queries, or DBMS-supported SERIALIZABLE/predicate locking.

### 9.4. Order totals and line items

The invariant `order.total = sum(order_items.line_total)` spans multiple rows/tables. A `CHECK` on `orders.total` cannot simply query the child table in standard SQL. Options:

- Compute total in the application when line items change and update `orders.total` inside the same transaction.
- Use triggers/stored procedures to keep totals synced at the DB if all writers must obey.
- Do not store total; compute via query at read time if performance allows.
- Use materialized/derived data with refresh and reconciliation processes.
- Use aggregate root lock/version to serialize line-item edits.

If storing a precomputed total, ensure every add, edit, and delete of items updates the total in the same transaction. A batch import bypassing the service can cause totals to drift without DB-side protection.

## 10. Does declaring constraints in Hibernate guarantee the database has them?

Not necessarily. Distinguish **mapping metadata**, **DDL generation**, and **the live schema**.

| Declaration | Mapping/DDL meaning | What must be verified |
| --- | --- | --- |
| `@Column(nullable = false)` | Describes non-null column | Does the real column have NOT NULL? |
| `@Column(unique = true)` | Suggests single-column unique constraint for schema generation | Does the real constraint/index exist and match normalization? |
| `@Table(uniqueConstraints = ...)` | Describes multi-column unique constraint for DDL | Did migrations create exact column order/names? |
| `@JoinColumn(foreignKey = ...)` | Describes FK for schema creation | Does the real DB have the FK enabled/validated? |
| Hibernate `@Check` | Describes check constraint in schema generation | Do migrations and DBMS enforce the matching expression? |
| `@Version` | ORM optimistic locking metadata | Do all write paths respect version? Do bulk/native SQL bypass it? |

When using Flyway/Liquibase, migrations own the schema. Adding annotations to entities does not automatically modify an existing production database unless a matching schema update runs and is permitted. Do not rely on `hbm2ddl.auto=update` in place of complex migrations.

### 10.1. Constraints can exist in an unvalidated state

Some DBMSs allow creating constraints without validating legacy data upfront and validating later; syntax and semantics vary. For example, PostgreSQL supports `NOT VALID` on constraints like FK/CHECK, followed by `VALIDATE CONSTRAINT`. An unvalidated constraint does not prove old data is clean; track migrations and constraint validation status explicitly.

## 11. Handling constraint violations in Hibernate

A `persist` call may not emit SQL immediately. Constraint violations can surface when:

- Hibernate emits early insert/update to fetch generated IDs.
- `flush()` is called explicitly.
- A query triggers auto-flush per flush mode.
- Transaction commit triggers flush.

Example:

~~~java
@Transactional
public void createAccount(String email) {
    Account account = new Account(email);
    entityManager.persist(account);
    // UNIQUE error may occur later at flush/commit.
}
~~~

If you need to catch errors at the service boundary or return errors immediately, you can intentionally call `entityManager.flush()`, though **it does not commit the transaction**. Constraints are still checked by the database.

Once the DB rejects SQL/flush, the transaction may be rollback-only/aborted and the Session unfit for reuse. To handle:

1. Let the transaction end with rollback.
2. Close/discard the affected persistence context per transaction management.
3. Classify the constraint by name, SQLState/vendor code, or cause chain.
4. Translate into an appropriate business message (e.g., email already exists) if it is an expected outcome.
5. If a retry makes sense, start a new transaction and persistence context, reload data, and recompute conditions.

**Never swallow a constraint exception and keep writing other entities inside the same transaction/session** as if the failing row vanished from the action queue.

### 11.1. Do not use exception message strings as contracts

A `ConstraintViolationException` can represent FK, UNIQUE, CHECK, or NOT NULL. Spring may wrap it in `DataIntegrityViolationException`; JPA/Hibernate may wrap it in `PersistenceException` and `SQLException`. Exception classes and messages vary by integration/driver/DBMS.

To classify reliably, give constraints stable names in migrations and inspect cause chains/SQLStates. Never expose internal table names or full SQL to clients.

### 11.2. Distinguish DB constraints from Bean Validation

`jakarta.validation.ConstraintViolationException` from Bean Validation (e.g., `@NotNull`, `@Size`) is a Java-layer object validation error. `org.hibernate.exception.ConstraintViolationException` is a database/JDBC constraint error translated by Hibernate. They differ in origin and timing.

Bean Validation gives early feedback; database constraints protect data from race conditions and external writers. Never use one to replace the other.

## 12. Transactions and constraints: who is responsible for what?

An invariant should be protected within a clearly bounded transaction. For example, transferring money between two accounts:

~~~text
BEGIN
  debit account A
  credit account B
  write transfer record
COMMIT
~~~

If crediting or writing the transfer record fails, rollback must undo the debit in the same transaction. `CHECK(balance >= 0)` on each account prevents negative balances if every update passes the DB constraint. Yet preserving the sum across both accounts still depends on the transaction and transfer logic: the database does not automatically know two rows represent two halves of one transfer.

### 12.1. Conditional updates instead of read-then-write

Deducting money without allowing negative balances:

~~~sql
update accounts
set balance = balance - :amount,
    version = version + 1
where id = :accountId
  and balance >= :amount;
~~~

If update count is 0, the account may not exist or balance is insufficient. The conditional update prevents read-then-deduct races. Pair with `CHECK(balance >= 0)` to guard the invariant in the DB across all write paths sharing the schema.

For transfers, update both accounts inside **one transaction**, handle equal IDs, lock/update in stable order, and write the transfer record. If using native SQL/bulk updates beneath Hibernate, manage stale persistence context state and versions explicitly.

### 12.2. Transaction atomicity does not automatically prevent all races

A transaction ensures a group of operations commits or rolls back atomically. Yet two atomic transactions can still break an invariant together without adequate isolation/locking/constraints. Never conclude "because `@Transactional` is present, unique/FK/locking are unnecessary."

## 13. Triggers and stored procedures: when standard constraints fall short

Some invariants genuinely span multiple tables or aggregations. When all writers must be protected and the DBMS cannot express the rule via unique/check/FK/exclusion constraints, options include:

- **Triggers:** run on insert/update/delete to validate or sync related data.
- **Stored procedures:** encapsulate mutations and invariants in a controlled DB API with restricted privileges.
- **Aggregate guard row/counter:** every edit locks the same row to serialize.
- **Reconciliation jobs:** detect residual drift and alert/repair per workflow.

These carry trade-offs:

- DB-resident logic can be harder to share/test if supporting multiple DBMSs.
- Triggers can cause hidden side effects and make Hibernate SQL harder to predict.
- Trigger ordering, deadlocks, and recursion must be controlled.
- Counters/denormalized aggregates require every write path to update accurately.
- Reconciliation detects problems after data went wrong; it does not replace synchronous protection when invariants must always hold.

Prefer simple declarative constraints first. Use triggers/procedures only when invariants truly require them and someone owns maintaining DB logic.

## 14. Modeling data so constraints become simpler

Sometimes the best fix is reshaping the data model.

For instance, "one active booking per person per resource" can use a partial unique index. "One booking per seat" can use a slot table with a composite PK. "Room capacity of N" can use an atomically updated counter/guard row.

| Hard-to-express invariant | Modeling change that helps |
| --- | --- |
| Total reservations within capacity | Store counter on room with `CHECK (reserved_count <= capacity)`; or slot model |
| No duplicate active resource allocation | Partial/filtered unique index on status |
| No overlapping times | Exclusion constraint or lock resource before checking |
| Parent must have at least one child | Transactional aggregate creation, trigger, or explicit parent state |
| Order total equals sum of items | Update aggregate total in same transaction or compute on read |
| Prevent two sessions claiming the same resource | Use row/slot with unique key for atomic claiming |

Not every invariant must be checked by recounting a table. Whenever state can be represented by a unique key or guard row, concurrency protection becomes far clearer.

## 15. Testing invariants under concurrent load

A sequential test can pass forever while production hits races. Test behavior with multiple independent transactions:

- Use a real database or the same DBMS as production when constraints/isolation are engine-specific.
- Open multiple separate transactions/sessions and run contending operations concurrently.
- Use barriers/latches to control when transactions read and write, avoiding tests that accidentally run sequentially.
- Verify committed row counts and actual invariants, not just exceptions.
- Verify retry/rollback, transaction outcomes, and persistence context state after errors.
- Repeat tests enough times in a suitable environment to observe deadlocks/timeouts/serialization failures.
- Cover non-Hibernate writers if the system has batches, integrations, or admin scripts.

Conceptual unique-email test: launch two transactions with the same email; expect **only one** row to commit, while the other hits a unique error or handles the duplicate cleanly. With capacity 10, fire many concurrent requests; after all finish, count active reservations and assert at most 10. Tests must genuinely run transactions on independent connections to induce real concurrency.

**Never just mock repositories** and conclude DB constraints work. Mocks do not enforce unique/FK/check/indexes or simulate isolation and locking behavior.

## 16. Common mistakes when designing invariants

| Misconception | Truth to remember |
| --- | --- |
| "I called existsBy... before insert, so duplicates cannot happen." | Two transactions can both see absent; unique constraint is needed |
| "`@Transactional` stops two requests from double-booking." | Atomicity does not serialize check/write; locks, constraints, or atomic updates are needed |
| "`@Version` on children protects total child count." | Version only protects checked rows/entities; adding two distinct children without updating parent causes no conflict |
| "`CHECK` can COUNT rows in another table." | Standard CHECK evaluates row-level expressions; cross-row aggregates need another mechanism |
| "FK cascade and JPA `CascadeType.REMOVE` are identical." | DB referential actions and ORM entity lifecycle are two distinct mechanisms |
| "`@UniqueConstraint` annotation fixes the production schema automatically." | Only describes mapping/DDL generation; live schema/migrations must be managed |
| "Catch `DataIntegrityViolationException` and continue the same transaction." | Transaction may be rollback-only; end the unit of work and use a fresh scope |
| "`SERIALIZABLE` never fails." | DBMS may abort to preserve serializability; applications must handle retries |
| "Locking an arbitrary row prevents phantom inserts." | Lock scope and DBMS semantics must match the invariant |
| "A counter on parent automatically equals child count." | All writers must update synchronously or use triggers/procedures |
| "Successful flush means transaction committed." | Flush sends DML; commit completes the transaction |
| "Reconciliation jobs replace constraints." | Reconciliation detects/repairs drift; windows of invalid data can still occur |

## 17. Workflow for choosing an invariant-protection mechanism

1. **Write the invariant in one precise sentence.** Specify scope: row, key pair, tenant, aggregate, time range, or whole table.
2. **Clarify valid conditions and null semantics.** E.g., "unique email after normalization" differs from "unique raw email text."
3. **Pick declarative constraints first.** PK, FK, NOT NULL, UNIQUE, CHECK, or exclusion constraints if supported by the DBMS.
4. **If a cross-row invariant cannot be expressed as a simple constraint, pick a concurrency protocol.** Guard row, pessimistic lock, aggregate optimistic version, atomic conditional update, or SERIALIZABLE.
5. **Ensure every writer complies.** ORM, native SQL, batch imports, triggers, other services, and admin tools.
6. **Set proper transaction boundaries.** Changes forming one invariant must commit/roll back in the same business unit whenever possible.
7. **Handle errors at transaction boundaries.** Classify constraint/lock/serialization exceptions; roll back and discard failed persistence contexts; retry in a new transaction when valid.
8. **Clean legacy data before adding constraints.** Check duplicates, orphan references, nulls, overlapping ranges, and counter drift.
9. **Test concurrency on the real DBMS.** Use multiple connections/sessions and verify final state.
10. **Monitor and reconcile.** Log constraint names/SQLStates, retry rates, deadlocks, and key invariant metrics.

## 18. Three scenarios to apply

### Scenario A — Account emails must not duplicate

Use service validation/normalization for friendly error messages; use a unique constraint on the normalized value to protect concurrency. If two requests register simultaneously, one succeeds and the other turns the unique violation into "email already in use." Do not retry the identical insert endlessly.

### Scenario B — A room with finite capacity

Do not simply count reservations and insert. Choose a protocol: lock the Room row before counting; increment a counter with `@Version`; atomic conditional update; or a slot model. Keep claiming capacity and inserting the reservation in the same transaction. All cancellation/modification paths must update counters/slots per rules.

### Scenario C — Schedules must not overlap

A per-row CHECK only verifies `start < end`. If the DBMS supports exclusion constraints, use one to prevent overlapping ranges. Otherwise, lock a resource/room guard row before querying overlaps and inserting, with all writers obeying the protocol; consider stronger isolation and retries when the DB aborts transactions.

## 19. Self-check exercises

1. Two requests both call `existsByEmail` and receive false. Which mechanism ensures at most one account exists with that email?
2. Why does `CHECK(reserved_count <= capacity)` not guarantee `reserved_count` equals the active reservation count in the child table?
3. A `Room` entity has `@Version`, yet booking only inserts two different `Reservation` entities. Why might Room's version fail to detect the race?
4. If every reservation operation locks the same Room row before counting/inserting, what condition must hold for the protocol to stay safe?
5. When using a native atomic update to increment a counter, why might the persistence context need refresh/clear?
6. Does `CHECK (start_at < end_at)` prevent two separate booking rows from overlapping in time? Which constraint/mechanism is needed?
7. Why does `@Transactional` not make unique constraints redundant?
8. When SERIALIZABLE aborts a transaction, why must the retry re-run the entire unit of work in a new context?
9. Distinguish an FK constraint from `CascadeType.REMOVE`.
10. When multiple non-Hibernate writers share a database, why are DB constraints even more critical?

**Hints:** (1) UNIQUE; (2) CHECK inspects only the Room row, not counting child rows; (3) neither updates the shared versioned row; (4) every writer locks the same guard row, holds locks until commit, and uses proper transactions; (5) bulk/native DML bypasses managed state; (6) exclusion constraint or locking/serializable protocol; (7) two transactions can still both check and insert; (8) the old transaction/context is aborted; (9) FK protects referential integrity in the DB, cascade REMOVE propagates entity lifecycle in the ORM; (10) DB constraints apply centrally to all writes governed by the schema.

## 20. References

- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): entity mappings, schema generation, locking, transactions, and optimistic locking.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `@Version`, lock modes, transactions, and entity lifecycle.
- [PostgreSQL Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): primary keys, unique, foreign keys, check, and exclusion constraints; consult corresponding documentation for syntax/features in other DBMSs.
- [PostgreSQL Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): serialization anomalies, isolation, and serialization failures.

**Core principle:** invariants must be enforced at the exact scope of the data involved. Java validation explains rules; transactions group changes; locking/isolation coordinate contending transactions; and database constraints protect expressible states against every writer. For aggregate invariants spanning multiple rows, design explicit guard rows, atomic counters, exclusion/unique constraints, or transaction protocols, and ensure every write path obeys them.
