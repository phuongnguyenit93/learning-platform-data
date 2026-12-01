# ORM Optimistic Locking and SQL Updates That Bypass Version Checks

An ORM (Object-Relational Mapping) lets an application work with database rows through objects. When an object is read, modified, and saved, the ORM can automatically check whether that row was modified by another transaction while the application was processing it. This mechanism is commonly called **optimistic locking** and typically relies on a `version` column or concurrency token.

Problems arise when the same application uses multiple ways to write data. Updating an ORM-managed entity can automatically add a version condition to the `UPDATE` statement. However, bulk updates, JPQL bulk DML, native SQL, JDBC, or direct SQL statements generally bypass entity tracking. If the author does not explicitly include the version condition in the statement, stale data can overwrite newer data without triggering a conflict error.

This article explains how ORMs protect normal updates, why bulk or direct SQL paths bypass that check, and how to design conditional updates so that all write paths honor the same version contract.

## 1. Why Are Version Checks Needed?

Suppose the `Product` table contains one product:

| id | name | price | version |
|---:|---|---:|---:|
| 10 | Keyboard | 500000 | 7 |

Two users A and B both read the product when `version = 7`. A changes the price to 520,000; B changes the name to "Mechanical Keyboard". If both save their entire previously read state without checking the version, the transaction that saves second can overwrite the first transaction's change.

```text
Transaction A                     Transaction B
     |                                  |
     | read Product 10, version 7       |
     |                                  | read Product 10, version 7
     | change price = 520000            | change name = Mechanical Keyboard
     |                                  |
     | UPDATE ... WHERE id=10           |
     | save succeeded                   |
     |                                  | UPDATE ... WHERE id=10
     |                                  | overwrites stale read data
     |                                  | save succeeded
```

If B writes both `name` and `price` from its old snapshot, A's price of 520,000 can be reverted back to 500,000. This is a **lost update**.

Optimistic locking adds a condition: update only if the current version in the DB still equals the version the transaction read. When A saves successfully, the version increments from 7 to 8. When B tries to save with the condition `version = 7`, no rows match and the ORM reports a conflict.

## 2. How Does a Version Column Work?

A version column is a marker indicating whether a row has changed since it was last read. With an integer version, each successful update typically increments the value by one.

Conceptual SQL pattern:

```sql
UPDATE Product
SET name = :newName,
    price = :newPrice,
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion;
```

Outcome:

- If the affected row count is `1`, the version matched and the update succeeded.
- If the affected row count is `0`, the row does not exist or the version changed; the application must handle it as a conflict or a not-found case per business logic.

The version check and the version increment must reside inside the same atomic `UPDATE` statement. If the application reads the version and then updates without a version condition, the race condition still exists.

### Version is not a pessimistic lock

Optimistic locking does not mean the DBMS uses zero locks. When the `UPDATE` runs, the DBMS still coordinates physical writes and may hold a write lock for the duration of the statement/transaction. The difference is that the application does not hold an exclusive long-lived lock while the user views the screen and thinks. Conflicts are detected at save time rather than forcing other users to wait upfront.

### Choosing a version type

Common choices:

| Type | Characteristics | Notes |
|---|---|---|
| Integer (`long`, `BIGINT`) | Monotonically increments on every update | Easy to compare, easy to use in SQL predicates |
| Timestamp | Uses update time as the version marker | Precision and generation depend on DBMS; two updates can collide if resolution is coarse |
| DBMS-generated row version | DBMS automatically generates a new token when the row changes | E.g., SQL Server `rowversion`; not a wall-clock datetime |
| New UUID/token | Generates a distinct value on every update | Does not express greater-than/less-than ordering; suitable for equality comparison, not a substitute for a fencing token |

With an ORM, use a version type officially supported by the provider. Do not manually mutate the version in business code while the ORM manages it, unless executing a conditional DML statement and thoroughly understanding the provider's mechanism.

## 3. ORM-Managed Updates: The ORM Adds the Version Condition Automatically

When an entity is managed by the ORM, the ORM tracks its original state and post-edit state. At flush or save time, the ORM generates a conditional `UPDATE` based on the version that was read.

### 3.1. JPA/Hibernate with `@Version`

Entity example:

```java
@Entity
public class Product {
    @Id
    private Long id;

    private String name;
    private BigDecimal price;

    @Version
    private long version;
}
```

`@Version` marks the version property that the JPA provider uses to control concurrent updates. Applications normally do not increment this field manually when editing a managed entity; the provider is responsible for generating the new version value.

Usage example:

```java
Product product = entityManager.find(Product.class, 10L);
product.setPrice(new BigDecimal("520000"));

entityManager.flush();
```

Generated SQL takes the conceptual form:

```sql
UPDATE product
SET price = ?, version = ?
WHERE id = ?
  AND version = ?;
```

The provider uses the old version in `WHERE` and writes the new version in `SET`. If the `UPDATE` affects zero rows, the provider detects an optimistic lock failure. JPA typically surfaces this as `OptimisticLockException`; Hibernate may wrap or throw a specific exception such as `StaleObjectStateException` depending on the call site and API.

Conflicts can be detected at `flush()` or at transaction commit, because the ORM can defer SQL until the end of the transaction. Consequently, do not wrap only the `setPrice` line in a try-catch; handle it at the flush/commit boundary or transactional service boundary.

### 3.2. Entities must be managed in the persistence context

Dirty checking and automatic version predicates apply to entities managed by the provider. If an object is merely a DTO or a plain Java object, the ORM does not automatically know its initial state.

For detached entities, `merge()` copies the object's state into a managed instance. The entity's version still matters during checks, though when the conflict is detected can be at merge, flush, or commit depending on the provider. Never omit the version field from update payloads and assume the ORM can detect all stale edits.

A typical service pattern is:

```java
@Transactional
public void changePrice(Long id, long expectedVersion, BigDecimal newPrice) {
    Product product = entityManager.find(Product.class, id);
    if (product == null) {
        throw new ProductNotFoundException(id);
    }

    if (product.getVersion() != expectedVersion) {
        throw new StaleProductException(id);
    }

    product.setPrice(newPrice);
    // ORM continues checking version at flush.
}
```

Checking `expectedVersion` in the service fails fast and expresses the client's precondition. The version condition added by the ORM to the `UPDATE` is still required because another transaction could update the row after the service check and before flush.

### 3.3. EF Core with concurrency tokens

In Entity Framework Core, a property can be configured as a concurrency token:

```csharp
public class Product
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public decimal Price { get; set; }

    [ConcurrencyCheck]
    public int Version { get; set; }
}
```

Or configured via Fluent API:

```csharp
modelBuilder.Entity<Product>()
    .Property(p => p.Version)
    .IsConcurrencyToken();
```

With an application-managed version, code must increment the token on update, e.g., using an interceptor or consistent service logic. EF Core retains the original value read and puts it in the `UPDATE` condition. If no rows match, `SaveChanges()` throws `DbUpdateConcurrencyException`.

With SQL Server, a DBMS-generated `rowversion` column can be used:

```csharp
public class Product
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public decimal Price { get; set; }

    [Timestamp]
    public byte[] RowVersion { get; set; } = Array.Empty<byte>();
}
```

SQL Server automatically changes the `rowversion` value when a row is updated. EF Core uses the original value as the concurrency token in `WHERE`. `rowversion` is a database-incremented binary token, not a creation/update datetime.

## 4. Where Does the ORM Check the Version in SQL?

An optimistic update needs both parts:

1. A condition matching the read version in `WHERE`.
2. Updating the version so that transactions that read earlier become stale.

Illustrative SQL example:

```sql
UPDATE product
SET name = 'Keyboard Pro',
    version = 8
WHERE id = 10
  AND version = 7;
```

If the row currently has version 7, the statement updates it and sets version to 8. If the row already has version 8, the predicate fails to match; affected rows equal 0.

An `UPDATE` containing only `WHERE id = 10` performs no optimistic version check, even if the table has a `version` column. The mere existence of a version column does not automatically protect every SQL statement.

### Distinguishing optimistic conflict from not found

Zero affected rows can happen because:

- The row was deleted.
- The version no longer matches.
- Another condition in `WHERE` is no longer true.

If an API needs to distinguish `404 Not Found` from `409 Conflict`, the application can re-read by ID in an appropriate transaction or use a dedicated query strategy. Keep in mind that the subsequent read might see an even newer state; that result is only diagnostic information and does not alter the fact that the earlier `UPDATE` failed.

## 5. Why Do Bulk Updates Bypass Optimistic Locking?

Bulk updates are designed to modify many rows directly in the database without loading each entity into memory. Therefore, the ORM does not have each entity's original state to compare versions via normal dirty checking.

In JPA, JPQL bulk `UPDATE`/`DELETE` executes directly against the database and bypasses optimistic locking checks. The provider does not automatically synchronize the persistence context with bulk operation results and does not automatically increment versions as it does when updating managed entities. To preserve version semantics, the application must explicitly include the version predicate or increment inside the statement.

JPQL bulk update example:

```java
@Modifying
@Query("""
    update Product p
       set p.price = :price
     where p.category.id = :categoryId
""")
int updateCategoryPrice(Long categoryId, BigDecimal price);
```

This snippet can update products in bulk without checking each entity's old version and without incrementing the `@Version` property. Any `Product` entity already sitting in the persistence context may also continue holding the old price and old version after the statement runs.

### 5.1. Conditional bulk update by version

If updating a single entity by expected version, you can write explicit JPQL:

```java
@Modifying
@Query("""
    update Product p
       set p.price = :price,
           p.version = p.version + 1
     where p.id = :id
       and p.version = :expectedVersion
""")
int updatePriceIfVersionMatches(
    Long id,
    long expectedVersion,
    BigDecimal price
);
```

The application checks the result:

```java
int updated = repository.updatePriceIfVersionMatches(
    id, expectedVersion, newPrice
);

if (updated == 0) {
    throw new OptimisticConflictException(id);
}
```

The predicate `p.version = :expectedVersion` detects stale data; `p.version = p.version + 1` makes other entities holding earlier versions stale. This example uses an integer version. If using a timestamp, UUID, or DB-generated `rowversion`, how the new version is produced must fit the DBMS and mapping.

If a statement updates multiple rows by category, a single `expectedVersion` is insufficient to validate each row's individual version. When updating a set of rows, define the policy clearly: update all matching rows and increment each row's version, update against a known snapshot, or require all versions to match. Those policies require distinct SQL and result counts; they cannot be inferred from one shared version parameter.

### 5.2. `@Modifying` and the Spring Data JPA persistence context

Spring Data JPA commonly uses `@Modifying` for DML queries. Bulk queries do not automatically update entities previously loaded into the persistence context.

Example:

```java
@Modifying(flushAutomatically = true, clearAutomatically = true)
@Query("""
    update Product p
       set p.price = :price,
           p.version = p.version + 1
     where p.id = :id
       and p.version = :expectedVersion
""")
int updatePriceIfVersionMatches(
    Long id,
    long expectedVersion,
    BigDecimal price
);
```

- `flushAutomatically = true` requests flushing pending changes before running the bulk query, preventing unflushed changes from being misordered relative to direct DML.
- `clearAutomatically = true` clears entities from the persistence context after the query, avoiding continued use of managed objects with stale state.
- `clear()` affects the entire persistence context of the `EntityManager`, not just the updated entity. Any unflushed changes will be detached; understand transaction and flush state thoroughly before enabling this option.

An alternative is not clearing the entire context, but refreshing or reloading affected entities before continuing to use them. `refresh(entity)` overwrites in-memory state with DB state; if the entity has unflushed changes, they can be lost. Flush before refreshing when pending changes must be kept.

## 6. Native SQL, JDBC, and DML Outside the ORM

Native SQL may be necessary to use DBMS-specific features, complex CTEs, window functions, bulk imports, or performance optimizations. However, native SQL executes directly on the database and bypasses entity dirty checking.

Unsafe example if version protection is desired:

```sql
UPDATE product
SET price = :price
WHERE id = :id;
```

This statement can overwrite changes made by another entity. Having `@Version` on the Java entity does not make the database automatically append `AND version = ...` to hand-written SQL.

Conditional pattern:

```sql
UPDATE product
SET price = :price,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

The application must check affected rows. If the driver returns 0, handle it as a conflict or not found per the API contract. Never ignore the row count and report success.

### 6.1. Native queries in JPA

Spring Data example:

```java
@Modifying(flushAutomatically = true, clearAutomatically = true)
@Query(value = """
    UPDATE product
       SET price = :price,
           version = version + 1
     WHERE id = :id
       AND version = :expectedVersion
    """, nativeQuery = true)
int updatePriceNative(
    @Param("id") Long id,
    @Param("expectedVersion") long expectedVersion,
    @Param("price") BigDecimal price
);
```

This uses example schema SQL syntax and may need table/column names adjusted per naming strategy. Using `nativeQuery = true` does not add optimistic locking automatically. The SQL statement itself provides the version predicate and version increment.

### 6.2. JDBC or Dapper

With JDBC, Dapper, or direct SQL access libraries, the principle is identical:

```java
int rows = jdbcTemplate.update("""
    UPDATE product
       SET price = ?, version = version + 1
     WHERE id = ? AND version = ?
    """,
    price, id, expectedVersion
);

if (rows != 1) {
    throw new OptimisticConflictException(id);
}
```

An ORM cannot protect a statement it does not manage. Every direct write path must adhere to the same version contract as the entity write path.

## 7. EF Core: SaveChanges and ExecuteUpdate

EF Core detects concurrency conflicts when `SaveChanges()` saves tracked entities. It places the original concurrency token value in `WHERE` and throws `DbUpdateConcurrencyException` if the affected row count does not match expectations.

Bulk APIs like `ExecuteUpdate()` and `ExecuteDelete()` execute directly against the database without going through the change tracker like `SaveChanges()`. They do not automatically apply concurrency token checks for tracked entities. If an optimistic check is needed, include the token in the predicate and check the affected row count.

Example:

```csharp
var affected = await db.Products
    .Where(p => p.Id == id && p.Version == expectedVersion)
    .ExecuteUpdateAsync(setters => setters
        .SetProperty(p => p.Price, newPrice)
        .SetProperty(p => p.Version, p => p.Version + 1));

if (affected == 0)
{
    throw new OptimisticConflictException(id);
}
```

For database-generated SQL Server `rowversion`, do not manually increment the token as an integer. Instead, put `RowVersion == expectedRowVersion` in `WHERE`. The database generates a new `rowversion` after `UPDATE`; if the new value is needed, re-query or use a DBMS-appropriate returning mechanism.

`ExecuteUpdate()` also does not synchronize entities already loaded into the change tracker. If the context holds an old `Product`, that object does not change automatically after the bulk query. Reload/clear/detach affected entities before continuing to work with them. EF Core provides `ChangeTracker.Clear()` to detach all tracked entities; use it only when compatible with other unsaved changes.

## 8. Consequences When Bulk/Native SQL Fails to Increment Version

Even when bulk SQL does not check a specific input version, it usually still needs to increment the version of modified rows so that clients holding old snapshots detect conflicts upon saving.

Example:

1. ORM session A reads `Product 10`, version 7.
2. A direct SQL statement updates the price without incrementing version.
3. ORM session A still saves the entity with version 7.
4. `WHERE version = 7` still matches, so the ORM can overwrite the price the bulk SQL just updated.

This is a major gap: the direct SQL path changed the data without changing the token, so the stale entity has no idea it is stale.

If a bulk update is a legitimate data change and you want stale entities to be detected, increment the version in the same `UPDATE` statement:

```sql
UPDATE product
SET price = :new_price,
    version = version + 1
WHERE category_id = :category_id;
```

Every updated row gets a new version. When the old ORM session flushes, the old version condition no longer matches. Note that this serves as an invalidation token; it does not check which version a specific client read. If business rules require compare-and-swap per row, supply the corresponding expected version predicate.

## 9. The Persistence Context Can Hold Stale Data After Bulk DML

The persistence context (JPA) or change tracker (EF Core) is an in-memory cache of entity state within a unit of work. Bulk/native DML modifies the database directly, so already-loaded objects may not reflect the new state.

Example:

```java
Product product = entityManager.find(Product.class, 10L);

// Native SQL or JPQL bulk update changes row Product 10.
repository.updatePriceNative(10L, product.getVersion(), newPrice);

// product in memory may still contain stale price/version.
```

If you continue modifying `product` and flush, the ORM may send an `UPDATE` with stale data. When the bulk query incremented the version, the ORM detects the stale version and throws an error; if the bulk query did not increment the version, the ORM may overwrite the change undetected.

Synchronization options:

- Flush before bulk DML to push pending managed changes to the DB in the desired order.
- Clear/detach the persistence context after bulk DML if managed entities no longer need to be used.
- Refresh or reload specific entities before modifying them further.
- Use a separate transaction boundary for the bulk operation if doing so clarifies persistence context lifecycles.

Do not clear or refresh mechanically. `clear()` detaches every entity in the persistence context; `refresh()` can overwrite unflushed changes. Know which entities are dirty and what stage the transaction is in.

## 10. Batch Updates: Choose an Explicit Version Policy

Not every bulk update needs one shared expected version. Distinguish three scenarios:

### A. Updating one entity against a client-supplied version

For example, a user edits a product loaded earlier. Use `WHERE id = ? AND version = ?`, increment version on success, and check affected rows. If 0 rows, return conflict or not found per API rules.

### B. Updating a set of rows based on business criteria

For example, an administrator raises prices by 5% for all products in a category. A bulk update can be run:

```sql
UPDATE product
SET price = price * 1.05,
    version = version + 1
WHERE category_id = :category_id;
```

Here there is no single client version to compare across all rows. The policy can be to update all rows belonging to the category when the statement runs, while incrementing version to invalidate previously loaded entities. If a specific snapshot must be verified or rows changed since a preview must be skipped, pass the list of ID/version pairs and design a statement checking each pair.

### C. Updating against a snapshot of multiple ID/version pairs

If the client sends a list of rows along with their read versions, the application must check each version. Input data can be placed into a temporary table/CTE or updated with conditional batches. Results should clearly identify which rows succeeded, which were stale, and which did not exist. Do not check only the total affected row count if the API must report per-row outcomes.

## 11. Safe SQL Updates Across Multiple Write Paths

A real-world application may have multiple paths modifying the same table:

| Write Path | Automatic Version Check? | Required Responsibility |
|---|---|---|
| JPA/Hibernate managed entity with `@Version` | Yes, provider adds predicate on flush | Handle optimistic lock exceptions |
| EF Core `SaveChanges()` with concurrency token | Yes, change tracker uses original value | Handle `DbUpdateConcurrencyException` |
| JPQL bulk `UPDATE`/`DELETE` | Not automatic | Add version predicate/increment as needed; synchronize persistence context |
| JPA native SQL | Not automatic | Write version condition and check affected rows |
| EF Core `ExecuteUpdate`/`ExecuteDelete` | Not automatic | Add concurrency token predicate, increment app-managed tokens, and check affected rows |
| JDBC/Dapper/direct SQL | No | Enforce the same version contract in SQL |
| Triggers or background jobs | Bypass ORM change tracking | Ensure version is updated or apply an equivalent concurrency mechanism |

The version contract should be documented at the table/aggregate level. If one write path skips the version, all other ORM-managed paths can lose their ability to detect stale data.

### Conventions for versioned tables

For each table/entity with an optimistic token, specify:

1. Which token is used and who generates new tokens: ORM, application, or DBMS.
2. Must every business-meaningful change alter the token?
3. How must bulk/native SQL increment the token?
4. Which operations must compare against an expected token from the client?
5. When affected rows equal 0, how does the API distinguish conflict from not found?
6. How is the persistence context/change tracker cleared or reloaded after bulk DML?

## 12. Handling Optimistic Conflicts at the Application/API Layer

An optimistic conflict is not necessarily a system error. It indicates the data changed since the client read it. How to respond depends on the application type.

### Web forms or REST APIs

The client can send the version alongside edited data:

```json
{
  "id": 10,
  "name": "Keyboard Pro",
  "version": 7
}
```

The server updates with condition `id = 10 AND version = 7`. If successful, it returns the new data with version 8. Otherwise, it can return `409 Conflict` or use HTTP conditional requests with `ETag`/`If-Match` and `412 Precondition Failed` when preconditions fail.

Example:

```http
ETag: "product-10-v7"
If-Match: "product-10-v7"
```

The `ETag` must represent a resource version sufficient to detect relevant changes. If the response aggregates multiple rows, a version from just the root row alone may not be enough.

### Users can choose how to merge

On conflict, the application can:

- Reload fresh data and ask the user to reapply changes.
- Display old and new values for the user to choose.
- Auto-merge if independently edited fields allow it under business rules.
- Reject the change if the operation cannot be safely applied to the new state.

Do not blindly overwrite the new object with the entire old object just to "retry." Doing so can repeat the lost update. A retry must re-read state, recompute, and verify which changes are still valid.

## 13. Retries and Transaction Boundaries

When the ORM reports an optimistic locking failure, the current transaction is usually no longer suitable for committing. The application must roll back and start a new transaction if it wants to retry.

A safe retry workflow:

1. Properly identify the optimistic conflict from the provider/driver.
2. Roll back the current transaction.
3. Re-read the entity and new version in a new transaction.
4. Reapply the business intent—not blindly reapplying the entire stale snapshot.
5. Re-verify invariants and business conditions.
6. Attempt commit; cap the number of retries.

Do not retry infinitely. If users continuously edit the same hot record, retries can cause starvation and spike load. Under frequent contention, consider narrow-scoped pessimistic locking, atomic updates, or redesigning the data model.

If the transaction sends emails, calls payment providers, or publishes messages, retries must not duplicate external side effects. Use idempotency keys or a transactional outbox so side effects can be dispatched safely.

## 14. Cases Where Version Checks Are Not Enough

A version on a single entity only protects updates to that entity. It does not automatically protect invariants spanning multiple entities.

For example, two transactions both read two on-call doctor rows, then each turns off a different doctor. If each row has its own version, both updates can match the version of the row they modify. The final state may leave zero doctors on call. This is write skew.

To protect multi-row invariants, broader mechanisms are needed, such as:

- Direct constraints if expressible in the DBMS.
- A guard row or advisory lock scoped to the business unit.
- `SERIALIZABLE` isolation and handling serialization failures.
- Aggregated data models with atomic updates.

Do not mechanically bump each entity's version and assume the entire aggregate is protected. Identify the aggregate boundary and all data the rule depends on.

## 15. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Table has a version column but `@Version`/concurrency token is not mapped | ORM does not add check predicates | Configure mapping and test generated SQL |
| Native SQL filters only by ID | Overwrites newer data without detecting stale state | Add expected version to `WHERE` and increment token |
| Bulk update does not increment version | Previously loaded entities can still flush with old version | Increment version on all modified rows when policy requires |
| Bulk update runs while persistence context still holds stale entities | Memory and database diverge | Flush before, clear or reload after bulk DML |
| Ignoring affected row counts | Application reports success even when update did not match version | Check affected row counts |
| Using one expected version for a batch of entities | Fails to verify each row's individual version | Use a list of ID/version pairs or an explicit bulk policy |
| Manually incrementing DB-generated `rowversion` | SQL error or invalid token | Let the DBMS generate the token and use the old token only in the predicate |
| Retrying with the same stale snapshot | Repeats lost updates | Roll back, re-read, and reapply business intent |
| Assuming entity version protects multi-row invariants | Write skew can still occur | Use constraints, guards, serializable, or an appropriate data model |

## 16. Design Process When ORM and Direct SQL Coexist

When a table is updated by both ORM entities and bulk/native SQL, align on a unified contract before implementation:

1. **Choose the token:** numeric version, timestamp, or DBMS-generated token; define token scope.
2. **Configure the ORM:** map `@Version` or concurrency token and verify the ORM generates `WHERE` using the original version.
3. **Define bulk semantics:** does the operation compare against client versions or update all rows matching a predicate at runtime?
4. **Write intentional SQL:** add the version predicate when compare-and-swap is needed; increment version if changes must invalidate previously read entities.
5. **Check results:** zero affected rows must be handled, never ignored.
6. **Synchronize cache/persistence context:** flush before and clear/reload/refresh after bulk DML within the appropriate scope.
7. **Audit all write paths:** do background jobs, triggers, scripts, batch imports, and other services obey the token?
8. **Design conflict responses:** return an error, merge, or retry the entire transaction.
9. **Test under contention:** two sessions read the same version, then interleave an ORM update and a SQL bulk/native update.
10. **Monitor:** track conflicts, zero-affected-row counts, retries, deadlocks, and transaction durations.

## 17. Illustrative Test Scenarios

To prove both ORM and direct SQL paths obey the same contract, test two sessions on the same row.

**Scenario A — ORM-managed update detects stale entity**

1. Session A reads Product 10, version 7.
2. Session B reads Product 10, version 7.
3. A updates price and flushes; DB moves version to 8.
4. B updates name and flushes with version 7.
5. B receives an optimistic lock exception; A's data is preserved.

**Scenario B — Native SQL makes old ORM entity stale**

1. Session A reads Product 10, version 7.
2. Session B executes native `UPDATE` with condition `version = 7` and increments version to 8.
3. A flushes entity with version 7.
4. ORM `UPDATE` matches zero rows and reports optimistic lock failure.

**Scenario C — Native SQL forgets to increment version**

1. Session A reads Product 10, version 7.
2. Session B updates price using SQL filtering only by ID, leaving version unchanged.
3. A flushes entity with version 7; `WHERE` still matches.
4. A can overwrite B's change undetected.

Scenario C shows that merely configuring `@Version` on the entity is not enough. All write paths to the table must be governed.

ORM optimistic locking protects tracked entity updates by comparing the read version against the current version in the database. Bulk DML and native SQL bypass that tracking mechanism because they write directly to the database. To preserve consistency, direct statements must check tokens when needed, increment versions when changes must invalidate stale entities, check affected rows, and synchronize the persistence context/change tracker. Only when every write path obeys the same version contract can the application detect stale updates rather than silently overwriting newer data.
