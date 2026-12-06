# Bulk Query Deletion Is Not the Same as Per-Entity Deletion

In Hibernate ORM, there are two common ways to delete data:

1. **Deleting each entity through the persistence context**, via `EntityManager.remove(entity)` or `Session.remove(entity)`.
2. **Bulk deleting via JPQL/HQL or SQL**, e.g. `delete from Customer c where c.status = :status`.

Both approaches can make the same rows vanish from the database, yet **they do not have the same semantics at the ORM layer**. Per-entity deletion goes through the entity lifecycle: Hibernate knows which object is being removed, applies cascade mappings, handles orphan removal, lifecycle callbacks, and managed state. Bulk deletion is primarily a set-based operation directly against the database; it does not load each entity and does not run the full per-object lifecycle.

This difference affects:

- `CascadeType.REMOVE` and `orphanRemoval`.
- `@PreRemove`, `@PostRemove`, entity listeners, and auditing.
- Persistence context/first-level cache after deletion.
- Optimistic locking with `@Version`.
- Database foreign keys and `ON DELETE CASCADE`.
- Hibernate second-level/query caches.
- SQL statement counts, JDBC batching, and performance.
- Soft delete, bulk updates, and chunked data processing.

A short JPQL DELETE can remove millions of rows very quickly, yet if the application relies on callbacks, cascades, audits, or managed entity state, bulk delete can break those assumptions. Conversely, per-entity deletion provides full ORM semantics, yet can consume more memory and round-trips at large scale.

This lesson analyzes both paths from the perspectives of JPA, Hibernate, and the database, with Java/SQL examples, persistence context handling, and guidance on choosing by business requirements.

## 1. Two Deletion Styles: Entity Lifecycle vs. Set-Based DML

Suppose a system manages customers:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false)
    private String status;

    @OneToMany(
        mappedBy = "customer",
        cascade = CascadeType.REMOVE,
        orphanRemoval = true
    )
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() { return id; }
    public String getStatus() { return status; }
}
```

We want to delete customers with status `INACTIVE`.

### Approach A: load entities and remove each instance

```java
List<Customer> customers = entityManager.createQuery("""
    select c
    from Customer c
    where c.status = :status
    """, Customer.class)
    .setParameter("status", "INACTIVE")
    .getResultList();

for (Customer customer : customers) {
    entityManager.remove(customer);
}
```

Each customer is brought into the persistence context, then transitioned to removed state. Hibernate handles cascade mappings and corresponding entity lifecycle steps.

### Approach B: bulk JPQL DELETE

```java
int deleted = entityManager.createQuery("""
    delete from Customer c
    where c.status = :status
    """)
    .setParameter("status", "INACTIVE")
    .executeUpdate();
```

Hibernate translates the bulk query into SQL DML matching the Dialect. The database deletes the set of rows matching the predicate. Hibernate **does not need to instantiate a Java Customer object for each row**.

### Core differences

| Aspect | Per-entity deletion | Bulk JPQL/HQL DELETE |
|---|---|---|
| How it runs | Load/obtain managed entity, call remove | A set-based DML operation |
| Entity lifecycle | Yes | Does not run per-entity lifecycle |
| JPA REMOVE cascade | Yes, per mapping | Not applied automatically |
| orphanRemoval | Yes, in appropriate relationship ops | Not applied automatically |
| Entity callbacks | Yes, per lifecycle | Not invoked per row |
| First-level cache | Hibernate manages each entity's state | Does not automatically sync managed objects |
| Optimistic locking | Can use version predicates/checks | Bulk DML bypasses automatic optimistic locking |
| SQL | Possibly many DELETEs; can use JDBC batching | Usually set-based; possibly multiple SQLs for multi-table mappings |
| ORM memory | Can load many entities | Usually lower |
| Audits based on entity events | Has opportunity to run per lifecycle | Must not be assumed to run |
| Suitable for | Business ops needing cascade/callbacks/state | Deleting many rows by simple conditions, under control |

**Bulk delete is not "a remove loop automatically optimized by Hibernate."** These are two different mechanisms.

## 2. Deleting Individual Entities with `remove()`

In JPA, `EntityManager.remove(entity)` marks a managed entity for deletion. SQL DELETE is normally executed when the persistence context flushes, following action ordering and the current transaction.

Example:

```java
@Transactional
public void deleteCustomer(Long customerId) {
    Customer customer = entityManager.find(
        Customer.class,
        customerId
    );

    if (customer != null) {
        entityManager.remove(customer);
    }
}
```

Key points:

- The entity must be in managed state per the JPA contract.
- If no row is found, `find` returns null and the method does not call remove.
- `remove` does not necessarily send DELETE immediately on that call line; Hibernate usually schedules the action and executes on flush.
- Transaction commit confirms the operation; rollback can undo executed SQL.
- The entity is marked removed in the persistence context; the application should not continue treating it as a normal entity.

If associations have `cascade = CascadeType.REMOVE` or `CascadeType.ALL`, deleting the parent can propagate to children per the mapping.

### Detached entities cannot be arbitrarily removed via JPA

For example, an object loaded from a closed Session:

```java
Customer detached = obtainCustomerFromPreviousSession();

// JPA EntityManager.remove requires a managed entity.
entityManager.remove(detached);
```

This operation is not a way to reattach an entity. JPA requires the entity passed to `remove` to be managed; detached inputs normally result in `IllegalArgumentException`.

A clearer way is loading the managed entity inside the current transaction:

```java
Customer managed = entityManager.find(Customer.class, detached.getId());

if (managed != null) {
    entityManager.remove(managed);
}
```

Using `merge` and then removing the result is possible in some cases, yet merge copies detached state into a managed instance; if the goal is simply deleting by ID, loading the managed entity is easier to understand and carries less risk of copying stale state.

## 3. Cascade REMOVE and orphanRemoval in Entity Deletion

Suppose Customer owns `PurchaseOrder`s:

```java
@Entity
class Customer {

    @Id
    private Long id;

    @OneToMany(
        mappedBy = "customer",
        cascade = CascadeType.REMOVE
    )
    private List<PurchaseOrder> orders = new ArrayList<>();
}
```

When calling:

```java
entityManager.remove(customer);
```

JPA/Hibernate applies REMOVE cascade to mapped associations. That means related child entities can be brought into the remove lifecycle via cascade.

**Cascade REMOVE is a rule at the entity-operation layer.** It is not an automatic database command applying to every way of deleting a parent.

### What does `CascadeType.ALL` include?

`CascadeType.ALL` is a cascade group covering lifecycle operations such as `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, and `DETACH`. Because ALL includes REMOVE, deleting a parent can propagate to children if the association is configured with ALL.

### orphanRemoval differs from Cascade REMOVE

`orphanRemoval = true` expresses that a child entity removed from its owning association under the mapping's semantics will be deleted on flush.

Example:

```java
@OneToMany(
    mappedBy = "customer",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<PurchaseOrder> orders = new ArrayList<>();
```

When the application removes an order from the collection through proper relationship management:

```java
customer.removeOrder(order);
```

Hibernate can schedule deleting the orphaned order. This behavior arises from **changing relationship state inside the persistence context**.

Bulk DELETE does not iterate over each Customer to delete each Order via orphanRemoval. It does not execute the corresponding sequence of Java collection operations.

## 4. Bulk DELETE via JPQL/HQL

JPQL has a DELETE syntax by entity type:

```java
int count = entityManager.createQuery("""
    delete from Customer c
    where c.status = :status
    """)
    .setParameter("status", "INACTIVE")
    .executeUpdate();
```

Hibernate's HQL also supports bulk mutations. In simple cases, the SQL may resemble:

```sql
delete from customers
where status = ?;
```

Differences:

- Hibernate does not load each Customer before deleting.
- Does not call `EntityManager.remove` per entity.
- Does not run REMOVE cascade across Java association mappings.
- Does not invoke `@PreRemove` or `@PostRemove` for each affected entity.
- The persistence context does not automatically update to reflect each deleted row.
- Optimistic locking is not performed automatically like per-managed-entity deletes.

### Return value of `executeUpdate()`

`executeUpdate()` returns the number of entities updated/deleted per JPA/provider semantics. With multi-table mappings or inheritance, the number of SQL statements and physical rows may differ from the entity count reported by the API.

Do not use physical row counts in database logs to automatically infer affected entity counts across all mappings. If business logic needs the exact list of deleted IDs, design a dedicated query/select/returning strategy; a simple bulk DELETE does not return all deleted entities.

### Transactions are mandatory

Bulk DML requires a transaction per the JPA contract:

```java
@Transactional
public int deleteInactiveCustomers() {
    return entityManager.createQuery("""
        delete from Customer c
        where c.status = :status
        """)
        .setParameter("status", "INACTIVE")
        .executeUpdate();
}
```

If calling bulk DML without an appropriate transaction, the provider may throw `TransactionRequiredException`. In Spring, place transactions on services or repository methods per business boundaries.

## 5. Bulk DELETE Does Not Run Cascade REMOVE

This is the most important difference when entities have relationships.

Suppose:

```java
@OneToMany(
    mappedBy = "customer",
    cascade = CascadeType.REMOVE
)
private List<PurchaseOrder> orders;
```

Per-entity deletion:

```java
Customer customer = entityManager.find(Customer.class, id);
entityManager.remove(customer);
```

Can trigger remove cascade to orders per the mapping.

Bulk delete:

```java
entityManager.createQuery("""
    delete from Customer c
    where c.status = 'INACTIVE'
    """).executeUpdate();
```

**Does not run REMOVE cascade across association mappings**. Hibernate does not instantiate each managed Customer and call remove, so child entities are not pushed through lifecycle cascades merely because a query deleted the parent.

### What if the database has foreign keys?

Suppose the orders table has:

```sql
foreign key (customer_id)
references customers(id)
```

If the FK lacks database cascade and child rows still exist, deleting the parent can fail due to the constraint.

Two common resolutions:

1. Delete child rows first, then delete the parent, using appropriate queries/batches.
2. Design the FK with `ON DELETE CASCADE` if database-side cascade semantics fit.

However, database cascade is not equivalent to JPA cascade. They are two mechanisms at two different layers.

## 6. Database `ON DELETE CASCADE` Still Runs During Bulk DELETE

DDL example:

```sql
create table customers (
    id bigint primary key,
    status varchar(20) not null
);

create table purchase_orders (
    id bigint primary key,
    customer_id bigint not null,
    constraint fk_order_customer
        foreign key (customer_id)
        references customers(id)
        on delete cascade
);
```

When running:

```sql
delete from customers
where status = 'INACTIVE';
```

the DBMS can automatically delete related `purchase_orders` rows per the FK action. This happens **at the database layer**, not because Hibernate traversed REMOVE cascade.

Consequences:

- Child rows are deleted, yet child Java objects may remain managed/stale in the persistence context.
- `PurchaseOrder`'s `@PreRemove` is not automatically invoked per child due to database cascade.
- ORM lifecycle-based entity listeners/audits do not automatically receive per-child events.
- Hibernate L2 caches must be handled properly; database-side cascade can delete rows without the ORM observing individual entities.
- Database triggers can still fire per DDL/DBMS semantics.

### Cascade comparison

| Mechanism | Execution layer | On parent `remove` | On bulk parent `DELETE` |
|---|---|---|---|
| `CascadeType.REMOVE` | JPA/Hibernate entity lifecycle | Yes, per mapping | Does not auto-run |
| `orphanRemoval` | JPA/Hibernate relationship lifecycle | Yes, in eligible orphan cases | Does not auto-run |
| FK `ON DELETE CASCADE` | Database | Yes, if parent DELETE actually executes and FK is configured | Yes |
| Database trigger | Database | Yes, per trigger definition | Yes, per trigger definition |
| Hibernate `@OnDelete` | Hibernate mapping/DDL integration | Can configure DB cascade per version/mapping | DB action still executed by FK if present |

`@OnDelete` is a Hibernate-specific mapping for working with database-side cascades on eligible mappings. It does not turn database cascade into JPA entity callback cascade.

## 7. Bulk DELETE Bypasses Entity Lifecycle Callbacks

Consider an entity:

```java
@Entity
@EntityListeners(CustomerListener.class)
class Customer {

    @Id
    private Long id;

    @PreRemove
    void beforeDelete() {
        // Check rules or record info before deletion.
    }

    @PostRemove
    void afterDelete() {
        // Lifecycle side effect.
    }
}
```

Or a listener:

```java
public class CustomerListener {

    @PreRemove
    public void beforeRemove(Customer customer) {
        // Audit/logging...
    }
}
```

When deleting a managed entity via `remove`, corresponding lifecycle callbacks can be invoked.

When running bulk JPQL/HQL DELETE:

```java
entityManager.createQuery("""
    delete from Customer c
    where c.status = 'INACTIVE'
    """).executeUpdate();
```

Hibernate does not instantiate and remove each object, so it **does not invoke callbacks for each deleted entity**.

### Logic that should not live solely in callbacks if a bulk path exists

- Writing mandatory audit records.
- Publishing domain events.
- Revoking external resources.
- Updating other aggregates.
- Sending notifications.
- Computing business metrics.
- Performing per-entity authorization.

If the application has both single-delete and bulk paths, logic placed solely in `@PreRemove` will not execute on the bulk path.

### Alternatives

- Record audits via database triggers where appropriate.
- Write audit rows via a bulk INSERT/SELECT in the same transaction.
- Create explicit commands/services to record audits and execute bulk DML.
- Use the outbox pattern if durable post-commit event publishing is required.
- If each entity needs complex validation/callbacks, use entity-by-entity deletion.

Do not try to "manually call `@PreRemove`" by invoking callback methods in bulk code; that does not reproduce full entity lifecycle semantics.

## 8. Bulk DELETE and Optimistic Locking

A versioned entity:

```java
@Entity
class Customer {

    @Id
    private Long id;

    @Version
    private long version;

    private String status;
}
```

When deleting each managed entity, Hibernate can generate a DELETE with a version predicate:

```sql
delete from customers
where id = ?
  and version = ?;
```

If another transaction modified the row, an unexpected row count can cause Hibernate to detect stale state/optimistic lock failure.

Bulk DELETE:

```java
entityManager.createQuery("""
    delete from Customer c
    where c.status = :status
    """)
    .setParameter("status", "INACTIVE")
    .executeUpdate();
```

**Does not automatically apply per-entity optimistic version checks** like lifecycle deletes. The query deletes every row matching the predicate at DB execution time, without checking individual versions previously loaded by Hibernate.

### If a version condition is needed for bulk delete

A version predicate can be included in the query if the use case has a specific ID and expected version:

```java
int deleted = entityManager.createQuery("""
    delete from Customer c
    where c.id = :id
      and c.version = :expectedVersion
    """)
    .setParameter("id", customerId)
    .setParameter("expectedVersion", expectedVersion)
    .executeUpdate();

if (deleted != 1) {
    throw new OptimisticLockException(
        "Customer changed or does not exist"
    );
}
```

This is an **application-written concurrency check**. It does not give bulk DELETE full entity-lifecycle optimistic locking semantics. Verify transactions, row counts, and exception mapping.

### Versions of other entities

Bulk deleting a parent can cause database cascade to delete child rows, yet Hibernate does not automatically run per-child version checks. If child rows carry versions and business rules require validating each child's version individually, DB cascade/bulk delete does not enforce that rule for the ORM.

## 9. Bulk DELETE Does Not Synchronize the Persistence Context

Suppose the persistence context has loaded Customer#42:

```java
Customer customer = entityManager.find(Customer.class, 42L);

int deleted = entityManager.createQuery("""
    delete from Customer c
    where c.id = :id
    """)
    .setParameter("id", 42L)
    .executeUpdate();
```

Bulk DML directly affects the database. **The managed `customer` object does not automatically turn removed or detached**, and the persistence context is not automatically synchronized row-by-row.

Thus, you can encounter:

```java
System.out.println(entityManager.contains(customer)); // may be true
System.out.println(customer.getStatus()); // still reads old state
```

Even though the database row is deleted, the Java object remains in memory and may still belong to the persistence context.

This is the root cause of stale state.

### Consequences of continuing to use the object

If code modifies `customer` after bulk DELETE and flushes, Hibernate may try to UPDATE a row that no longer exists. Depending on version mappings and row-count expectations, a stale state/optimistic locking exception can occur.

If the application only calls getters, it can keep reading old data from the object and return nonexistent data in a response.

**After bulk DML, you must have a strategy for handling the persistence context** before continuing to use potentially affected entities.

## 10. `flush` Before Bulk, `clear` After Bulk

A common pattern:

```java
@Transactional
public int deleteInactiveCustomers() {
    entityManager.flush();

    int deleted = entityManager.createQuery("""
        delete from Customer c
        where c.status = :status
        """)
        .setParameter("status", "INACTIVE")
        .executeUpdate();

    entityManager.clear();

    return deleted;
}
```

Meaning:

1. `flush()` synchronizes pending managed changes down to the DB before bulk DML runs.
2. `executeUpdate()` executes the set-based operation.
3. `clear()` detaches all managed entities in the current persistence context, eliminating stale references caused by bulk DML.
4. The transaction continues until commit/rollback.

### Why flush before clear?

If clearing before flushing:

```java
customer.setStatus("INACTIVE");
entityManager.clear();

entityManager.createQuery("""
    delete from Customer c where c.status = 'INACTIVE'
    """).executeUpdate();
```

The `setStatus` change may not have been written to the DB because the entity was detached before Hibernate synchronized. The bulk query sees database data as of the current transaction, not necessarily Java state that was just cleared.

Safe pattern when pending changes exist:

```java
entityManager.flush();
entityManager.clear();
```

With bulk DML, consider exact flush/clear scope and order. Normally: flush pending changes, execute the bulk operation, then clear or refresh relevant managed state.

### Clear has broad scope

`entityManager.clear()` detaches **all** managed entities in the persistence context, not just Customer. If a service loaded Order, Product, or User with unflushed changes, clear can discard those unsynchronized changes.

Therefore:

- Use `flush` beforehand if those changes must be saved.
- Avoid hiding clear inside shared helpers/repositories unbeknownst to callers.
- Consider isolating bulk operations in a separate transaction/persistence context.
- If only a few managed entities are affected and you hold references to them, consider selective detach/refresh, though JPA lacks a simple "detach all entities by predicate" API.

## 11. Auto-Flush Before Bulk Queries

Hibernate has flush modes; with `AUTO`, the provider may flush relevant changes before executing a query so the query observes consistent state.

Example:

```java
Customer customer = entityManager.find(Customer.class, 42L);
customer.setStatus("INACTIVE");

int deleted = entityManager.createQuery("""
    delete from Customer c
    where c.status = 'INACTIVE'
    """).executeUpdate();
```

Depending on flush mode and query spaces, Hibernate may auto-flush before the bulk query. However, **do not rely on an unverified assumption** if operation correctness depends on that ordering.

Call `flush()` explicitly when clarifying the unit of work and improving readability. After the bulk query, handle the stale persistence context with appropriate clear/refresh.

With flush modes other than `AUTO` or native Hibernate configurations, flush timing can differ. Integration tests must verify exact behavior.

## 12. JPQL Bulk Delete Does Not Execute orphanRemoval

Consider the relationship:

```java
@OneToMany(
    mappedBy = "customer",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<PurchaseOrder> orders;
```

If deleting a Customer through the entity lifecycle:

```java
Customer customer = entityManager.find(Customer.class, id);
entityManager.remove(customer);
```

Hibernate can remove-cascade to orders per the mapping. orphanRemoval also carries semantics when a child is removed from the relationship.

However, bulk delete:

```java
entityManager.createQuery("""
    delete from Customer c
    where c.status = 'INACTIVE'
    """).executeUpdate();
```

does not load Customer and does not manipulate the `orders` collection. It does not run orphanRemoval.

### If both parent and children must be deleted via bulk

Two ordered bulk DELETEs can be executed:

```java
entityManager.flush();

int deletedOrders = entityManager.createQuery("""
    delete from PurchaseOrder o
    where o.customer.id in (
        select c.id
        from Customer c
        where c.status = :status
    )
    """)
    .setParameter("status", "INACTIVE")
    .executeUpdate();

int deletedCustomers = entityManager.createQuery("""
    delete from Customer c
    where c.status = :status
    """)
    .setParameter("status", "INACTIVE")
    .executeUpdate();

entityManager.clear();
```

The example uses a subquery to select IDs rather than joining directly in the target DELETE. Verify actual JPQL grammar/provider support, FK ordering, transactions, and concurrent data. If `PurchaseOrder` has other child entities, handle them first per FKs. If database `ON DELETE CASCADE` exists, a separate child delete statement may be unnecessary.

## 13. Syntax Limits of JPQL Bulk DML

JPQL bulk UPDATE/DELETE does not have the full capabilities of a regular SELECT:

- The target is an entity abstract schema type, not a physical table name.
- Bulk DELETE does not return entity objects.
- Does not run lifecycle callbacks/cascades like entity operations.
- Cannot write arbitrary JOINs directly in the target DELETE as SQL may allow; subqueries can be used in WHERE per grammar.
- Bulk operations have polymorphic semantics: queries targeting an entity type can apply to subtypes in a hierarchy.
- Bulk DML does not synchronize the persistence context.
- Optimistic locking is not automatically enforced per entity.

Subquery example:

```java
int deleted = entityManager.createQuery("""
    delete from PurchaseOrder o
    where o.customer.id in (
        select c.id
        from Customer c
        where c.status = :status
    )
    """)
    .setParameter("status", "INACTIVE")
    .executeUpdate();
```

Exact SQL generated by Hibernate/Dialect may vary. For complex queries, inspect actual SQL and execution plans on the target DBMS.

## 14. Inheritance Makes Bulk Delete More Complex

Entity inheritance can map to one or multiple tables:

- `SINGLE_TABLE`: multiple subtypes share one table.
- `JOINED`: root table and subclass tables.
- `TABLE_PER_CLASS`: each concrete class has its own table.

When running:

```java
int deleted = entityManager.createQuery("""
    delete from Payment p
    where p.status = :status
    """)
    .setParameter("status", PaymentStatus.FAILED)
    .executeUpdate();
```

Hibernate must delete data across concrete entities per the mapping. With `JOINED`, it may need to delete rows from subclass tables and the parent table in the right order. With `TABLE_PER_CLASS`, polymorphic queries can touch multiple concrete tables.

**A single bulk JPQL DELETE does not guarantee a single SQL DELETE.** Hibernate may use temporary ID tables, CTEs, multiple DELETE statements, or another bulk mutation strategy depending on Dialect/version.

Conceptual SQL for JOINED:

```sql
-- Pseudocode describing required order:
delete from card_payments
where id in (...);

delete from bank_transfer_payments
where id in (...);

delete from payments
where id in (...);
```

Do not treat the SQL above as fixed Hibernate output. The point is seeing how one entity-level bulk delete can turn into multiple physical table mutations.

### Risks when changing inheritance strategies

An HQL query can remain unchanged in source code when a mapping changes from `SINGLE_TABLE` to `JOINED`/`TABLE_PER_CLASS`, yet SQL counts, lock footprints, temporary table usage, and execution plans can change dramatically. Benchmarks and integration tests must be rerun after mapping changes.

## 15. Do `@SQLDelete` and Soft Delete Make Bulk DELETE Behave Like remove?

Hibernate has extensions for custom delete SQL, such as `@SQLDelete`, often used in mappings to replace the entity-lifecycle DELETE statement with custom SQL.

Idea:

```java
@Entity
@Table(name = "documents")
@SQLDelete(sql = """
    update documents
    set deleted = true
    where id = ?
    """)
@SQLRestriction("deleted = false")
class Document {

    @Id
    private Long id;

    private boolean deleted;
}
```

This is a Hibernate-specific mapping and illustrative SQL. If the entity has `@Version`, placeholder ordering, version predicates, and row-count expectations must be configured accurately for your mapping/version.

**Do not assume bulk JPQL DELETE runs custom SQLDelete per entity.** Bulk mutations follow a different execution path from entity-by-entity operations. Behavior of `@SoftDelete` in newer Hibernate versions can also have specific handling; check version-specific documentation and test actual SQL.

### If bulk soft delete is needed

Express the business operation with a bulk UPDATE:

```java
int affected = entityManager.createQuery("""
    update Document d
    set d.deleted = true
    where d.deleted = false
      and d.createdAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

This is a set-based UPDATE, not a DELETE. It still:

- Bypasses per-entity lifecycle callbacks.
- Does not auto-sync managed entities.
- Does not auto-run REMOVE/orphanRemoval cascades.
- Does not auto-update audit fields/versions per entity lifecycle unless explicitly designed.
- Requires checking filters/restrictions and caches.

If soft delete is a core requirement, establish a unified strategy across single deletes, bulk deletes, native SQL, and all write paths.

## 16. Bulk DELETE and Auditing

Many applications use lifecycle callbacks or auditing frameworks to record who deleted a record, when, and why.

Example:

```java
@PreRemove
void auditDelete() {
    // Record info before deletion.
}
```

Bulk DELETE does not call this callback per entity. Similarly, listeners based on Hibernate entity events do not receive normal per-row remove events for bulk DML.

### Envers and bulk operations

Hibernate Envers relies on event/lifecycle integration to record audit revisions for entity changes. **Do not assume bulk HQL/JPQL DML is audited like a series of entity operations**; bulk operations typically do not generate full revision records like individual entity mutations. If auditing is mandatory, use a mechanism verified for your Envers/Hibernate version, or record audits explicitly via DB triggers/bulk audit statements/services.

### Audit options for bulk delete

- **Database trigger:** audits all DB write paths, including JDBC/native SQL; evaluate performance and schema ownership.
- **Audit table via `INSERT ... SELECT`:** saves IDs/metadata before deletion inside the same transaction if DB supports it and queries fit.
- **Outbox:** writes event rows by ID set/operation metadata and publishes after commit.
- **Entity-by-entity remove:** when full per-entity callbacks and audits are needed.
- **Explicit audit command:** records the business operation in the service before/after bulk DML.

Do not send events to external systems before commit without idempotency/outbox, because transactions can roll back after the event is emitted.

## 17. Bulk DELETE and Spring Data JPA

Spring Data JPA provides `@Modifying` to mark a repository query as DML:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    @Modifying
    @Query("""
        delete from Customer c
        where c.status = :status
        """)
    int deleteByStatus(@Param("status") String status);
}
```

This method executes a bulk delete. It does not share semantics with calling `repository.delete(customer)` per entity.

### `clearAutomatically` and `flushAutomatically`

Spring Data JPA allows configuring:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query("""
    delete from Customer c
    where c.status = :status
    """)
int deleteByStatus(@Param("status") String status);
```

- `flushAutomatically = true` requests flushing the persistence context before executing the modifying query.
- `clearAutomatically = true` requests clearing the persistence context after the query.
- Both attributes usually default to `false`.
- `clearAutomatically` scopes to the entire current persistence context, not just deleted Customers.

Service example:

```java
@Service
public class CustomerCleanupService {

    private final CustomerRepository repository;

    public CustomerCleanupService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public int deleteInactive() {
        return repository.deleteByStatus("INACTIVE");
    }
}
```

`@Modifying` does not replace transaction boundaries. Ensure the method runs inside an appropriate transaction; if the framework configures transactions on repositories/services, understand those boundaries clearly.

### Caution when using clearAutomatically

If the persistence context manages Order, User, or other entities with pending changes, auto-clear detaches them too. `flushAutomatically` helps synchronize changes before the query, yet does not restrict clear to only Customer.

If the repository method is called from a large service, document persistence-context side effects or isolate bulk operations in a separate unit of work.

## 18. Spring Data: `deleteAll()` and `deleteAllInBatch()` Are Not the Same

Method names are easily confused:

- `delete(entity)`: deletes one entity via EntityManager lifecycle.
- `deleteAll(Iterable<T>)`: usually loops over deleting each entity per repository implementation.
- `deleteAll()`: in common implementations, can load entities and delete each entity.
- `deleteAllInBatch()`: executes bulk delete.
- `deleteAllByIdInBatch(ids)`: executes bulk delete by ID list in supported versions.

Implementation details can change across Spring Data JPA versions. **Read the implementation/docs for your exact project version** before relying on query counts or lifecycle semantics.

If REMOVE cascade, callbacks, and auditing are required, avoid methods suffixed with `InBatch` just because the name sounds faster. Batch methods can bypass entity lifecycles similarly to bulk DML.

## 19. Where Can Bulk DELETE Be Faster?

Suppose 100,000 expired log rows must be deleted.

### Entity-by-entity

```java
List<ActivityLog> logs = entityManager.createQuery("""
    select l from ActivityLog l
    where l.createdAt < :cutoff
    """, ActivityLog.class)
    .setParameter("cutoff", cutoff)
    .getResultList();

for (ActivityLog log : logs) {
    entityManager.remove(log);
}
```

Costs can include:

- SELECT loading entity instances.
- Memory for persistence context and snapshots.
- Entity lifecycle/callback/cascade processing.
- DELETE statements per entity or group.
- JDBC batching if mapping/configuration permits.
- Dirty checking and action queue overhead.

### Bulk DELETE

```java
int deleted = entityManager.createQuery("""
    delete from ActivityLog l
    where l.createdAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

Cost can be a single set-based SQL statement (or multi-statement strategy per mapping/dialect), without hydrating 100,000 Java objects.

### Why is bulk usually more efficient?

Databases optimize set-based operations, avoiding transferring hundreds of thousands of IDs/objects over JDBC and avoiding ORM lifecycle overhead when unneeded.

However, bulk delete is not always cheap:

- Unindexed predicates can scan massive amounts of data.
- Deleting many rows generates large WAL/redo/undo logs.
- FK checks, triggers, and DB cascades still incur cost.
- One giant transaction can hold locks long, causing replication lag or bloat.
- Multi-table inheritance may need temporary tables/CTEs and multiple statements.
- Query cache/second-level cache cleanup can be costly.
- Bulk operations can leave the persistence context stale.

## 20. Per-Entity Deletion Can Still Use JDBC Batching

Do not compare "bulk = one query" against "entity remove = 100,000 round-trips" as if no middle ground existed.

Hibernate supports JDBC batching:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
hibernate.order_deletes=true
```

Supported options and property names must be verified for your Hibernate version; Hibernate can order/batch certain mutation actions. When deleting many entities of the same type, Hibernate can group DELETEs with the same SQL shape into batches depending on configuration, driver, and mapping.

Still, entity-by-entity must perform ORM semantics:

- Cascades.
- Callbacks/listeners.
- Version checks.
- Lifecycle action planning.
- Possibly loading entities beforehand.

Batching reduces round-trips, yet **does not turn entity removal into bulk JPQL semantics**, nor does it eliminate hydration/managed-state costs.

### Practical comparison

| Criterion | Per-entity remove + JDBC batch | Bulk DML |
|---|---|---|
| Hydrate entities | Usually yes | Not needed |
| ORM callbacks/cascades | Yes, per mapping | No |
| Per-entity version checks | Possible | Not automatic |
| Batch statements | Yes, if same SQL shape and configured | Set-based single statement usually needs no JDBC batch; multi-table strategies may differ |
| Memory | Can be high unless cleared in batches | Usually lower |
| SQL count | Potentially many, though batched | Usually fewer |
| Per-entity audit | Has opportunity | Requires another mechanism |
| Relationship semantics | ORM-managed | Must be ensured via SQL/FKs |

## 21. Processing Large Volumes While Still Requiring Entity Lifecycle

If cascades, callbacks, or version checking are required across hundreds of thousands of entities, process in chunks:

```java
int batchSize = 100;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        Long lastId = 0L;

        while (true) {
            List<ActivityLog> chunk = session.createSelectionQuery("""
                select l
                from ActivityLog l
                where l.createdAt < :cutoff
                  and l.id > :lastId
                order by l.id
                """, ActivityLog.class)
                .setParameter("cutoff", cutoff)
                .setParameter("lastId", lastId)
                .setMaxResults(batchSize)
                .getResultList();

            if (chunk.isEmpty()) {
                break;
            }

            for (ActivityLog log : chunk) {
                session.remove(log);
            }

            lastId = chunk.get(chunk.size() - 1).getId();

            session.flush();
            session.clear();
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

This is skeleton code. Transaction strategy, newly inserted data during execution, and rollback semantics must be designed. If committing each chunk individually, the operation is no longer atomic as a whole; idempotency and resumability are needed.

A common mistake is using offset pagination on a dataset actively being deleted. After deleting the first chunk, offsets of remaining rows shift, easily skipping data. Keyset pagination by ID as shown above is usually easier to control, provided conditions and key ordering are stable.

### Clear after each chunk

After flush/clear:

- Entities in the chunk have been processed and become detached.
- The persistence context is freed of managed state.
- Java references still held in lists/variables may stay alive until scope exits/GC.
- The current transaction continues until commit.

This keeps entity lifecycle semantics within bounded memory, at the cost of entity loading and callbacks.

## 22. Bulk DELETE by IDs and Parameter Limits

A common pattern is fetching IDs and deleting in groups:

```java
List<Long> ids = ...;

int deleted = entityManager.createQuery("""
    delete from ActivityLog l
    where l.id in :ids
    """)
    .setParameter("ids", ids)
    .executeUpdate();
```

This helps when IDs are selected via complex criteria or processed in chunks. However, note:

- DBMSs limit the number of bind parameters per statement.
- Large lists may need batching.
- Empty lists in `IN` have provider/dialect differences; guard before running.
- Query plans may change with list size.
- Rows may be deleted/updated by another transaction before the DELETE runs.
- Bulk delete by IDs still bypasses entity lifecycles and automatic version checks.

For millions of IDs, consider temporary tables, staging tables, native SQL join deletes, or DB-specific bulk strategies instead of binding overly large lists.

## 23. Database Constraints Dictate Deletion Order

If a child table has an un-cascaded FK:

```sql
alter table purchase_orders
add constraint fk_order_customer
foreign key (customer_id)
references customers(id);
```

Deleting Customer before PurchaseOrder can be rejected by the DB:

```sql
delete from customers where status = 'INACTIVE';
-- Possible FK error if purchase_orders still reference them.
```

Bulk delete must enforce order:

```sql
delete from purchase_orders
where customer_id in (
    select id
    from customers
    where status = 'INACTIVE'
);

delete from customers
where status = 'INACTIVE';
```

The SQL above is illustrative; subquery syntax/optimizer plans and locking depend on the DBMS. Both statements must run in a transaction if all-or-nothing is required.

### FK cascade can simplify things

If the domain allows child rows to be physically deleted alongside the parent, FK `ON DELETE CASCADE` can reduce SQL statements in the application and protect all write paths. However, if children need audit callbacks, history retention, or independent lifecycles, DB cascade may be unsuitable.

### RESTRICT/NO ACTION is a useful safeguard

If children must not exist independently or must be processed by a business workflow, FK restrict lets the database prevent invalid parent deletion. Do not drop constraints just to push bulk deletes through.

## 24. Bulk DELETE and Second-Level/Query Caches

Hibernate may use:

- First-level cache/persistence context per Session.
- Second-level entity/collection caches per SessionFactory.
- Query cache if enabled.

Bulk HQL/JPQL affects the database directly, yet Hibernate knows some related query spaces/tables to perform cache cleanup/invalidation per provider mechanisms. **Scope and invalidation behavior depend on Hibernate version, cache provider, mappings, and query type.**

Things to keep in mind:

- The first-level persistence context does not auto-sync already-loaded entity instances.
- Do not assume objects/collections in L1 automatically turn removed.
- Native SQL may not supply sufficient query space metadata to Hibernate; cache synchronization must be configured explicitly.
- Database-side cascade can delete rows in other tables without the ORM observing individual entities.
- Query/entity cache behavior must be verified if bulk/native deletes run in a system with L2 cache enabled.

### Native queries and synchronized query spaces

With Hibernate native APIs, a native mutation query can declare synchronized entity/query spaces via the appropriate API so the provider knows which tables are affected for flushing/cache cleanup. Otherwise, consider manual flushing and cache eviction per your Hibernate version contract.

Do not use `EntityManager.clear()` as a command to clear L2 cache; it only clears the current persistence context.

## 25. Where Does Native SQL DELETE Differ from Bulk JPQL?

JPQL/HQL bulk DML still passes through Hibernate's query translator, so Hibernate understands entity types and some query spaces/mappings. Native SQL:

```java
int deleted = entityManager.createNativeQuery("""
    delete from customers
    where status = ?
    """)
    .setParameter(1, "INACTIVE")
    .executeUpdate();
```

goes straight through using application-supplied SQL. Benefits:

- Uses DBMS-specific syntax.
- Can leverage CTEs, RETURNING, hints, or specialized strategies.
- Direct control over schemas/tables/columns.
- Can suit large datasets or specific query optimizers.

However, responsibilities increase:

- SQL is DBMS-dependent.
- No entity lifecycle cascades.
- No entity callbacks invoked.
- Persistence context can become stale.
- Hibernate may need query space/synchronization metadata.
- Cache invalidation and transactions must be managed.
- DDL/column naming does not automatically follow entity mapping changes.

### PostgreSQL DELETE ... RETURNING example

```sql
delete from activity_logs
where created_at < ?
returning id;
```

PostgreSQL supports `RETURNING`; other DBs have different syntax/capabilities. Standard JPA native mutation APIs do not provide a portable contract for all forms of result-returning DML. If deleted IDs are needed, use Hibernate native/driver-specific APIs or design a select + delete inside an appropriate transaction.

## 26. Bulk Delete and Filters/Restrictions

Entities may use Hibernate-specific restrictions/filters or soft-delete mechanisms. Do not assume conditions applied to SELECTs automatically protect every bulk DELETE.

Entity example:

```java
@Entity
@SQLRestriction("deleted = false")
class Document {
    @Id
    private Long id;
    private boolean deleted;
}
```

`@SQLRestriction` is a static SQL restriction on eligible entity loading paths. Bulk HQL/JPQL, native SQL, loaders, and custom SQL can have different semantics depending on Hibernate version and query translation.

If a bulk query deletes by tenant or active status, write **explicit predicates in the DML itself** and inspect the actual SQL:

```java
int deleted = entityManager.createQuery("""
    delete from Document d
    where d.tenantId = :tenantId
      and d.deleted = false
      and d.createdAt < :cutoff
    """)
    .setParameter("tenantId", tenantId)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

Do not treat entity filters/restrictions as sole authorization. For tenant isolation, use tenant-aware query/service policies and appropriate DB protections; native SQL must apply predicates manually.

## 27. Inheritance Makes Bulk Delete More Complex

Entity inheritance can map to one or multiple tables:

- `SINGLE_TABLE`: multiple subtypes share one table.
- `JOINED`: root table and subclass tables.
- `TABLE_PER_CLASS`: each concrete class has its own table.

When running:

```java
int deleted = entityManager.createQuery("""
    delete from Payment p
    where p.status = :status
    """)
    .setParameter("status", PaymentStatus.FAILED)
    .executeUpdate();
```

Hibernate must delete data across concrete entities per the mapping. With `JOINED`, it may need to delete rows from subclass tables and the parent table in the right order. With `TABLE_PER_CLASS`, polymorphic queries can touch multiple concrete tables.

**A single bulk JPQL DELETE does not guarantee a single SQL DELETE.** Hibernate may use temporary ID tables, CTEs, multiple DELETE statements, or another bulk mutation strategy depending on Dialect/version.

Conceptual SQL for JOINED:

```sql
-- Pseudocode describing required order:
delete from card_payments
where id in (...);

delete from bank_transfer_payments
where id in (...);

delete from payments
where id in (...);
```

Do not treat the SQL above as fixed Hibernate output. The point is seeing how one entity-level bulk delete can turn into multiple physical table mutations.

## 28. Soft Delete and Bulk Operations: A Separate Decision

If data must be kept for audit/compliance, physical deletion is inappropriate. A column can be used:

```sql
alter table customers
add column deleted_at timestamp null;
```

Entity:

```java
@Entity
class Customer {

    @Id
    private Long id;

    private Instant deletedAt;
}
```

Per-entity deletion can use Hibernate soft-delete mappings or custom lifecycle updates per ORM support.

Bulk soft delete might be:

```java
int changed = entityManager.createQuery("""
    update Customer c
    set c.deletedAt = :now
    where c.status = :status
      and c.deletedAt is null
    """)
    .setParameter("now", Instant.now())
    .setParameter("status", "INACTIVE")
    .executeUpdate();
```

This is a bulk UPDATE; it does not run remove callbacks or cascades. If child records must also be soft-deleted, design separate cascade logic via queries, DB triggers, or entity lifecycles.

### Unique constraints and soft delete

If `email` has a table-wide unique constraint, a soft-deleted Customer still holds that email. Reusing emails may require a partial unique index (if supported by DBMS) or a different key design. Bulk soft delete does not automatically solve uniqueness.

### Audit and restore

Determine:
- Who performed the soft delete?
- When?
- What is the deletion reason?
- Can it be restored?
- Are child entities soft-deleted along with it?
- How are unique keys handled?
- Does the bulk operation record an audit per ID or one operation-level event?

If per-row auditing is needed, create audit data inside the same transaction via an explicit mechanism.

## 29. Batched Deletion: One Transaction or Multiple Transactions?

When deleting millions of rows, a single bulk DELETE can hold locks and large transaction logs for a long time. It can be split into chunks via DBMS-appropriate queries—for example, selecting a group of IDs by keyset and deleting:

```sql
delete from activity_logs
where id in (
    select id
    from activity_logs
    where created_at < ?
      and id > ?
    order by id
    fetch first 1000 rows only
);
```

This is illustrative SQL; subquery row-limiting syntax varies across DBMSs. Another strategy is selecting IDs and bulk deleting per group.

### One transaction for all chunks

Pros:
- Overall atomicity if the transaction commits.
- Errors in a later chunk can roll back the whole operation.

Cons:
- Long transactions.
- High lock/log/undo retention.
- Connections held long.
- Replication/cleanup can be impacted.

### One transaction per chunk

Pros:
- Reduces lock duration and pending data volume per transaction.
- Can retry/resume per chunk.
- Easy to throttle load.

Cons:
- Loses overall atomicity.
- On mid-run errors, part of the data is already deleted.
- Requires checkpointing, idempotency, and progress monitoring.

Choose based on business requirements. If cleanup can safely re-run, per-chunk commits are usually good candidates. If rules demand "delete all or delete nothing," a single large transaction or staging/partitioning strategies fit better.

## 30. Partitioning/Retention Can Beat Deleting Millions of Rows

For time-based event/log tables, if the DBMS supports partitioning and data expires by partition, **dropping/detaching partitions** can be far more efficient than deleting rows individually.

Conceptual example:

```text
activity_logs
  ├── partition_2026_01
  ├── partition_2026_02
  ├── partition_2026_03
  └── partition_2026_04
```

When retention expires, old partitions can be detached/dropped per DBMS capabilities. This is a DDL/administrative operation, not entity-lifecycle deletion; it carries its own locking, FK, index, and replication implications.

Hibernate does not automatically turn `delete from ActivityLog` into dropping a partition. This is a database-level strategy requiring explicit migrations/operations.

## 31. An Entity-by-Entity Delete Pattern with Cascade

Example deleting Customer with orders while running callbacks/audits:

```java
@Transactional
public void deleteCustomerWithOrders(Long customerId) {
    Customer customer = entityManager.find(
        Customer.class,
        customerId
    );

    if (customer == null) {
        return;
    }

    entityManager.remove(customer);
}
```

Assumes the mapping has REMOVE cascade matching the domain and DB FK schemas do not conflict. On flush, Hibernate handles lifecycles/cascades and emits SQL in an appropriate order.

If child auditing is needed, callbacks can fire per lifecycle; yet callbacks are poor places for HTTP calls or non-rollbackable side effects. Writing audit/outbox records inside the transaction is usually more reliable.

## 32. A Bulk Delete Pattern with Child Rows

If the domain permits physically deleting multiple Customers and orders, ordering can be written explicitly:

```java
@Transactional
public int deleteInactiveCustomers() {
    entityManager.flush();

    int deletedOrders = entityManager.createQuery("""
        delete from PurchaseOrder o
        where o.customer.id in (
            select c.id
            from Customer c
            where c.status = :status
        )
        """)
        .setParameter("status", "INACTIVE")
        .executeUpdate();

    int deletedCustomers = entityManager.createQuery("""
        delete from Customer c
        where c.status = :status
        """)
        .setParameter("status", "INACTIVE")
        .executeUpdate();

    entityManager.clear();

    return deletedCustomers;
}
```

This illustrates FK ordering and stale context handling. Check actual JPQL grammar/provider support, indexes, and concurrent data. If `PurchaseOrder` has other child entities, process them first per FKs. If database `ON DELETE CASCADE` exists, a separate child delete statement may be unnecessary.

If auditing is needed, add appropriate audit operations; do not expect callbacks.

## 33. Bulk Delete and Per-ID Audits/Events

If per-row auditing is needed while avoiding entity hydration, a set-based audit operation can run in the same transaction. A DB-specific approach:

```sql
insert into customer_delete_audit (
    customer_id,
    deleted_at,
    reason
)
select
    id,
    current_timestamp,
    'INACTIVE_RETENTION'
from customers
where status = 'INACTIVE';

delete from customers
where status = 'INACTIVE';
```

Both statements must run in the same transaction so audit and delete stay consistent. Timestamp syntax and SQL dialects may vary. If child audits are needed, include child IDs in the same strategy.

### Do not publish events before commit

If a service sends a "Customer deleted" message to a broker and the database transaction rolls back, external systems will believe an event occurred when it did not. Use an outbox:

1. Write audit/outbox rows in the same transaction.
2. Execute bulk delete.
3. Commit.
4. Publisher reads outbox and sends events.
5. Consumer processes idempotently.

Bulk DML does not automatically generate per-entity domain events; the application must define event contracts.

## 34. Bulk Delete and Database Triggers

Bulk SQL still executes via the DBMS, so properly defined database triggers can fire per DBMS semantics.

This differs from Hibernate callbacks:

| Mechanism | Entity remove | Bulk JPQL/HQL | Native SQL/JDBC |
|---|---|---|---|
| JPA `@PreRemove` | Yes | No | No |
| Hibernate entity event listener | Yes, per lifecycle | Not per-entity events | No |
| DB DELETE trigger | Yes, if SQL DELETE runs | Yes, if DELETE touches table | Yes |
| FK ON DELETE CASCADE | Yes, if parent DELETE actually runs | Yes | Yes |
| Java service audit | Depends on calling code | Must call explicitly | Must call explicitly |

If auditing every write path regardless of writer is required, database triggers may fit better than callbacks. However, triggers can make side effects hard to observe in Java, affect throughput, and increase DBMS coupling.

## 35. Notes on SQL Ordering and FK Constraints

Hibernate entity remove normally schedules actions and can sort DELETEs by mapping/dependencies to avoid FK violations. With bulk DML, the application writes set-based operations itself and must ensure ordering complies with the schema.

Example:

```text
Customer
  └── PurchaseOrder
        └── OrderLine
```

Without DB cascade:

```sql
delete from order_lines
where order_id in (...);

delete from purchase_orders
where customer_id in (...);

delete from customers
where status = 'INACTIVE';
```

If deleting parent first, the DB may raise an FK violation. Do not rely on JPQL bulk statement order being automatically re-sorted by Hibernate like an entity action queue; they execute in the order the application invokes the queries.

## 36. Deleting Versioned Entities and Bulk Delete with Version

During ORM entity removal, versioned entities normally include a version predicate in DELETE to detect stale state.

Bulk delete bypasses that mechanism. If a set of IDs must be protected by previously read versions, queries can filter by ID/version pairs, though JPQL bulk queries do not offer a simple portable tuple-list construct for all use cases.

A pattern for a single entity:

```java
int deleted = entityManager.createQuery("""
    delete from Document d
    where d.id = :id
      and d.version = :version
    """)
    .setParameter("id", id)
    .setParameter("version", expectedVersion)
    .executeUpdate();

if (deleted == 0) {
    throw new OptimisticLockException();
}
```

If deleting multiple entities requiring per-row optimistic validation, entity-by-entity removal may fit better. Or use a staging table holding IDs + expected versions and a native SQL join/delete per DBMS. Choose according to consistency requirements.

## 37. Bulk Delete and Security/Tenant Boundaries

A query like:

```java
delete from Customer c where c.status = 'INACTIVE'
```

can be overly broad in a multi-tenant system. Always include tenant scope in the predicate when it is an invariant:

```java
delete from Customer c
where c.tenantId = :tenantId
  and c.status = :status
```

Do not rely solely on filters enabled in the Session to protect bulk DML. Inspect actual SQL and native SQL paths. If the DB supports row-level security and the application uses it, verify policies apply within the exact connection/session context.

For destructive operations, consider:
- Preview/count before deleting.
- Operation-level audit metadata.
- Batch size limits.
- Clear transaction boundaries.
- Mandatory tenant predicates.
- Dry-run/approval per operational requirements.
- Appropriate resume/rollback capability.

These measures protect business logic; they do not replace database constraints.

## 38. Testing: Verifying Bulk Delete Bypasses Callbacks/Cascades

An integration test can create a Customer with an Order, run a bulk DELETE, and check:

```java
@Test
void bulkDeleteDoesNotRunEntityRemoveCascade() {
    Long customerId = createCustomerWithOrder();

    try (EntityManager em = emf.createEntityManager()) {
        EntityTransaction tx = em.getTransaction();
        tx.begin();

        int deleted = em.createQuery("""
            delete from Customer c
            where c.id = :id
            """)
            .setParameter("id", customerId)
            .executeUpdate();

        assertEquals(1, deleted);
        tx.commit();
    }

    // If FK does not cascade, DB may have rejected delete
    // because Order still exists. If DB cascades, verify Order row
    // was deleted by database while child ORM callbacks
    // were not invoked.
}
```

Tests should cover two schema variants:

1. Un-cascaded FK: bulk deleting parent must be blocked by FK if children remain.
2. FK `ON DELETE CASCADE`: parent and child rows may be deleted by the DB, without running per-child JPA lifecycle callbacks.

Do not use H2 if you need to prove exact production DBMS semantics; run against a real database or Testcontainers with matching engine/version.

## 39. Testing Persistence Context After Bulk Delete

```java
@Test
void bulkDeleteLeavesLoadedEntityStateUnsynchronized() {
    try (EntityManager em = emf.createEntityManager()) {
        EntityTransaction tx = em.getTransaction();
        tx.begin();

        Customer customer = em.find(Customer.class, 42L);
        assertNotNull(customer);

        int deleted = em.createQuery("""
            delete from Customer c
            where c.id = :id
            """)
            .setParameter("id", 42L)
            .executeUpdate();

        assertEquals(1, deleted);

        // Bulk DML does not synchronize managed objects.
        assertTrue(em.contains(customer));

        em.clear();
        assertFalse(em.contains(customer));

        tx.commit();
    }
}
```

This test illustrates the divergence between DB state and persistence-context state. Ensure entity #42 exists and test transaction cleanup is proper.

A variant checking stale objects: before clear, getters may still return loaded values; after clear, the object can still be read because the Java reference remains. Opening a new EntityManager and querying will not find the row.

## 40. Testing Lifecycle Callbacks and Versions

Listener example:

```java
public class DeleteCounterListener {
    static final AtomicInteger preRemoveCount = new AtomicInteger();

    @PreRemove
    public void beforeRemove(Object entity) {
        preRemoveCount.incrementAndGet();
    }
}
```

Tests should:

1. Reset counter.
2. Create an entity.
3. Call `remove(managedEntity)` and flush/commit; verify callback fired per lifecycle.
4. Create multiple other entities.
5. Run bulk JPQL DELETE; verify callback counter did not increment proportionally to deleted rows.

In real code, do not use a static mutable counter in parallel tests without isolation. Use an appropriate test listener/instrumentation.

For versions, open two independent transactions: transaction A reads entity version 3; transaction B updates and commits version 4; transaction A removes the stale managed entity. Normal entity remove can detect the stale version, whereas bulk DELETE by ID does not check version 3 automatically. This concurrency difference deserves its own test.

## 41. SQL Logging and Inspecting Statement Counts

To see which deletion style Hibernate executes, enable SQL logging in tests:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind logger names may differ by Hibernate version. Avoid logging sensitive bind values in production.

Observe:

- Whether entity remove issues a SELECT before DELETE.
- Whether cascade emits child DELETEs before parent DELETE.
- How many statements a bulk query translates into.
- Whether inheritance uses temporary tables/CTEs or multiple DELETEs.
- Whether auto-flush happens before bulk queries.
- Whether version UPDATEs or other audit SQL appear.
- Whether native SQL synchronizes query spaces/caches as intended.

Hibernate `StatementInspector` can capture SQL text, yet does not provide bind values, batch execution counts, or database execution plans on its own. To measure batching, use JDBC/driver metrics or an appropriate datasource proxy/observability tool.

## 42. Decision Table: Which Deletion Approach Should You Use?

| Need | Usually appropriate approach | Reason |
|---|---|---|
| Delete an entity per business rules | Load managed + `remove` | Lifecycle/cascade/callbacks |
| Delete parent with children via JPA cascade | `remove` + cascade mapping | ORM manages graph |
| Delete child when removed from association | `orphanRemoval` | Relationship lifecycle |
| Delete hundreds of thousands of simple logs | Bulk DELETE by predicate | Set-based, minimal hydration |
| Delete per retention policy with DB FK cascade | Bulk DELETE + DB cascade | Database enforces relationships |
| Require per-entity callbacks/audits | Entity-by-entity | Bulk skips callbacks |
| Require per-row optimistic version checks | Entity remove or query with explicit version predicate | Bulk does not auto-check versions |
| Require bulk soft delete | Bulk UPDATE or tested soft-delete strategy | Avoids per-row entity lifecycle |
| Require DB-specific CTE/RETURNING delete | Native SQL | Direct SQL control |
| Delete millions of rows over time | Chunk/partition retention | Bounds transactions/logs/locks |
| Spring Data `deleteAllInBatch()` | Only when bulk semantics are acceptable | Not equivalent to individual `delete()` |

A pragmatic rule: **if each entity has its own business behavior upon deletion, use entity lifecycle; if the operation is purely a set-based data transformation and the DB can execute it safely in DML, consider bulk**.

## 43. Common Misconceptions

### "Bulk delete automatically runs CascadeType.REMOVE"

No. JPA cascade is entity lifecycle semantics. Bulk DML bypasses per-entity removal. FK `ON DELETE CASCADE` is a separate database mechanism.

### "orphanRemoval will delete children when bulk deleting the parent"

No. `orphanRemoval` relies on relationship mutations inside the persistence context; bulk queries do not manipulate collections.

### "@PreRemove still runs for every row"

No. Bulk JPQL/HQL does not hydrate and remove each entity, so per-row entity lifecycle callbacks do not run.

### "Bulk delete automatically removes objects from the persistence context"

No. Managed objects can stay behind and go stale. Clear/refresh/separate units of work are needed.

### "@Version still checks automatically during bulk delete"

No. Bulk DML bypasses automatic entity-lifecycle optimistic locking. Add version predicates or use entity remove if needed.

### "One JPQL DELETE is always one SQL DELETE"

No. Inheritance/multi-table mappings and Dialects may require multiple statements/temporary tables/CTEs.

### "DB ON DELETE CASCADE is the same as CascadeType.REMOVE"

No. DB cascade does not invoke Java callbacks and does not automatically synchronize managed objects/caches.

### "flush() means committed"

No. Flush sends SQL inside the transaction; commit confirms the transaction.

### "clear() only detaches the Customers just deleted"

No. Clear detaches all managed entities in the persistence context.

### "Spring Data deleteAllInBatch is the same as deleteAll"

Not necessarily. Batch methods use bulk DML and bypass entity lifecycle semantics.

### "Bulk DELETE is faster in every case"

No. FK checks, triggers, indexes, locks, transaction logs, cache cleanup, and multi-table inheritance can add substantial cost.

### "Bulk soft delete still runs @SQLDelete per entity"

Do not assume this. Bulk mutations follow a different execution path; verify provider version and actual SQL.

## 44. Checklist Before Converting Entity Remove to Bulk Delete

Before replacing a `remove` loop with bulk DML, answer:

1. Are any associations relying on `CascadeType.REMOVE`?
2. Are any children deleted via `orphanRemoval`?
3. Do `@PreRemove`, `@PostRemove`, or listeners perform business logic?
4. Do audits/Envers/Spring Data auditing need one record per entity?
5. Are events/outbox records/notifications emitted from lifecycle?
6. Do schema FKs allow deleting the parent directly?
7. Is DB `ON DELETE CASCADE` present, and does it match domain semantics?
8. Are managed entities in the persistence context affected by the bulk op?
9. Are there pending changes to flush before bulk?
10. Is clear/refresh needed after bulk?
11. Are optimistic locking/version checks required?
12. Are soft-delete/custom `@SQLDelete` mappings present?
13. Does entity inheritance span multiple tables?
14. Are tenant/security predicates explicit in the DML?
15. Does the SQL have proper indexes and query plans?
16. Is the transaction too large or holding locks too long?
17. Are chunking, checkpointing, and retries needed?
18. Does native SQL need cache synchronization/eviction?
19. Have tests run against the real DBMS/version?
20. If the bulk operation fails midway, are rollback/recovery behaviors right?

## 45. Process for Implementing a Safe Bulk Delete

```mermaid
flowchart TD
    A["Identify entity set to delete"] --> B["Check cascades, callbacks, audits, versions"]
    B --> C{"Need per-row entity lifecycle?"}
    C -->|Yes| D["Entity remove in chunks\nflush + clear"]
    C -->|No| E["Design bulk JPQL/HQL/SQL"]
    E --> F["Check FKs, DB cascades,\nindexes, and tenant predicates"]
    F --> G["Flush pending managed changes"]
    G --> H["Execute bulk DML in transaction"]
    H --> I["Check affected count / DB errors"]
    I --> J["Clear or refresh persistence context"]
    J --> K["Commit and publish outbox after commit"]
    D --> L["Commit/rollback per batch policy"]
    K --> M["Integration tests on real DBMS"]
    L --> M
```

Recommended implementation sequence:

**Business design:** determine hard vs. soft delete, child lifecycles, audits, events, and concurrency.

**Data design:** verify FKs, DB cascades, unique/check constraints, indexes, and inheritance schemas.

**Query design:** use explicit predicates, bind parameters, tenant scopes, and batch/chunk strategies.

**Persistence context management:** flush pending work before bulk if needed, clear/refresh after bulk by impact scope.

**Transaction management:** decide between whole-operation atomicity vs. per-chunk commits; define retries and idempotency.

**Testing:** verify callbacks/cascades do not run on bulk, DB cascades do run, stale state is handled, version semantics, and execution plans.

## 46. Summary: Same Row Deleted, Different Lifecycles

Suppose two snippets:

```java
Customer customer = entityManager.find(Customer.class, 42L);
entityManager.remove(customer);
```

and:

```java
entityManager.createQuery("""
    delete from Customer c where c.id = :id
    """)
    .setParameter("id", 42L)
    .executeUpdate();
```

can both make row `customers.id = 42` disappear from the database. Yet their ORM paths differ greatly.

**Per-entity deletion:**

- Entity is managed and transitioned to removed state.
- REMOVE cascade/orphanRemoval are applied per mapping.
- Entity callbacks/listeners can run.
- Version checking and lifecycle semantics are handled by the provider.
- Hibernate manages entity state in the persistence context.
- Can incur costs for loading entities, callbacks, and multiple mutations.

**Bulk DELETE:**

- Database processes a set of rows by predicate.
- Does not run per-entity lifecycle/cascade/callbacks.
- Does not automatically check per-entity versions.
- Persistence context does not auto-sync; managed objects can go stale.
- DB FK cascades and triggers still run per schema.
- Can substantially reduce ORM/hydration overhead, yet requires attention to SQL shape, indexes, transactions, and caches.

Principles to remember:

1. **`remove(entity)` and bulk DELETE have different semantics**, not merely different syntax.
2. **CascadeType.REMOVE and orphanRemoval do not auto-run in bulk DML.**
3. **DB ON DELETE CASCADE can still run**, yet does not invoke Hibernate entity callbacks.
4. **Bulk DML bypasses automatic optimistic locking**; if version conditions are needed, design them explicitly.
5. **The persistence context does not auto-sync after bulk**; flush before, clear/refresh after per scope.
6. **Clear affects the entire context**, not just deleted entities, and can discard unflushed pending changes.
7. **Inheritance/multi-table mappings can produce multiple SQL statements**, even from a single JPQL DELETE.
8. **Spring Data `deleteAllInBatch()` has bulk semantics**, not equivalent to deleting entities individually.
9. **Audits, events, soft deletes, and security** must be handled separately if the bulk path skips lifecycle logic.
10. **Bulk usually suits set-based cleanup**, whereas entity remove suits cases where each entity has individual business behavior on deletion.

The right choice is not about fewer lines of code. Start from **the domain's deletion semantics**, identify side effects and invariants to protect, and then choose entity lifecycle or bulk DML with matching transaction, database constraint, and persistence-context handling.
