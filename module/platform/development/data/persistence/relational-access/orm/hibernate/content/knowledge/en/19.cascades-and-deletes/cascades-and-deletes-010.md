# Verifying Deletion Impact with Row Counts and Actual SQL in Hibernate

When an entity is deleted in Hibernate, a single `remove()` call or collection removal operation can lead to very different SQL. Deleting a `PurchaseOrder` might delete `OrderLine`s via cascade, delete rows in a join table, trigger a foreign key `ON DELETE CASCADE`, or merely update a `deleted` flag if the system uses soft delete. Therefore, seeing a `DELETE` line in logs **is not enough to conclude the full data impact**.

To verify accurately, combine three types of evidence:

1. **Per-table record counts before and after the operation** to know what data actually remains.
2. **SQL executed by Hibernate/JDBC** to know which statements, predicates, and bound parameters the ORM sent.
3. **Affected row counts and transaction status** to know how many rows a statement touched, whether it committed or rolled back, and whether optimistic locking conflicts occurred.

This lesson explains how to verify entity deletes, cascades, orphan removal, many-to-many links, bulk JPQL/native SQL, database cascades, and soft deletes. You must also distinguish the number of entities Hibernate processes from the number of SQL rows actually changed by the database, as those two numbers are not always identical.

## 1. First Define What "Delete" Means

In JPA/Hibernate, multiple mechanisms can make data vanish from query results. They have different semantics and SQL.

| Mechanism | Main behavior | Typical SQL |
| --- | --- | --- |
| `EntityManager.remove(entity)` | Marks managed entity for deletion per lifecycle | `DELETE` on flush |
| `CascadeType.REMOVE` | Propagates remove operation to related entities per mapping | Multiple `DELETE`s |
| `orphanRemoval = true` | Deletes child entity when removed from owning relationship | `DELETE` child entity |
| Deleting many-to-many link | Removes row in join table; shared entities remain | `DELETE` join table |
| Foreign key `ON DELETE CASCADE` | Database auto-deletes child rows when parent row is deleted | May show only parent `DELETE` |
| JPQL bulk delete | Bulk deletes directly via bulk DML, bypassing per-entity lifecycle | One or more bulk SQLs |
| Native SQL delete | Application sends SQL directly to database | The written SQL statement |
| Soft delete | Marks record deleted while retaining row | Usually `UPDATE` |

Before measuring row counts, write down explicit expectations:

- Should deleting an order delete all order lines?
- Should deleting an article delete shared tags, or only links?
- Should removing a task from a project delete the task from the database?
- Does the system use hard delete or soft delete?
- Does the database have FK cascades or does Hibernate emit individual DELETEs?
- Are there audit/history tables that must be preserved?

Without clear semantics, "deleted" row counts have no baseline for comparison.

## 2. Distinguish Deleted Entities, Deleted Links, and Deleted Rows

Consider an order model:

```text
PurchaseOrder
    id = 100
    |
    +-- OrderLine #1
    +-- OrderLine #2
    +-- OrderLine #3
```

Suppose the tables are:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    purchase_order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (purchase_order_id)
        REFERENCES purchase_orders(id)
);
```

When deleting `PurchaseOrder#100`, the outcome depends on mapping and constraints:

- No cascade and children not deleted first: database may reject due to FK.
- With `CascadeType.REMOVE`: Hibernate may delete `OrderLine`s and then delete `PurchaseOrder`.
- With FK `ON DELETE CASCADE`: database may auto-delete `order_lines` rows when the parent is deleted.
- With soft delete: parent may just be flagged, while children may be kept or handled per separate policy.

**Do not infer behavior solely from service method names.** Read mappings, actual DDL, and executed SQL.

## 3. Establish a Row-Count Baseline Before Deletion

The most direct verification is counting related data before and after the operation. For example, before deleting order 100:

```sql
SELECT COUNT(*) AS order_count
FROM purchase_orders
WHERE id = 100;

SELECT COUNT(*) AS line_count
FROM order_lines
WHERE purchase_order_id = 100;
```

Assumed result:

| Table | Rows before delete |
| --- | ---: |
| `purchase_orders` | 1 |
| `order_lines` | 3 |

After performing the deletion and transaction commit, rerun:

```sql
SELECT COUNT(*) AS order_count
FROM purchase_orders
WHERE id = 100;

SELECT COUNT(*) AS line_count
FROM order_lines
WHERE purchase_order_id = 100;
```

If hard delete succeeded and policy requires deleting child lines too, the expectation is:

| Table | Rows after commit | Difference |
| --- | ---: | ---: |
| `purchase_orders` | 0 | -1 |
| `order_lines` | 0 | -3 |

### Why count per table?

A query counting only the parent table can return 0 while child rows remain if mapping/constraints permit. Conversely, if children are deleted by database cascade, one parent DELETE can remove many rows in child tables without SQL logs showing individual child DELETEs.

List every table within the use case scope:

- Parent entity and child entity tables.
- Many-to-many join tables.
- `@ElementCollection` tables.
- Secondary tables from inheritance mappings or `@SecondaryTable`.
- Audit/history/outbox tables if deletion rules touch them.
- Soft-deleted tables if records are merely flagged.

### Count by specific keys, not just full-table counts

A full-table count:

```sql
SELECT COUNT(*) FROM order_lines;
```

can be skewed by other transactions inserting/deleting rows concurrently. When checking one order, filter by the aggregate's key:

```sql
SELECT COUNT(*)
FROM order_lines
WHERE purchase_order_id = :order_id;
```

If data is multi-tenant, include tenant in the predicate per the model:

```sql
SELECT COUNT(*)
FROM order_lines
WHERE tenant_id = :tenant_id
  AND purchase_order_id = :order_id;
```

This checks the exact data scope and avoids mixing records sharing local IDs across tenants.

### Baselines must be compared under consistent conditions

If baseline and post-delete counts are taken at two different times, other transactions can modify data in between. In integration tests, use isolated fixtures and clear transaction boundaries. In production, use ID/tenant/correlation IDs or audit events to correlate operations rather than relying on total table row counts.

## 4. Deleting Entities with `EntityManager.remove()`

Entity example:

```java
import jakarta.persistence.CascadeType;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(
        mappedBy = "purchaseOrder",
        cascade = CascadeType.REMOVE
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() {
        return id;
    }
}
```

Inside a transaction:

```java
@Transactional
public void deleteOrder(Long orderId) {
    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId
    );

    if (order == null) {
        return;
    }

    em.remove(order);
}
```

`remove` requests JPA to transition the managed entity to removed state. SQL is usually executed at flush or commit, not necessarily right on the `em.remove(order)` line.

### Checking row counts before and after within a transaction

```java
@Transactional
public DeleteResult deleteOrderAndCount(Long orderId) {
    long linesBefore = em.createQuery(
        "select count(l) from OrderLine l " +
        "where l.purchaseOrder.id = :id",
        Long.class
    )
    .setParameter("id", orderId)
    .getSingleResult();

    PurchaseOrder order = em.find(
        PurchaseOrder.class,
        orderId
    );

    if (order == null) {
        return new DeleteResult(false, 0, linesBefore);
    }

    em.remove(order);
    em.flush();

    long linesAfter = em.createQuery(
        "select count(l) from OrderLine l " +
        "where l.purchaseOrder.id = :id",
        Long.class
    )
    .setParameter("id", orderId)
    .getSingleResult();

    return new DeleteResult(
        true,
        linesBefore - linesAfter,
        linesAfter
    );
}
```

The example assumes `DeleteResult` is a DTO with a matching constructor. Note:

- `flush` sends pending SQL to the DB inside the current transaction; **it does not commit**.
- The count query after flush observes state within the transaction per isolation and database rules.
- If the transaction rolls back after the method returns, flushed changes can still be undone. A DTO computed pre-commit is not final proof of durable data.
- If a database FK cascade exists, the post-flush count query can see children already deleted, even though Hibernate did not emit individual child DELETEs.
- If soft delete is used, a count query lacking an active predicate may still count the row; check flag/deletion columns per application semantics.

For post-commit verification tests, open a new transaction/context or run an independent query after the delete transaction completes.

## 5. Cascade REMOVE: Verifying Child Entity Delete Counts

`CascadeType.REMOVE` propagates remove from parent entity to cascade-configured associations.

```java
@OneToMany(
    mappedBy = "purchaseOrder",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines = new ArrayList<>();
```

If an order has three lines, Hibernate can delete the child entities and then the parent entity. Illustrative SQL:

```sql
DELETE FROM order_lines
WHERE id = ?;

DELETE FROM order_lines
WHERE id = ?;

DELETE FROM order_lines
WHERE id = ?;

DELETE FROM purchase_orders
WHERE id = ?;
```

This is one shape you may observe when Hibernate emits per-entity deletes; real SQL may be batched or differ by mapping/dialect.

### Verify cascade is configured on the right association

If the child entity has:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "purchase_order_id")
private PurchaseOrder purchaseOrder;
```

then REMOVE cascade is usually placed on the parent side managing child lifecycles. Do not carelessly put REMOVE cascade on `@ManyToOne`, because deleting one child could propagate upward and delete the parent or shared data.

### Cascade REMOVE does not mean database FK cascade

Two independent mechanisms:

- `CascadeType.REMOVE` is lifecycle cascade at the JPA/provider layer.
- `ON DELETE CASCADE` is referential action behavior in the database.

A project may use either one or combine them per mapping/DDL. When measuring SQL, know which mechanism is actually handling child rows.

## 6. `orphanRemoval = true`: Deleting Children When Removed from a Relationship

With composition relationships, a child entity may not exist independently of the parent. For example, an `OrderLine` removed from an order's list must also be deleted from the database.

```java
@OneToMany(
    mappedBy = "purchaseOrder",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Domain method:

```java
public void removeLine(OrderLine line) {
    lines.remove(line);
    line.setPurchaseOrder(null);
}
```

Inside a transaction:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
OrderLine line = findLine(order, lineId);

order.removeLine(line);
em.flush();
```

Hibernate can emit DELETE for the orphaned child entity. Removing from the collection **does not mean** the child entity is merely detached from the Persistence Context; with orphan removal, lifecycle semantics require deleting it.

### Verifying exact scope

Before deleting one line:

```sql
SELECT COUNT(*)
FROM order_lines
WHERE id = :line_id
  AND purchase_order_id = :order_id;
```

After flush/commit:

```sql
SELECT COUNT(*)
FROM order_lines
WHERE id = :line_id;
```

Hard-delete expectation: 1 before, 0 after. Also confirm the parent still exists:

```sql
SELECT COUNT(*)
FROM purchase_orders
WHERE id = :order_id;
```

Expected: 1. This verifies that removing a child did not accidentally delete the parent.

### Do not use orphan removal for shared entities

If the same child entity is shared by multiple parents, one parent removing the link should not automatically delete the entity from the database. Orphan removal fits when children fall under the parent's lifecycle ownership. For shared data, usually only the link should be deleted.

## 7. Many-to-Many: Deleting Links, Not Necessarily Target Entities

Suppose `Article` and `Tag` have a many-to-many relationship:

```java
@ManyToMany
@JoinTable(
    name = "article_tags",
    joinColumns = @JoinColumn(name = "article_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private Set<Tag> tags = new HashSet<>();
```

One tag can be shared across many articles. When removing a tag from an article:

```java
article.removeTag(tag);
```

usually the desired impact is deleting the row in join table `article_tags`, not deleting the `Tag` entity.

Illustrative SQL:

```sql
DELETE FROM article_tags
WHERE article_id = ?
  AND tag_id = ?;
```

Expected row counts:

| Table | Before | After |
| --- | ---: | ---: |
| `articles` | 1 | 1 |
| `tags` | 1 | 1 |
| `article_tags` for that pair | 1 | 0 |

If deleting the article entirely, its link rows can be deleted; yet shared tags must still exist if referenced by other articles.

### Do not carelessly cascade REMOVE across shared entities

`CascadeType.REMOVE` on many-to-many can delete target entities used by multiple owners. Normally, deleting the link suffices. Only delete target entities when business rules genuinely require it and all references have been handled.

### Count the join table separately

Counting `tags` does not reveal how many associations were deleted. Query the join table:

```sql
SELECT COUNT(*)
FROM article_tags
WHERE article_id = :article_id;
```

If an article has three tags and only one is removed, join table rows drop from 3 to 2; `tags` row count remains unchanged.

## 8. `@ElementCollection`: Deleting Value Rows Dependent on Owner

`@ElementCollection` stores basic values or embeddables without independent entity identities.

Example:

```java
@ElementCollection
@CollectionTable(
    name = "user_phone_numbers",
    joinColumns = @JoinColumn(name = "user_id")
)
@Column(name = "phone_number")
private Set<String> phoneNumbers = new HashSet<>();
```

When deleting the owner, rows in the collection table are handled per collection mapping/lifecycle. When removing a phone number from the Set, Hibernate deletes the corresponding row.

SQL may be:

```sql
DELETE FROM user_phone_numbers
WHERE user_id = ?
  AND phone_number = ?;
```

Verification:

```sql
SELECT COUNT(*)
FROM user_phone_numbers
WHERE user_id = :user_id;
```

Do not count phone number entities via JPA entity counts because collection values are not independent entities. Query the collection table directly or query the corresponding collection.

## 9. Database Foreign Key `ON DELETE CASCADE`

The database can automatically delete child rows when a parent is deleted:

```sql
CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    purchase_order_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    CONSTRAINT fk_line_order
        FOREIGN KEY (purchase_order_id)
        REFERENCES purchase_orders(id)
        ON DELETE CASCADE
);
```

The application sends only:

```sql
DELETE FROM purchase_orders
WHERE id = ?;
```

The database handles child rows via the FK.

### Why don't SQL logs show DELETEs for each child?

Hibernate's SQL logger normally logs statements Hibernate sends. If the database cascades automatically, child DELETEs happen inside the database engine, not as individual JDBC SQL statements sent by Hibernate. Hence logs may show only one parent DELETE.

To verify impact:

1. Check actual DDL/FKs in the database, not just Java annotations.
2. Count child rows by parent before deletion.
3. Perform parent deletion and commit.
4. Recount child rows in a new context/transaction.
5. If detailed confirmation is needed, inspect audits/triggers or DBMS observability tools.

### Does JDBC update count include child rows from FK cascade?

Typically, the row count returned for a parent DELETE reflects rows directly affected by that statement; **do not treat it as total rows deleted across all FK cascades**. Details can vary by DBMS/driver, yet you must not assume `executeUpdate()` returns 4 simply because one parent and three children were deleted.

This is why SQL statement row counts must be paired with per-table verification queries.

### Hibernate `@OnDelete`

Hibernate has its own annotation `org.hibernate.annotations.OnDelete` to declare intent for database-level cascade behavior on associations in supported mappings:

```java
import org.hibernate.annotations.OnDelete;
import org.hibernate.annotations.OnDeleteAction;

@OneToMany(mappedBy = "purchaseOrder")
@OnDelete(action = OnDeleteAction.CASCADE)
private List<OrderLine> lines = new ArrayList<>();
```

This annotation is **Hibernate-specific**. It can affect DDL generated by Hibernate and how the provider handles the association; however, it does not automatically fix production schemas managed by migrations. Verify the actual FK has `ON DELETE CASCADE`. If the DB constraint lacks that behavior, adding the annotation alone is not enough for the database to delete children.

## 10. Bulk JPQL DELETE: Affected Entity Counts and Lifecycles Differ

JPQL bulk delete acts directly on database data:

```java
int affected = em.createQuery(
    "delete from OrderLine l " +
    "where l.purchaseOrder.id = :orderId"
)
.setParameter("orderId", orderId)
.executeUpdate();
```

`executeUpdate()` returns the number of affected entities per JPA bulk operation semantics. This number is not necessarily total physical rows modified by triggers, FK cascades, or multi-table mapping details.

### Bulk delete is not equivalent to calling remove per entity

Bulk DML:

- Does not load each entity into the Persistence Context to invoke remove lifecycle.
- Does not execute JPA REMOVE cascade like `EntityManager.remove(entity)` on each instance.
- Does not invoke entity lifecycle callbacks as per-entity removal does.
- Does not auto-synchronize entities already loaded in L1.
- Can bypass business logic living in entity helpers.

For instance, if `OrderLine` has `@PreRemove` recording audit logic, bulk delete does not invoke that callback per entity like normal remove lifecycles.

### Persistence Context must be handled

Suppose you already loaded:

```java
OrderLine line = em.find(OrderLine.class, lineId);
```

Then a bulk delete removes the corresponding row. The `line` object may remain in L1 without transitioning into sync with the database.

An intentional pattern:

```java
em.flush(); // Send pending changes before bulk DML.
int deleted = em.createQuery(
        "delete from OrderLine l " +
        "where l.purchaseOrder.id = :orderId")
    .setParameter("orderId", orderId)
    .executeUpdate();

em.clear(); // Discard potentially stale managed state.
```

`clear` affects the entire current Persistence Context. If callers still have managed entities to use, account for them becoming detached. Another option is ending the unit of work or refreshing specific entities where appropriate.

### Bulk delete can hit FKs

If `OrderLine` has another child entity referencing it, the bulk delete statement may be rejected by the database due to FKs. Bulk DML does not automatically walk entity cascade graphs. Delete in appropriate order, use designed database cascades, or choose remove lifecycles matching requirements.

## 11. Spring Data JPA `@Modifying` and Returned Row Counts

Spring Data JPA can declare modifying queries:

```java
public interface OrderLineRepository
        extends JpaRepository<OrderLine, Long> {

    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Query(
        "delete from OrderLine l " +
        "where l.purchaseOrder.id = :orderId"
    )
    int deleteAllByOrderId(@Param("orderId") Long orderId);
}
```

`executeUpdate()` is reflected as the affected entity count per bulk query semantics. Options:

- `flushAutomatically = true`: flushes Persistence Context before running the modifying query.
- `clearAutomatically = true`: clears Persistence Context after the query to reduce stale-entity risks.

An appropriate transaction is required, typically `@Transactional` on the application service or configured on repository methods per policy. `clearAutomatically` can detach all managed entities in the context, not only the deleted OrderLines.

If the method returns 3, that usually means the bulk query affected three `OrderLine` entities per provider/JPA semantics. Do not infer that:

- The database ran only a single physical SQL statement across all mappings.
- No triggers deleted extra rows.
- No other rows were cascaded.
- Persistence Contexts in other requests were updated.
- The transaction already committed successfully just because the query returned 3.

Commit can still fail after the repository method returns.

## 12. Native SQL DELETE and JDBC Update Counts

When using native SQL or plain JDBC, the application is responsible for the statements and parameter meanings.

Example:

```java
int affected = em.createNativeQuery(
    "DELETE FROM order_lines WHERE purchase_order_id = :id"
)
.setParameter("id", orderId)
.executeUpdate();
```

In plain JDBC:

```java
String sql =
    "DELETE FROM order_lines WHERE purchase_order_id = ?";

try (PreparedStatement statement =
         connection.prepareStatement(sql)) {

    statement.setLong(1, orderId);
    int affectedRows = statement.executeUpdate();

    System.out.println("Rows affected: " + affectedRows);
}
```

`executeUpdate()` returns the affected row count per the JDBC driver/database for that statement. Understand its limits:

- This is the statement's row count, not the number of Java entities previously loaded.
- FK cascades and triggers can affect extra rows not summed across all tables in the update count.
- Semantics may be rows matched vs. changed depending on statement type, DBMS, and driver.
- With batching, `executeBatch()` results can contain `SUCCESS_NO_INFO` or `EXECUTE_FAILED`, not always exact integers per command.
- Native SQL does not automatically apply JPA REMOVE/orphanRemoval cascades.
- Entities already managed in L1 can go stale after direct SQL runs.

### Do not assume `affectedRows == 0` has a single meaning

`affectedRows == 0` can mean several things:

- The ID does not exist.
- The WHERE predicate did not match.
- The entity was already deleted by another transaction.
- An optimistic version predicate no longer matched.
- The driver reports rows changed instead of matched.
- The SQL only updates when values differ.

Inspect predicates, versions, DBMS, and statement intent before interpreting.

## 13. Optimistic Locking and a DELETE Count of 0

An entity with `@Version` can be deleted using SQL carrying the old version:

```sql
DELETE FROM products
WHERE id = ?
  AND version = ?;
```

If another transaction updated the version, the predicate no longer matches and the database deletes 0 rows. Hibernate uses the row count to detect stale state/optimistic locking conflicts per provider mechanisms.

Entity example:

```java
@Entity
public class Product {

    @Id
    private Long id;

    @Version
    private Long version;
}
```

Scenario:

```text
Transaction A reads Product#10, version=4
Transaction B reads Product#10, version=4
Transaction B updates and commits, version=5
Transaction A deletes by id=10 AND version=4
Database: 0 rows deleted
Hibernate: detects stale/optimistic locking conflict
```

Therefore, a DELETE affecting 0 rows does not always mean "no data to delete"; it can signal the transaction operated on an outdated snapshot.

Do not catch the exception and keep using the same Persistence Context as if nothing failed. Roll back the unit of work and, if the use case supports retry, reload state in a new transaction.

## 14. Hibernate SQL Logs: Viewing Actual Statements

To see what SQL Hibernate actually sends, enable logging in development.

### Hibernate 6 with Spring Boot

```properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

`org.hibernate.SQL` shows generated SQL. Hibernate 6's `org.hibernate.orm.jdbc.bind` logger shows bound JDBC parameters.

### Hibernate 5

Commonly used bind loggers differ from Hibernate 6, for example:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.type.descriptor.sql.BasicBinder=TRACE
```

Exact logger names depend on version. Check logging configuration for your Hibernate version rather than copying another version's logger name and concluding bind logging is broken.

### Illustrative SQL

When deleting an order with entity cascade, logs may resemble:

```sql
delete from order_lines
where id = ?;

delete from purchase_orders
where id = ?;
```

Bind parameters can show the IDs used. If Hibernate batches, logs can show the prepared statement and batched parameters; if DB cascades, child DELETEs will not necessarily appear.

### What SQL logs tell you and what they do not

| Observable | Cannot conclude from SQL logs alone |
| --- | --- |
| Which tables are named in statements | Total rows deleted by FK cascade |
| WHERE predicates | Whether the transaction ultimately committed |
| Placeholders and bound parameters if logger enabled | All triggers that executed |
| Statement order sent by Hibernate | All side effects in the DB |
| Whether UPDATE soft delete or DELETE hard delete | Whether data was evicted in caches outside ORM |
| Bulk statement vs. per-entity delete | Whether managed entities in other sessions updated |

**Be careful with bind logging:** parameters can contain emails, addresses, customer IDs, payment info, or sensitive data. Only enable TRACE in controlled environments and disable it after diagnostics.

## 15. Using Hibernate Statistics to Measure ORM Activity

Hibernate has a Statistics mechanism to observe ORM activity counts at the SessionFactory level. It can be enabled:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
```

Or configured via equivalent persistence unit/Hibernate properties.

Obtaining statistics from `SessionFactory`:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();

statistics.clear();

// Execute delete use case here.

System.out.println(
    "Entity delete count = " +
    statistics.getEntityDeleteCount()
);

System.out.println(
    "Collection remove count = " +
    statistics.getCollectionRemoveCount()
);

System.out.println(
    "Prepared statement count = " +
    statistics.getPrepareStatementCount()
);
```

Useful metrics depending on Hibernate version include:

- `getEntityDeleteCount()`: number of entity deletions Hibernate recorded in statistics.
- `getCollectionRemoveCount()`: number of collection removals recorded.
- `getPrepareStatementCount()`: number of prepared statements prepared.
- `getEntityInsertCount()`/`getEntityUpdateCount()`: useful for spotting unexpected operations.
- Query/cache statistics if enabled and supported by the provider.

### Statistics is not a physical row-count report

One entity can map to multiple tables; one SQL statement can affect multiple rows; database cascades can delete child rows without Hibernate issuing separate deletes; triggers can modify other tables. Bulk DML also has its own semantics.

Thus `entityDeleteCount` **is not synonymous with total database rows deleted**. Use Statistics to observe ORM behavior, and use SQL/JDBC/DB queries to verify real row counts.

Statistics are normally shared at SessionFactory scope and can aggregate activity across concurrent requests/transactions. Calling `statistics.clear()` in a live application serving traffic can wipe metrics from other threads. In production, do not reset global statistics to measure a single request without controls. In sequential integration tests in an isolated environment, clearing before/after tests can be useful.

## 16. `StatementInspector`: Observing SQL Before Execution

Hibernate provides `org.hibernate.resource.jdbc.spi.StatementInspector` to inspect or transform SQL statements before JDBC execution, depending on configuration.

Observation-only example:

```java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public class LoggingStatementInspector
        implements StatementInspector {

    @Override
    public String inspect(String sql) {
        System.out.println("Hibernate SQL: " + sql);
        return sql; // Return statement unchanged.
    }
}
```

Configurable via the corresponding property:

```properties
hibernate.session_factory.statement_inspector=com.example.LoggingStatementInspector
```

`StatementInspector` is useful for collecting SQL statements Hibernate prepares, classifying DELETE/UPDATE/SELECT, and checking whether any unexpected SQL targets other tables.

However, the inspector receives **the SQL string**, not the post-execution JDBC update count. It cannot by itself tell how many rows were deleted. To measure affected rows, observe at the JDBC/driver layer or query the database afterward.

Do not modify SQL inside an inspector merely for logging. Altering statements can break semantics, parameter positions, caching, or ORM correctness.

## 17. Observing JDBC Update Counts with a Proxy

If you need per-statement row counts, use a JDBC/DataSource proxy to observe `executeUpdate`, `executeLargeUpdate`, or `executeBatch` calls and their return values. Libraries like datasource-proxy or P6Spy can support logging/metrics depending on configuration.

Instrumentation can record:

```text
SQL statement
Bind parameters (sensitive data masked)
Execution time
Update count / batch result if provided by driver
Transaction/correlation context
```

Illustrative log entry:

```text
statement = DELETE FROM order_lines WHERE id = ?
parameter = [masked-or-safe-id]
updateCount = 1
durationMs = 3
transactionId = ...
```

When using a proxy, ensure it does not alter transaction semantics, does not log sensitive plaintext, and does not introduce excessive overhead.

### Batch results may not be exact numbers

JDBC `executeBatch()` returns an array of results. Values can be:

- Number of affected rows.
- `Statement.SUCCESS_NO_INFO`: statement succeeded without an exact row count.
- `Statement.EXECUTE_FAILED`: statement failed in the batch if the driver continued executing.

Thus, if Hibernate batches DELETEs, a log showing only statement count or batch count is not necessarily enough to confirm how many individual entity rows were deleted.

JDBC update counts normally describe direct statements. FK cascades, triggers, stored procedures, and operations occurring inside the database may not be added into that number as desired. Re-querying related tables is a necessary verification step.

## 18. Verifying Hard Delete and Soft Delete

### Hard delete

Hard delete physically removes the row:

```sql
DELETE FROM products
WHERE id = 10;
```

After commit, querying by ID no longer returns the row:

```sql
SELECT COUNT(*)
FROM products
WHERE id = 10;
```

Expected: 0.

### Soft delete

Soft delete keeps the row while marking status:

```sql
UPDATE products
SET deleted = TRUE
WHERE id = 10;
```

After commit:

```sql
SELECT COUNT(*)
FROM products
WHERE id = 10;
```

The result is still 1. Active query:

```sql
SELECT COUNT(*)
FROM products
WHERE id = 10
  AND deleted = FALSE;
```

The result is 0.

Therefore, the question "how many rows were deleted?" must distinguish physically deleted rows, rows marked deleted, active row reduction, and audit/history rows preserved.

### Hibernate soft-delete mappings

Hibernate supports several ways to implement soft delete depending on version, such as custom SQL via `@SQLDelete` combined with restrictions/filters, or the `@SoftDelete` annotation in newer supported versions.

Conceptual custom delete SQL example:

```java
@SQLDelete(
    sql = "UPDATE products SET deleted = true WHERE id = ?"
)
@Entity
@Table(name = "products")
public class Product {
    // ...
}
```

This is Hibernate-specific illustration; SQL must match actual schemas and mappings, especially if the entity uses `@Version` because delete SQL may need a version predicate. Filtering out deleted records on reads must be configured separately; merely replacing DELETE with UPDATE does not automatically hide rows from all queries.

When measuring soft delete, look for **UPDATE** in SQL logs and count flag columns, rather than expecting a DELETE.

## 19. Checking Triggers, Audits, and FK Cascades in the Database

A DELETE statement can trigger additional database actions:

- Triggers recording history.
- Triggers deleting secondary data.
- FK cascade deleting children.
- FK set null updating foreign keys.
- Stored procedures executing multiple statements.
- DBMS-specific rules or mechanisms.

For example, an audit trigger can insert a row:

```sql
INSERT INTO product_delete_audit(product_id, deleted_at)
VALUES (OLD.id, CURRENT_TIMESTAMP);
```

After deleting a product, `products` row count drops by 1 while `product_delete_audit` row count increases by 1. That is an intentional impact, not a counting bug.

Hibernate logs the statements it sends to the DB; triggers run inside the database engine. To know whether triggers fired, check trigger definitions, audit tables, or DBMS monitoring tools.

To verify results, ensure the delete transaction committed; open a new read transaction/connection with appropriate routing; query parent, child, join, and audit tables. If reading from a replica, account for replication lag. A query inside the deleting transaction itself prior to commit does not prove data is durable after commit.

## 20. SQL Ordering and Foreign Keys

When deleting a parent with child FKs without cascade, the database requires proper order:

```sql
DELETE FROM order_lines
WHERE purchase_order_id = 100;

DELETE FROM purchase_orders
WHERE id = 100;
```

If deleting parent first, the database can return a foreign key constraint error because children still reference it.

Hibernate normally orders actions during flush by dependencies and mappings, yet you should not rely on a specific SQL order unnecessarily. With multiple associations, circular references, or deferred constraints, inspect actual SQL and DDL.

For example, one use case might have three child rows deleted, one parent row deleted, three join rows deleted, and one audit row inserted. Reports should record counts per table and operation type, not just one combined total.

## 21. Integration Testing: Verifying Both Data and SQL

A thorough test for deletion should verify:

1. Data state prior to the operation.
2. Delete operation invoked inside the right transaction.
3. Result after commit from a new context.
4. Row counts in all related tables.
5. SQL/logs if the test must confirm a specific ORM strategy.
6. Error/rollback cases if the use case requires them.

### JPA test example

```java
@Test
void deletingOrderRemovesItsLines() {
    Long orderId = createOrderWithThreeLines();

    long before = countLines(orderId);
    assertEquals(3L, before);

    deleteOrderInTransaction(orderId);

    // Read in a new context/transaction.
    assertEquals(0L, countOrder(orderId));
    assertEquals(0L, countLines(orderId));
}
```

This is an illustrative pseudo-test; helpers `createOrderWithThreeLines`, `deleteOrderInTransaction`, and count methods must actually open/commit their respective transactions. Do not use the same managed instance to conclude DB data was deleted.

If the goal is verifying whether Hibernate emits per-child deletes or relies on database cascade, combine SQL loggers or `StatementInspector`, Hibernate Statistics, JDBC proxies, and post-commit SQL queries.

Do not lock tests to exact SQL statement counts if batching, dialects, or Hibernate versions may change while data semantics remain right. Only assert exact SQL shapes when that is genuinely an architectural/performance requirement of the system.

### Verifying rollback

For example, an operation deletes children and then hits an error before commit. If the transaction rolls back, rows must remain:

```text
Before: order_lines = 3
Delete operation + later failure
Rollback
After in new transaction: order_lines = 3
```

This verifies atomicity. SQL DELETEs may have appeared in logs before rollback; that **does not mean the data was durably deleted**.

## 22. Counting Rows via JPA Queries

JPQL count query:

```java
long count = em.createQuery(
    "select count(l) from OrderLine l " +
    "where l.purchaseOrder.id = :orderId",
    Long.class
)
.setParameter("orderId", orderId)
.getSingleResult();
```

Using a Spring Data repository:

```java
long countByPurchaseOrderId(Long orderId);
```

Keep in mind:

- `count(entity)` counts entities per query semantics, not all physical rows across all mapped tables.
- If an entity uses multi-table inheritance, one entity can correspond to multiple physical rows.
- If a query includes joins that multiply rows, use `count(distinct ...)` when aiming to count unique entities.
- If soft delete/filters are active, the query may count only active entities.
- If tenant filters are enabled, counts may include only the current tenant.
- To verify physical rows, direct SQL against each table provides clearer evidence.

Example where a join multiplies results:

```sql
SELECT COUNT(DISTINCT o.id)
FROM purchase_orders o
JOIN order_lines l ON l.purchase_order_id = o.id;
```

Use counts appropriate to your goal, avoiding confusing joined result row counts with entity counts or root table row counts.

## 23. Bulk Delete in Spring Data: Flush and Clear Are Part of Verification

Repository example:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Query("delete from OrderLine l where l.purchaseOrder.id = :orderId")
int deleteLines(@Param("orderId") Long orderId);
```

Service:

```java
@Transactional
public int removeLines(Long orderId) {
    long before = repository.countByPurchaseOrderId(orderId);

    int affected = repository.deleteLines(orderId);

    long after = repository.countByPurchaseOrderId(orderId);

    return affected;
}
```

In this example, `clearAutomatically` can cause other managed entities in the same Persistence Context to become detached as well. Furthermore, count queries after bulk delete remain subject to transaction isolation and query semantics. If other entities are needed afterward, review service/transaction design or avoid clearing the entire context.

Do not return `before - after` as an "exact SQL row count" if query filters, concurrent writers, or DB cascades change the scope. State clearly that it is **the entity count difference measured by JPQL**.

## 24. Batching DELETEs and Reading the Metrics

Hibernate can group multiple DELETEs into JDBC batches if batching config and mappings permit. Then:

- SQL logs may show one prepared statement bound with multiple parameter sets.
- The JDBC driver returns batch results.
- Some drivers return exact row counts, while others may return `SUCCESS_NO_INFO`.
- A single flush may send multiple batches.
- Batch ordering is influenced by dependencies between entities and FKs.

Hibernate configuration example:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_updates=true
hibernate.order_inserts=true
```

These properties illustrate batching/DML ordering configuration; exact DELETE batching capability also depends on Hibernate version, identifier strategy, driver, and mapping. `order_updates` is not a guarantee that every DELETE will be ordered as desired.

### Why does statement count differ from row count?

One batch with 50 executions might delete 50 rows, yet an execution can also affect 0 or many rows depending on the statement. Conversely, a single conditional DELETE can remove hundreds of rows with one statement.

Distinguish:

- SQL statements sent.
- Executions inside a batch.
- Row counts reported by the driver.
- Entity lifecycle deletes recorded by Hibernate.
- Actual physical rows remaining after commit.

## 25. Special Mapping Cases

### Inheritance

With `InheritanceType.JOINED`, a subclass entity can have data in both base and subclass tables. Deleting one entity may require deleting multiple physical rows. Counting entities with JPQL does not necessarily equal total SQL rows.

### Secondary tables

Entities using `@SecondaryTable` can store data across multiple tables. Deleting one entity can affect rows in primary and secondary tables. Count both.

### Collection tables

`@ElementCollection` stores values in a separate table. Deleting the owner or clearing the collection can delete those rows. Check the collection table directly.

### Many-to-many join tables

Deleting an association removes join table rows; entities at both ends may still exist. Do not add join row counts into deleted entity counts.

### Soft delete

SQL may be an UPDATE; physical rows remain. Count active/deleted rows by status columns.

### Database triggers and FK actions

Changes occurring inside the DB may not appear as separate JDBC statements. Query related/audit tables to verify.

## 26. Common Mistakes When Verifying Deletion Impact

### Mistake 1: only checking whether logs contain DELETE

Seeing DELETE in logs does not prove the transaction committed; not seeing child DELETEs does not prove children remain if database cascade handled them.

**Fix:** verify SQL, commit status, and post-commit row counts in each table.

### Mistake 2: only counting the parent table

Parent count reaches 0 while child/join/collection rows may still remain or have been cascaded invisibly.

**Fix:** list every related table and count by foreign key/owner ID.

### Mistake 3: confusing REMOVE cascade with FK ON DELETE CASCADE

One is coordinated by JPA/provider, while the other is executed by the database.

**Fix:** inspect both Java annotations/mappings and actual FK DDL.

### Mistake 4: using bulk JPQL expecting callbacks to run

Bulk DML does not run per-entity remove lifecycles like `EntityManager.remove`.

**Fix:** if callbacks/cascades are needed, use entity lifecycles or implement bulk side effects explicitly.

### Mistake 5: forgetting the Persistence Context after bulk delete

Entities already loaded in L1 can still retain old state.

**Fix:** flush beforehand, clear/refresh or close context per appropriate scope.

### Mistake 6: treating `executeUpdate()` as total rows across all tables

JDBC update counts and JPQL affected entity counts do not reliably include all FK cascades/triggers.

**Fix:** verify per table via queries or audits.

### Mistake 7: thinking a DELETE log means data is permanently deleted

Transactions can roll back after DELETE has executed.

**Fix:** confirm commit and query in a new transaction.

### Mistake 8: checking before/after in the same Persistence Context and trusting caches

L1, query caches, or filters can affect results; managed objects may be stale.

**Fix:** use physical SQL queries or a new EntityManager after commit when verifying DB state.

### Mistake 9: counting whole tables in live traffic

Other transactions can insert/delete data during measurement.

**Fix:** filter by ID/tenant/business key and use isolated fixtures or consistent snapshots.

### Mistake 10: confusing link deletion with entity deletion

Removing a tag from an article only deletes the join table row; the tag still exists.

**Fix:** count join tables and target entity tables separately.

### Mistake 11: soft deleting while counting only physical rows

Rows remain, so total counts do not drop.

**Fix:** count active/deleted by flag or timestamp and verify SQL is UPDATE.

### Mistake 12: ignoring FK constraints during bulk delete

Bulk DML does not walk entity cascades and can be rejected by FKs.

**Fix:** handle children first, use configured FK cascades, or pick the right entity lifecycle.

### Mistake 13: treating Hibernate Statistics as exact physical row counts

Statistics reflect ORM events/activity, not total physical DB rows.

**Fix:** combine Statistics with JDBC row counts and DB queries.

### Mistake 14: logging sensitive bind parameters

TRACE can expose personal data or tokens.

**Fix:** mask/redact parameters, enable only in safe environments, and disable after diagnostics.

### Mistake 15: thinking a row count of 0 only means nonexistent

A DELETE with `WHERE id=? AND version=?` can affect 0 rows because the version changed.

**Fix:** classify stale state/conflicts instead of always reporting "not found."

### Mistake 16: assuming batching always returns exact row counts

Drivers can return `SUCCESS_NO_INFO` or other batch results.

**Fix:** interpret batch counts per JDBC driver; use post-commit data checks as final proof.

## 27. End-to-End Verification Process for a Delete Operation

You can apply the following workflow in development or integration tests:

**Step 1 — State business expectations clearly**

For example: deleting a `PurchaseOrder` must delete 1 parent, 3 `OrderLine`s, 3 association rows; leave shared `Product`/`Tag` entities untouched.

**Step 2 — Inspect mappings and DDL**

Check `CascadeType.REMOVE`, `orphanRemoval`, owning sides, join tables, FKs, `ON DELETE CASCADE`, and soft-delete policies.

**Step 3 — Capture baseline**

Count by ID/tenant across every related table and save results.

**Step 4 — Execute in the proper transaction**

Invoke the JPA/Hibernate API or bulk/native SQL matching the goal. Record correlation IDs if linking logs.

**Step 5 — Observe SQL**

Enable SQL logging/`StatementInspector` or a JDBC proxy in test environments. Inspect statements, predicates, redacted parameters, and batching behavior.

**Step 6 — Observe row/entity counts**

Use Hibernate Statistics to see how many entity/collection operations the ORM recorded; use JDBC update counts for statement row counts; do not equate the two.

**Step 7 — Confirm transaction**

Verify commit succeeded. If rolled back, data may remain even though SQL DELETE appeared in logs.

**Step 8 — Re-read from DB**

In a new transaction/context, count every table and check parent, child, join, collection, and audit/soft-delete rows.

**Step 9 — Compare against expectations**

Record differences per table and explain extra rows from triggers/FKs/soft deletes if present.

**Step 10 — Test errors and concurrency**

Test rollbacks, FK violations, optimistic conflicts, and two concurrent deletes when those are risks for the use case.

## 28. Example Verification Report

A technical report should separate each metric type:

```text
Use case: delete PurchaseOrder#100
Transaction: committed
Deletion policy: hard delete
ORM mapping: cascade REMOVE from PurchaseOrder to OrderLine

Database row counts:
    purchase_orders: 1 -> 0 (deleted 1)
    order_lines:     3 -> 0 (deleted 3)
    order_tags:      2 -> 0 (deleted 2)
    products:        2 -> 2 (unchanged)
    tags:            2 -> 2 (unchanged)
    delete_audit:    0 -> 1 (inserted 1)

Observed SQL:
    DELETE order_lines ... (batched)
    DELETE order_tags ...
    DELETE purchase_orders ...
    INSERT delete_audit ...

Hibernate statistics:
    entityDeleteCount: ...
    collectionRemoveCount: ...
    prepareStatementCount: ...

Conclusion:
    Parent, child and join rows were removed as intended.
    Shared Product/Tag entities remain.
    Audit row was created.
```

Ellipses indicate where actual measured numbers belong. Do not fabricate numbers for reports. If a database FK cascade performed child deletion, Observed SQL must explicitly note that only the parent DELETE appeared in JDBC logs and child counts were verified by post-commit queries.

## 29. Self-Check Questions

**1. Why doesn't a single DELETE statement in SQL logs prove the whole entity graph was deleted?**

Because children might remain, might have been deleted by FK cascade, might be retained per mapping, or the transaction might roll back. Check each table and commit outcome.

**2. How does `CascadeType.REMOVE` differ from `ON DELETE CASCADE`?**

Cascade REMOVE is lifecycle propagation at the JPA/Hibernate layer; `ON DELETE CASCADE` is a referential action in the database.

**3. What effect does `orphanRemoval = true` have when removing a child from a collection?**

The orphaned child can be deleted from the database per lifecycle semantics, rather than merely removed from the in-memory collection.

**4. Does removing a Tag from a many-to-many Article require deleting the Tag entity?**

Normally no. It only deletes the association row in the join table; the Tag may be used by other Articles.

**5. What does bulk JPQL `executeUpdate()` return?**

The number of affected entities per JPA/provider bulk operation semantics, not the sum of all physical rows touched by triggers/FK cascades.

**6. Does bulk JPQL DELETE invoke `@PreRemove` for each entity?**

No, not per entity removal lifecycle. Bulk DML bypasses normal entity callbacks/cascades.

**7. Why is clear/refresh needed after native or bulk delete?**

Entities already loaded in the Persistence Context can still hold stale state after the database was modified directly.

**8. Does `em.flush()` mean the transaction has committed?**

No. Flush sends pending SQL inside the transaction; rollback can still undo those changes.

**9. Does JDBC update count reliably include child rows deleted by FK cascade?**

Do not assume so. Update counts usually describe the direct statement; query each table to verify.

**10. Is Hibernate Statistics the total number of physical rows deleted?**

No. It reflects ORM activity, such as entity deletes/collection removals, not every row changed in the database.

**11. If a DELETE with `WHERE id=? AND version=?` returns 0 rows, what could it mean?**

The entity might not exist or its version changed, indicating an optimistic locking conflict/stale state.

**12. Does soft delete reduce physical row counts?**

Not necessarily. Soft delete usually UPDATEs a flag or timestamp; the row remains, though no longer active.

**13. Why must we re-read in a new transaction/context after commit?**

To avoid relying on managed state/caches of the old Persistence Context and verify data actually committed.

**14. Does `StatementInspector` report how many rows were deleted?**

No. It observes/inspects SQL before execution; JDBC instrumentation or DB queries are needed for affected rows.

**15. Why does statement count not equal row count?**

One statement can delete many rows, many statements can delete one row each, and batching/triggers/FK cascades make counts differ.

## 30. Takeaways

- **Define delete semantics before measuring:** entity delete, cascade, orphan removal, unlinking, database cascade, bulk delete, and soft delete are distinct behaviors.
- **Count per table and by specific keys:** parent counts do not represent children, join tables, or collection tables.
- **SQL logs show statements Hibernate sent**, without proving transaction commit or full internal database effects.
- **Hibernate Statistics measures ORM activity**, not total physical row counts.
- **JDBC update counts measure statement/batch results per driver**, not automatically including triggers/FK cascades.
- **Bulk JPQL/native SQL bypasses per-entity lifecycles** and can leave the Persistence Context stale; handle flush/clear/refresh deliberately.
- **FK cascades and triggers must be verified in the database**, not inferred from annotations.
- **Optimistic version predicates can cause DELETE to affect 0 rows**, signaling stale state rather than simply nonexistence.
- **Flush differs from commit:** executed SQL DELETEs can still roll back.
- **The ultimate proof of deleted data is database state after commit**, re-read in an appropriate context.

To know whether a delete operation in Hibernate behaves accurately, cross-check **business intent, mappings, actual SQL, row counts, and post-commit results**. No single metric captures the full impact. When every table has clear expectations and metrics are measured at the right layer, verifying cascades and deletes becomes transparent, explainable, and reproducible in tests.
