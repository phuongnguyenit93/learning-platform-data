# Boundary of Responsibilities Between JPA and the Database

In a Java application using an ORM, developers work with objects, yet data ultimately resides in relational database tables. **JPA (Jakarta Persistence) standardizes how an application maps, queries, and manages persisted objects; the database is responsible for storing data, executing SQL, enforcing constraints, and guaranteeing the transactional properties supported by the DBMS.** Properly distinguishing these two scopes is foundational to designing systems that are consistent, maintainable, and performant.

For example, calling `entityManager.persist(customer)` does not mean the record has been durably persisted. At that moment, the object may only have been placed into the *persistence context*. The JPA provider will decide when to emit SQL in accordance with the specification and configuration; the database receives the SQL, checks constraints, processes the transaction, and only confirms a commit when the transaction completes.

## 1. Big picture: boundaries between layers

Before dividing responsibilities, distinguish the **JPA specification** from the **JPA implementation provider** (*persistence provider*):

- **JPA / Jakarta Persistence** is the specification and set of standard APIs and annotations, such as `@Entity`, `@Id`, `EntityManager`, JPQL, and `@Version`.
- **Persistence provider** such as Hibernate ORM or EclipseLink implements the JPA contract: tracking entities, managing the persistence context, generating SQL statements, reading results, and mapping them into objects.
- **JDBC and driver** provide the SQL communication channel to the database in many JPA deployment models.
- **Database management system (DBMS)** such as PostgreSQL, MySQL, or Oracle executes SQL statements, stores data, manages locks, transactions, constraints, and query optimization.
- **Java application** decides business rules, units of work, when to call APIs, error-handling policies, and how results are used.

~~~text
      JAVA APPLICATION
  Business logic, use cases, transaction boundaries
                  |
                  v
      JPA: STANDARD CONTRACT
      @Entity, EntityManager, JPQL
                  |
                  v
    PERSISTENCE PROVIDER
    Mapping, managed state,
    dirty checking, SQL generation
                  |
                  v
         JDBC / DRIVER
                  |
                  v
           DATABASE
    SQL execution, data pages, indexes,
    constraints, isolation, commit
~~~

This is a **responsibility flow** diagram, not a claim that the JPA specification itself is a separate running process. The application calls standardized APIs; the provider implements those APIs and communicates with the database.

One design decision often involves multiple layers simultaneously. For instance, `@Version` describes an optimistic locking strategy at the JPA layer; the provider uses the version value in a conditional UPDATE statement; the database executes that UPDATE atomically; the application chooses whether to return a conflict error or retry.

## 2. Responsibility division table

| Concern | JPA and provider are responsible for | Database is responsible for |
| --- | --- | --- |
| Data mapping | Describing entities, properties, relationships, data types, and value conversions | Containing tables, columns, keys, physical data types |
| Identity | Associating `@Id` values with entity identity in the persistence context; coordinating key generation | Enforcing primary/unique keys per schema; optionally generating identity or sequence values |
| Querying | Providing JPQL/Criteria, generating SQL, binding parameters, mapping results | Parsing, optimizing, executing SQL, using indexes, and returning data |
| Change tracking | Managing the managed state, dirty checking, emitting INSERT/UPDATE/DELETE when needed | Performing actual write operations on data |
| Data validity | Mapping metadata and optionally integrating with Bean Validation or business checks | Enforcing NOT NULL, UNIQUE, FOREIGN KEY, CHECK, and data types per schema |
| Transactions | Providing transaction APIs/integration, deciding flush timing, and invoking commit/rollback via infrastructure | Guaranteeing atomicity, isolation, durability, and locking mechanisms per DBMS capabilities |
| Concurrent access | Providing `@Version`, lock modes, and lock request APIs | Executing conditional SQL, row locks, isolation levels, detecting deadlocks/conflicts |
| Caching | Persistence context serves as scoped first-level cache; second-level cache is a provider option | Buffer cache, page cache, and DBMS data access optimizations |
| Schema | Having metadata and optional DDL generation when configured | Owning the actual schema and executing DDL, constraints, indexes |
| Recovery and backup | Not JPA's job | Backup, recovery, WAL/redo logs, replication mechanisms depending on DBMS |
| Cross-service consistency | Application organizes workflows and transactions within supported scope | A database transaction manages resources within its scope; distributed transactions need extra infrastructure |

**Design rule:** a feature described by JPA does not necessarily exist in the database. Annotations are part of the mapping model; the **live schema** governs the actual physical constraints.

## 3. From Java method to row: what does a write command pass through?

Suppose a `Customer` object is mapped to the `customers` table. An operation adding a customer can follow this sequence:

~~~text
Application             JPA provider                    Database
    |                         |                             |
    | begin transaction       |                             |
    |------------------------>|-------- BEGIN (logical) --->|
    | persist(customer)       |                             |
    |------------------------>| mark managed                |
    |                         | schedule INSERT             |
    |                         |                             |
    | flush / before commit   |                             |
    |------------------------>| INSERT INTO customers ...  |
    |                         |---------------------------->|
    |                         |                     check constraints
    |                         |<---------- result ----------|
    | commit                  |                             |
    |------------------------>|----------- COMMIT --------->|
    |                         |<--------- result -----------|
    |<----- success/error ----|                             |
~~~

This is a typical progression, **not a fixed SQL emission schedule**. Depending on key generation strategy, flush mode, JPA provider, and circumstances, INSERT may be sent to the DB during `persist`, during `flush`, when running a query, or before `commit`.

Three moments must be distinguished:

1. **`persist(entity)`:** moves a new entity to the managed state; the provider schedules the necessary write work. You cannot conclude the transaction has committed.
2. **`flush()`:** asks the provider to synchronize pending persistence context changes with the database. SQL may be executed, constraint errors may occur, yet the transaction is still not necessarily finished.
3. **`commit()`:** requests completing the transaction successfully. The database confirms the commit outcome; if an error arises, the transaction is not considered successful. Some deferred constraints are checked only at transaction end.

Example:

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();
    em.persist(customer);
    em.flush();  // May emit SQL and throw an error right here.
    tx.commit(); // This is the step that ends the transaction.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

The example uses **an EntityManager with a RESOURCE_LOCAL transaction**. In Jakarta EE or Spring, transactions are usually coordinated by the container/transaction manager, so application code may not call `EntityTransaction` directly.

A particularly important point: **a successful flush is not synonymous with a successful commit**. SQL that already executed can still be rolled back; conflicts or connection errors can also surface at the commit stage.

## 4. Persistence context is not the database

The persistence context is the set of entities managed within a unit of work. The provider maintains entity identity in the context and tracks changes, for example:

~~~java
Customer a = em.find(Customer.class, 10L);
Customer b = em.find(Customer.class, 10L);

System.out.println(a == b); // Same managed instance within the same context.
a.setDisplayName("Nguyen An");
// If an appropriate transaction is active, the provider may emit UPDATE on flush.
~~~

This facilitates object-oriented programming, yet you must understand the limits:

- **The context stores Java state**, not a complete copy or continuously updated mirror of the entire database.
- While an entity is managed, `find` by the same key can return the in-context instance without re-reading the table.
- Another transaction, application, or stored procedure can modify data outside the current context. The provider does not automatically learn of that change.
- `refresh(entity)` can be used to request reloading state from the database in appropriate situations, while understanding its impact on unflushed changes.
- Entities removed via `detach`, `clear`, or context closure are no longer automatically tracked for changes.

Do not use the persistence context as the system-wide source of truth. **The database is where shared data across sessions and application instances lives**, governed by transactions and isolation.

### Common trap: re-querying yet still seeing stale data

Suppose:

1. Transaction A reads `Customer(id=10)` into the persistence context.
2. Transaction B updates that record and commits.
3. Transaction A calls `find(Customer.class, 10L)` again.

Transaction A may receive the managed instance with old values. The outcome depends on both JPA-layer caching and database isolation. `EntityManager.find` **is not a command forcing a fresh read of the latest database data**.

Therefore, design appropriate persistence context scopes, use locking/versioning for concurrent updates, and avoid treating a single `find` as proof that data has not changed.

## 5. Data constraints: who has the final say?

Consider the requirement: **a customer's email must not be duplicated**, and every customer must have an email.

### 5.1. JPA describes the mapping

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 320)
    private String email;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    @Version
    private long version;

    protected Customer() {
        // For JPA.
    }

    public Customer(String email, String displayName) {
        this.email = email;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
~~~

`@Column(nullable = false, unique = true)` supplies mapping metadata and can be used by the provider during **schema generation**. Do not infer that merely having this annotation means the running table actually has `NOT NULL` and `UNIQUE` constraints. Especially when the schema is created by migrations or pre-existing, declare and verify constraints in the database.

### 5.2. The database enforces constraints

Example DDL for **PostgreSQL**:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

On this table, the DBMS checks `NOT NULL`, `UNIQUE`, and `PRIMARY KEY` regardless of whether SQL comes from JPA, JDBC, an admin tool, or another application.

If two concurrent requests check "does this email exist?", both can see **not yet existing** and both try to INSERT. Pre-checking at the application layer provides friendly feedback, yet **does not eliminate the race condition**. The database `UNIQUE` constraint rejects one conflicting operation per DBMS transaction semantics and handling.

~~~text
Request A: SELECT email='a@example.com' -> not found
Request B: SELECT email='a@example.com' -> not found
Request A: INSERT email='a@example.com' -> may succeed
Request B: INSERT email='a@example.com' -> blocked/rejected by UNIQUE
~~~

The application must **catch the error appropriately, roll back the transaction, and translate it into a meaningful business result** (such as "Email is already in use"). Specific exception names and levels depend on the provider, transaction manager, and driver; do not couple the entire design to error message text from one DBMS.

### 5.3. Validation and constraints have different goals

| Mechanism | Purpose | Limitation |
| --- | --- | --- |
| Application business checks | Early feedback, context-dependent rules | Prone to race conditions; does not cover all clients |
| Bean Validation, e.g., `@NotNull`, `@Email` | Input/object validation when integrated | Does not replace physical constraints and transactions |
| JPA metadata `@Column` / `@Table` | Describes mapping, aids schema generation | Does not prove the live schema has constraints |
| Database constraints | Final validity gate for all writes going through the database | Does not express all business rules or UX |

**Recommendation:** perform checks at the application layer for good UX, and place system-wide data invariants in the database whenever expressible as constraints.

## 6. Transactions: JPA coordinates operations, the database enforces atomicity

Transactions are where responsibility boundaries are most commonly misunderstood.

**On the JPA side**, the application or container sets transaction boundaries. The provider links entity operations to that transaction, decides flushes, and translates writes into SQL.

**On the database side**, the DBMS executes the transaction with ACID properties within the bounds of the engine's guarantees and configuration:

- **Atomicity:** changes belonging to the transaction are either committed or rolled back.
- **Consistency:** data transitions from one valid state to another according to DBMS-enforced constraints; business rules outside the schema remain the application's responsibility.
- **Isolation:** concurrent transactions see and affect one another according to the isolation level and locking/MVCC mechanisms of the DBMS.
- **Durability:** committed data is protected according to durability mechanisms guaranteed by the DBMS and storage infrastructure.

JPA **does not create ACID itself by holding entities in memory**. These properties rest on the database and transaction infrastructure.

### 6.1. Transaction boundaries should follow a unit of work

For example, an order placement use case consists of:

1. Creating the order.
2. Creating order line items.
3. Updating inventory quantity in the same database.

If these steps must succeed or fail together, the application typically places them inside **one appropriate database transaction**. Individual `persist` calls do not automatically form a shared commit if the program splits them across separate transactions.

Conversely, **sending an email, calling an HTTP API, or writing to an independent database** does not automatically participate in the transaction merely because those calls sit inside the same Java method using JPA. Systems needing cross-boundary consistency typically must use appropriate mechanisms such as the outbox pattern, reliable messaging, sagas, or distributed transaction infrastructure when truly needed.

### 6.2. Isolation is not a property of the persistence context

For example, two transactions both read remaining stock as 1 and both order 1 item. Simply using `find` and mutating Java properties does not resolve contention. Update strategies, locking, or conditional SQL must be combined with the chosen isolation level and business rules.

Actual isolation levels, *non-repeatable reads*, *phantoms*, *deadlocks*, and how the DB handles contention depend on the DBMS and configuration. JPA provides APIs to request certain mechanisms; **the DBMS enforces them**.

## 7. Concurrency: `@Version` and database checking

JPA provides **optimistic locking** to detect when multiple transactions attempt to update the same entity. For example, the `Customer` entity above has:

~~~java
@Version
private long version;
~~~

Suppose both transactions A and B read a customer with `version = 7`:

~~~text
A reads: id=10, version=7
B reads: id=10, version=7
A updates -> condition version=7 matches -> version becomes 8
B updates -> condition version=7 no longer matches -> conflict
~~~

The provider may emit SQL with equivalent semantics to:

~~~sql
UPDATE customers
SET display_name = ?, version = 8
WHERE id = 10 AND version = 7;
~~~

This is a **mechanism illustration**, not a guarantee that every provider's actual SQL uses that exact syntax or version assignment. The DB executes the conditional update. When no matching row is updated, the provider detects the conflict and reports an optimistic lock error, typically via `OptimisticLockException` or a framework-wrapped exception class.

Role division here:

- JPA defines the meaning of `@Version` and optimistic locking semantics.
- The provider constructs the appropriate version-checked update statement.
- The database ensures the conditional statement executes under its concurrency mechanism.
- The application decides whether to surface the conflict, ask the user to reload, or retry a fresh transaction under a controlled policy.

**Note:** if another tool updates the table directly without obeying the version-increment rule, JPA's optimistic locking may fail to detect that update. Sharing tables across multiple systems requires consistent update conventions.

### What is pessimistic locking?

When data needs to be locked immediately upon reading or before updating, JPA provides modes such as `LockModeType.PESSIMISTIC_WRITE`:

~~~java
Customer customer = em.find(
        Customer.class,
        10L,
        jakarta.persistence.LockModeType.PESSIMISTIC_WRITE);
~~~

The provider requests locks according to DBMS capabilities. Lock wait timeouts, lock scope, deadlock risk, and error handling are heavily influenced by the database and transaction. Pessimistic locks require an appropriate transaction and typically reduce concurrency if used too broadly.

## 8. Relationships in Java and foreign keys in the database

Suppose each `OrderItem` references an `Order`:

~~~java
// Inside OrderItem entity, assuming Order is a valid entity.
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private Order order;
~~~

This is a **relationship description in the JPA model**. The provider uses it for object mapping, join construction, storing foreign key values, and deciding when to load the relationship. In the schema, we still expect the corresponding constraint:

~~~sql
ALTER TABLE order_items
ADD CONSTRAINT fk_order_items_order
FOREIGN KEY (order_id) REFERENCES orders(id);
~~~

The database FOREIGN KEY constraint protects referential integrity even when data is written outside JPA. Do not rely solely on `@ManyToOne(optional = false)` or `@JoinColumn(nullable = false)` to claim the database already has a foreign key and `NOT NULL`.

### Two kinds of cascade that can be confused

| Mechanism | Who executes it? | Meaning |
| --- | --- | --- |
| `cascade = CascadeType.REMOVE` | JPA provider | When deleting a parent entity via JPA, the remove operation can propagate to related entities per mapping |
| `ON DELETE CASCADE` | Database | When a parent row is deleted, the DBMS automatically deletes child rows per constraint |

These two mechanisms have related effects yet **are not strictly interchangeable**. They can differ in entity lifecycle, callbacks, emitted SQL, and the state of entities sitting in the persistence context. If both are used, understand their interaction and test behavior on the running provider/DBMS.

## 9. JPA generates queries; the database decides execution plans

JPQL focuses on the entity model:

~~~java
List<Customer> customers = em.createQuery(
        "SELECT c FROM Customer c "
        + "WHERE c.email LIKE :pattern ORDER BY c.id",
        Customer.class)
    .setParameter("pattern", "%@example.com")
    .getResultList();
~~~

The provider parses JPQL and emits corresponding SQL. However, **query speed is not guaranteed by JPA**. The database decides whether to use indexes or table scans, how to join, sort, and manage memory based on data statistics, index structures, actual SQL, and other conditions.

When a query is slow, inspect both sides:

1. **JPA/provider:** JPQL, fetch strategy, emitted SQL, query count, batch size, caching, pagination.
2. **Database:** execution plan (`EXPLAIN`/equivalent tool), indexes, statistics, data volume, locks, and resources.

### The N+1 problem: the intersection of two responsibilities

Suppose an application fetches a list of 100 orders, and a loop accesses `order.getCustomer().getName()`. If the customer relationship is not yet loaded and the provider lazy-loads each reference individually, **1 query for orders + many queries for customers** can occur.

~~~java
List<Order> orders = em.createQuery(
        "SELECT o FROM Order o JOIN FETCH o.customer",
        Order.class).getResultList();
~~~

The example uses `JOIN FETCH` to request loading the customer relationship together with the order, in a model where `Order` has a `customer` relationship. It is just **one option**: for collection relationships, pagination, or large datasets, other querying approaches must be considered. The provider determines the generated SQL; the DBMS determines that SQL's execution plan and cost.

Therefore, you cannot evaluate JPA performance simply by having fewer lines of Java code. **Concise ORM code can produce many SQL statements**, and a simple JPQL statement can become expensive if indexes are missing or joins are inappropriate.

## 10. Schema generation differs from schema migration

JPA can describe a schema from entities and supports generating tables/columns in certain settings. JPA providers also often include proprietary schema update tools. Nevertheless, two tasks must be distinguished:

- **Schema generation:** creating a schema from a mapping model, useful for demos, testing, or tightly controlled environments.
- **Schema migration:** managing changes from a live schema version to a new version, with history, deployment controls, and handling for existing data.

For example, changing `Customer.email` from `VARCHAR(100)` to `VARCHAR(320)` may involve checking existing data, table lock duration, and compatibility with running application versions. JPA does not decide a safe rollout strategy for this change on its own.

In real systems, Flyway, Liquibase, or operations-managed migration workflows are typically used. The provider maps entities against the created schema; when entities and schema diverge, query, type conversion, or constraint errors can occur. **Changing an annotation does not automatically ensure the database has been upgraded accordingly.**

## 11. Other boundaries easily overlooked

### 11.1. Data types and portability

JPA provides mapping for common Java types and can combine `AttributeConverter` to transform values. However, physical column types, precision/scale limits, time zones, collations, string comparison rules, and JSON/array capabilities vary by database.

For example, `BigDecimal` in Java should be mapped to a numeric column with precision/scale appropriate for currency. Using `BigDecimal` alone does not guarantee the database will store every value without truncation or rounding if the schema does not match.

### 11.2. JPA-layer caching vs. database caching

The persistence context provides identity management and first-level caching; the provider's second-level cache is an optional configured feature. The database has caches for data pages and query plans. Cache types have different scopes and refresh policies.

If data is frequently modified outside JPA, second-level caching may need explicit invalidation or a dedicated usage strategy. **Data freshness cannot be inferred solely from whether JPA executed a SELECT.**

### 11.3. Triggers, defaults, and generated columns

The database can modify columns itself via triggers or generate default values. After INSERT/UPDATE, a managed entity may not immediately reflect database-generated changes if the provider is not configured to re-read them. When the latest state is needed, choose a synchronization mechanism or call `refresh` as appropriate.

### 11.4. Resource lifecycles

The provider normally manages JDBC statements and maps `ResultSet`s, while actual connections may come from a connection pool managed by the framework/container. `EntityManager` should not be shared arbitrarily across threads. Transactions, connections, and persistence contexts can have different lifecycles, even though frameworks often align them within a request or unit of work.

### 11.5. Access privileges and security

JPA allows querying via APIs and safe parameter binding when used properly; it does not replace database access permissions, application authorization policies, protection of sensitive data, or connection security configuration. The DBMS still enforces the privileges of the connecting account.

## 12. Dividing roles in an ordering scenario

Suppose a system has the requirement: when a user orders 3 items, create an order, ensure inventory never becomes negative, and prevent two concurrent orders from taking the same stock unit.

| Decision or action | Primary responsibility |
| --- | --- |
| Check whether the user is allowed to order, compute pricing/promotions | Application, business layer |
| Map `Order`, `OrderItem`, `Inventory` to tables | JPA metadata and provider |
| Group operations into a transactional unit | Application/transaction manager |
| Generate SQL inserting order and updating inventory | Persistence provider or application-supplied SQL |
| Protect foreign key between order and order_items | Database FOREIGN KEY |
| Protect `quantity >= 0` across all write paths | Database CHECK constraint (when model fits) |
| Prevent lost updates under concurrent writes | Combination of application strategy, JPA locking/conditional SQL, and DB transaction mechanism |
| Decide locks, isolation, SQL execution order | Database per statements and configuration received |
| When DB reports constraint/lock conflict | Application handles rollback, response, and safe retry |
| Send notification to external system after placing order | Application and integration infrastructure, not automatic via JPA |

For example, a DB constraint can be:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_nonnegative
CHECK (quantity >= 0);
~~~

This constraint blocks negative data across every write path, yet does not replace the business policy for "what to report when out of stock" and does not itself decide how to avoid holding locks too long. When tight contention control is needed, a conditional UPDATE or an appropriate locking mechanism can be considered:

~~~sql
UPDATE inventory
SET quantity = quantity - 3
WHERE product_id = 42 AND quantity >= 3;
~~~

The application must check the updated row count and place the operation inside an appropriate transaction. This SQL example illustrates database responsibility; it can be executed via native query, JDBC, or another method depending on architecture. Using such specialized SQL **does not conflict** with using JPA to manage the rest of the model.

## 13. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`persist` finished means data is already durable." | The entity may only be managed; a successful transaction and database commit are required |
| "Calling `flush` is the same as `commit`." | Flush synchronizes pending SQL; commit ends the transaction |
| "With `@Column(unique=true)`, data can never be duplicated." | Verify the actual database has the corresponding unique constraint |
| "JPA handles all concurrency problems automatically." | Transaction/locking choices are required; the DBMS enforces them and the app must handle conflicts |
| "Just using LAZY always makes things faster." | LAZY can cause N+1 queries, out-of-context access errors, or unintended loading |
| "Good JPQL means the database always runs fast." | Proper SQL, indexes, statistics, and execution plans are needed |
| "Changing an entity means the schema changes automatically." | Migrations and live schema must be managed separately |
| "EntityManager's cache is always the freshest data." | Context may hold previously read state and does not detect out-of-context updates automatically |
| "Using JPA means no need for SQL or database knowledge." | Understanding SQL, constraints, isolation, and indexes remains essential |

## 14. Practice questions

**Question 1.** An application has `@Column(nullable=false)` yet the live table allows NULL. A user runs direct SQL and inserts NULL successfully. Where is the issue?

**Hint:** annotations are JPA metadata, whereas the database only enforces constraints present in the schema. A migration adding `NOT NULL` is needed after cleaning invalid data.

**Question 2.** Within a transaction, `em.flush()` succeeds. Immediately afterward, the application rolls back. Can we expect the new record to remain?

**Hint:** no. Flush differs from commit; uncommitted changes are rolled back in the database transaction.

**Question 3.** Two transactions concurrently modify an entity with `@Version`. Who provides the conflict detection mechanism?

**Hint:** JPA defines the semantics; the provider constructs the version-checked operation; the database executes the update; the application decides how to handle conflicts.

**Question 4.** An API is slow because when displaying 100 orders, the provider executes over 100 SELECT statements. Which layers should be investigated?

**Hint:** on the JPA side inspect fetch strategy and SQL count; on the database side inspect execution time and plans. Options include `JOIN FETCH`, entity graphs, projections, or appropriate batch queries.

**Question 5.** `email` must remain unique even when an import job runs via JDBC outside the JPA application. Where should the rule live?

**Hint:** the database must have a UNIQUE constraint; the application and JPA can pre-check for better feedback, but cannot replace the constraint.

## Conclusion

**JPA is the standard contract for working with relational data at the object level; the provider implements that contract; the database is the system executing SQL and storing data.** Their responsibilities are tightly linked yet have clear boundaries: JPA manages mappings, entities, and how operations are requested; the DBMS enforces constraints, transactions, locking, indexes, query execution, and physical storage; the application decides business rules, transaction scopes, and error responses.

When designing or debugging an ORM, ask three things: **How are JPA/the provider managing state and generating SQL? What does the database actually receive and guarantee? What policies must the application decide?** Answering these three questions prevents confusing object state with committed data, annotations with constraints, and concise Java queries with actual SQL performance.
