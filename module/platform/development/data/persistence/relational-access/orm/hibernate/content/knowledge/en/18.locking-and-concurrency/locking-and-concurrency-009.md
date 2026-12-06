# Versionless Optimistic Locking and Limitations of Extended Mechanisms in Hibernate

Normally, Hibernate uses a `@Version` attribute to implement **optimistic locking**. On each successful update, the version value is incremented; the conditional `UPDATE` checks the version the transaction read. If another transaction updated the row beforehand, the condition no longer matches and Hibernate detects a conflict.

However, some legacy schemas lack a version column, or the application cannot add a new column. Hibernate provides an extension allowing **the read attribute values themselves to serve as the check condition** instead of a version token. This mechanism is commonly called *versionless optimistic locking*.

The two main strategies are:

- `OptimisticLockType.ALL`: checks the entity's old attribute values on update.
- `OptimisticLockType.DIRTY`: checks the old values of only the attributes currently being changed.

This is a Hibernate-specific capability, not a portable standard JPA optimistic locking mapping. It is useful for certain legacy schemas, yet has important limitations regarding detached data, unchecked attributes, concurrent updates across multiple columns, and business invariants.

**Having no version column does not mean conflict detection is unnecessary.** The application must still determine exactly which old state is used to confirm data has not changed unexpectedly.

## 1. Reviewing optimistic locking with `@Version`

Suppose table `product` has:

```sql
CREATE TABLE product (
    id          BIGINT PRIMARY KEY,
    name        VARCHAR(150) NOT NULL,
    price       NUMERIC(12, 2) NOT NULL,
    description VARCHAR(1000),
    version     BIGINT NOT NULL
);
```

Entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "product")
public class Product {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    private String description;

    @Version
    private long version;

    protected Product() {}

    public void changePrice(BigDecimal nextPrice) {
        this.price = nextPrice;
    }
}
```

When Hibernate updates the entity, SQL may be equivalent to:

```sql
UPDATE product
SET price = 120.00,
    version = 4
WHERE id = 10
  AND version = 3;
```

If the row still has `version = 3`, the update can succeed and version increments to 4. If another transaction updated earlier and current version is 4, `WHERE version = 3` no longer matches. Affected rows equal 0, and Hibernate detects an optimistic locking conflict.

The strength of this approach is **one small token representing the row's version state**. The application does not need to compare every column to know an update occurred.

Yet some systems cannot alter schemas to add `version`. In that case, Hibernate can compare old attribute values instead of a token.

## 2. How does versionless optimistic locking work?

With versionless locking, Hibernate includes the previously read values in the `WHERE` clause of the write statement.

Example entity read:

```text
id          = 10
name        = "Keyboard"
price       = 100.00
description = "Mechanical"
```

A transaction wants to change `price`. Instead of checking only `id`, Hibernate also checks one or more old values:

```sql
UPDATE product
SET price = 120.00
WHERE id = 10
  AND name = 'Keyboard'
  AND price = 100.00
  AND description = 'Mechanical';
```

If another transaction modified a value within the checked scope, the predicate may no longer match. Hibernate uses the updated row count to recognize the conflict.

```mermaid
sequenceDiagram
    participant T1 as Transaction T1
    participant DB as Database
    participant T2 as Transaction T2
    T1->>DB: SELECT product #10
    DB-->>T1: name=Keyboard, price=100
    T2->>DB: SELECT product #10
    DB-->>T2: name=Keyboard, price=100
    T1->>DB: UPDATE ... WHERE old values match
    DB-->>T1: 1 row updated
    T2->>DB: UPDATE ... WHERE old values match
    DB-->>T2: 0 rows updated
    Note over T2: Hibernate detects stale state/conflict
```

Differences compared to `@Version`:

- There is no version column incrementing after each update.
- SQL may contain many old-value comparison predicates.
- Check results depend on which attributes are included in the predicate.
- If an old value changed and then reverted back to the exact initial value, value-based comparison may fail to detect that update history.

Hibernate provides two common comparison scopes: `ALL` and `DIRTY`.

## 3. `OptimisticLockType.ALL`: comparing the entire attribute state

Place the Hibernate annotation on the entity:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.OptimisticLockType;
import org.hibernate.annotations.OptimisticLocking;

@Entity
@Table(name = "product")
@OptimisticLocking(type = OptimisticLockType.ALL)
public class Product {

    @Id
    private Long id;

    private String name;

    private BigDecimal price;

    private String description;

    protected Product() {}
}
```

With `ALL`, Hibernate uses the old values of eligible persistent attributes to verify row state. Illustrative SQL when changing price:

```sql
UPDATE product
SET price = 120.00
WHERE id = 10
  AND name = 'Keyboard'
  AND price = 100.00
  AND description = 'Mechanical';
```

Unchanged name and description can still appear in the `WHERE` clause. The goal is detecting any change across the checked attributes since initial state was read.

### 3.1. ALL even detects changes on attributes not edited by T1

Suppose T1 edits only `price`, while T2 edits only `description`:

```text
Initial state:
  name = Keyboard
  price = 100.00
  description = Mechanical

T1 reads the state above and updates price = 120.00.
T2 reads the state above and updates description = Compact.
```

T1 runs its update first. After T1 commits, the row has `description = Compact`. When T2 attempts to update, the ALL predicate still requires `description = Mechanical`, so it no longer matches.

Result: T2 suffers a conflict even though the two transactions edited two different attributes.

This is **conservative** behavior: any change within the comparison scope can force the later transaction to reload and re-decide.

### 3.2. When is ALL useful?

`ALL` can fit when:

- A legacy schema lacks a version column.
- The entity has a moderate number of attributes.
- Any modification to the same row must be detected, even edits to attributes other than the one being updated.
- The application tolerates more conflicts and has a clear handling/retry workflow.

It does not create a multi-row transaction snapshot by itself, nor does it protect every domain invariant. Its scope is checking the mapped row values that participate in the locking mechanism.

## 4. `OptimisticLockType.DIRTY`: checking only changed attributes

`DIRTY` narrows the predicate to only the attributes Hibernate identifies as dirty during the current update.

Example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.DynamicUpdate;
import org.hibernate.annotations.OptimisticLockType;
import org.hibernate.annotations.OptimisticLocking;

@Entity
@Table(name = "product")
@DynamicUpdate
@OptimisticLocking(type = OptimisticLockType.DIRTY)
public class Product {

    @Id
    private Long id;

    private String name;

    private BigDecimal price;

    private String description;

    protected Product() {}

    public void changePrice(BigDecimal nextPrice) {
        this.price = nextPrice;
    }

    public void changeDescription(String nextDescription) {
        this.description = nextDescription;
    }
}
```

`@DynamicUpdate` instructs Hibernate to include only modified columns in the SQL `SET` clause. With the `DIRTY` strategy, this configuration is essential so updates to different attributes do not accidentally write back each other's old values.

If T1 changes only `price`, illustrative SQL:

```sql
UPDATE product
SET price = 120.00
WHERE id = 10
  AND price = 100.00;
```

If T2 changes only `description`, SQL may be:

```sql
UPDATE product
SET description = 'Compact'
WHERE id = 10
  AND description = 'Mechanical';
```

Neither predicate checks the attribute the other transaction is editing. Consequently, both updates can succeed and preserve both changes.

### 4.1. DIRTY allows concurrent updates to different attributes

Timeline:

```text
Initial: price=100, description=Mechanical

T1: changes price
    WHERE id=10 AND price=100
    SET price=120

T2: changes description
    WHERE id=10 AND description=Mechanical
    SET description=Compact
```

After T1 updates, `description` is still `Mechanical`, so T2's predicate still matches. T2 updates successfully without overwriting T1's new price, because `@DynamicUpdate` writes only the `description` column.

This is the advantage of `DIRTY` when multiple users edit independent pieces of data on the same row.

### 4.2. DIRTY still detects two transactions editing the same attribute

If both T1 and T2 edit `price` from initial value 100:

```sql
-- T1:
UPDATE product
SET price = 120.00
WHERE id = 10 AND price = 100.00;

-- T2:
UPDATE product
SET price = 130.00
WHERE id = 10 AND price = 100.00;
```

After T1 succeeds, `price` no longer equals 100. T2 updates 0 rows and Hibernate detects a conflict.

Thus `DIRTY` does not mean "skip conflict checks." It checks against **the attributes the current transaction is modifying**, causing fewer conflicts than `ALL` when updates are independent.

## 5. Why does `DIRTY` require `@DynamicUpdate`?

Suppose Hibernate checks only dirty attributes in `WHERE` yet still writes all columns in `SET`.

T1 edits `price`; T2 edits `description`. If T1 commits first, T2 might send SQL like:

```sql
UPDATE product
SET name = 'Keyboard',
    price = 100.00,
    description = 'Compact'
WHERE id = 10
  AND description = 'Mechanical';
```

The predicate checks only description, yet the SET clause writes `price = 100` — the old value T2 read. Thus T2 can overwrite T1's new price, even though the two transactions edited different attributes.

`@DynamicUpdate` prevents this by writing only actually dirty columns:

```sql
UPDATE product
SET description = 'Compact'
WHERE id = 10
  AND description = 'Mechanical';
```

Therefore, when using `OptimisticLockType.DIRTY`, configuring `@DynamicUpdate` is a critical companion to the strategy.

### 5.1. Dynamic update has its own trade-offs

`@DynamicUpdate` causes Hibernate to generate multiple SQL shapes depending on which attributes changed. This can:

- Reduce unnecessary column writes.
- Prevent overwriting changes to other attributes in the DIRTY case.
- Increase the number of SQL variants, impacting statement caches or JDBC batching.
- Add runtime overhead for dynamic SQL generation.

Do not enable `@DynamicUpdate` on every entity just because it looks economical. Evaluate based on attribute count, workload, and actual locking strategy.

## 6. Comparing ALL and DIRTY across two transactions

The table assumes the same initial row and two transactions modifying two different attributes:

| Criterion | `ALL` | `DIRTY` + `@DynamicUpdate` |
|---|---|---|
| Attributes in `WHERE` | Eligible persistent attributes participate in check | Dirty attributes of current update |
| Editing two different fields | Second transaction usually conflicts if first modified a field within ALL scope | Both can succeed |
| Editing the same field | Detects conflict when old value no longer matches | Detects conflict when dirty field's old value no longer matches |
| Risk of overwriting other fields | Lower due to checking full state; still depends on SQL and mapping | Needs dynamic update to write only dirty fields |
| Conflict level | Conservative; may cause more business-level false conflicts | Fewer conflicts; allows independent updates |
| Multi-field invariant protection | Can detect changes to other fields on the same row | Can let both updates pass even if combined invariant breaks |
| Version column | Not required | Not required |
| Standard JPA | No, Hibernate extension | No, Hibernate extension |

"False conflict" here means two business operations may be independent, yet ALL still forces one transaction to retry because another field changed. That is not a bug in the mechanism; it is the conservative check level the application chose.

## 7. Configuring `@SelectBeforeUpdate` and detached entities

Once an entity is detached, Hibernate may lack the snapshot needed to determine which attributes changed relative to the database. In certain Hibernate detached-entity reattachment/update paths, `@SelectBeforeUpdate` asks Hibernate to read current database state before executing the update.

Common combined configuration example:

```java
import org.hibernate.annotations.DynamicUpdate;
import org.hibernate.annotations.OptimisticLockType;
import org.hibernate.annotations.OptimisticLocking;
import org.hibernate.annotations.SelectBeforeUpdate;

@Entity
@DynamicUpdate
@SelectBeforeUpdate
@OptimisticLocking(type = OptimisticLockType.DIRTY)
public class LegacyCustomer {

    @Id
    private Long id;

    private String displayName;

    private String phoneNumber;

    protected LegacyCustomer() {}
}
```

`@SelectBeforeUpdate` is a Hibernate-specific annotation. It can be helpful in flows using detached-entity update APIs that need a snapshot to determine dirty state.

Distinguish three concepts:

- **Hibernate's snapshot:** database state Hibernate uses to dirty-check inside a persistence context.
- **Detached object state:** fields remaining on a Java object after an old context ended.
- **Client version token:** a version value passed across multiple requests/transactions to prove the client is editing the exact version it read.

`@SelectBeforeUpdate` can help Hibernate obtain a snapshot for a specific detached update path, yet **does not turn a detached object into a record carrying a durable version token**.

### 7.1. `merge` is not a mechanism for recovering client state history

JPA `merge(detached)` copies state from a detached object onto a managed instance and returns the managed instance. It does not reattach the exact old object and does not inherently know how long ago the client read the data.

Example:

```java
Product detached = requestMapper.toProduct(request);

// In a new persistence context:
Product managed = entityManager.merge(detached);
```

If the detached object carries stale data, merging can copy those stale values onto the freshly loaded managed entity. Without a version token from the initial read, Hibernate cannot always tell "the client intentionally reset the value" apart from "the client is writing obsolete state."

Versionless ALL/DIRTY protects updates based on snapshots and Hibernate's update paths; it **does not automatically provide cross-request stale-edit detection like a version token held in a DTO**.

### 7.2. Designing safe detached-update APIs

If the application accepts update requests from browsers or external clients, consider:

- Using `@Version` and returning version in responses so clients send back `expectedVersion`.
- If a version column cannot be added, storing a separate revision token or explicitly comparing client-supplied expected values.
- Loading the managed entity inside the current transaction and applying only fields the client actually changed.
- Distinguishing omitted fields, fields explicitly sent as `null`, and fields sent with new values.
- Never merging a partial object graph as if it represented full entity state.

Do not assume `@SelectBeforeUpdate` automatically resolves every conflict between a stale form and newer data saved by someone else.

## 8. First limitation: cannot detect change history if a value reverts

Versionless locking compares **values**, without a change counter.

Suppose T1 reads `price = 100`. Meanwhile, T2 performs:

```text
100 -> 120 -> 100
```

If both of T2's edits committed before T1 updates, the final value is still 100. T1's predicate:

```sql
WHERE id = 10 AND price = 100.00
```

can still match.

This is known as the **ABA** problem: a value returns to A after previously changing to B. Value comparison has no knowledge that one or more updates happened in between.

With `@Version`, if every successful update increments the version, T1 can detect the version changed even when `price` returned to 100.

If business rules require detecting **every modification**, even when the final value matches the initial value, a version token or audit/revision mechanism is more appropriate.

## 9. Second limitation: checked attribute scope is not the entire database

ALL/DIRTY operates on the persistent attributes Hibernate includes in the optimistic predicate per mapping and version behavior. Do not infer that all data related to the entity automatically participates.

Areas needing separate attention:

- Attributes not mapped to ordinary columns.
- Computed fields via `@Formula` or data read from views.
- Attributes generated/updated by database triggers.
- Relationships and collections with their own tables.
- Secondary tables or inheritance mappings.
- LOBs, specialized types, and DBMS-dependent comparisons.
- Fields excluded from optimistic locking by specific Hibernate configuration.

For example, `Customer.orders` is a collection in `purchase_order`. Adding an order does not mean Hibernate compares the total order count as a column on `customer` when updating customer.

If an invariant spans multiple tables, versionless locking on a single entity cannot automatically protect that invariant.

### 9.1. `@OptimisticLock(excluded = true)` requires understanding exact scope

Hibernate offers `@OptimisticLock` on certain mappings/properties to control how an attribute affects optimistic locking, particularly in scenarios involving versioned entities and collections.

Do not apply this annotation by guesswork to "skip a column for speed." Check the semantics of your exact Hibernate version and mapping type. When a field is excluded from checks, edits to that field may not trigger conflicts under the policy the application expects.

Never rely on an excluded attribute to enforce invariants tied to that attribute.

## 10. Third limitation: independent per-field updates can break business invariants

`DIRTY` can allow two transactions to edit different fields on the same row. While good for concurrency, this can be dangerous when fields are coupled by business rules.

Example table `product_offer`:

```sql
CREATE TABLE product_offer (
    id            BIGINT PRIMARY KEY,
    price         NUMERIC(12, 2) NOT NULL,
    discount_rate NUMERIC(5, 2) NOT NULL,
    final_price   NUMERIC(12, 2) NOT NULL
);
```

Suppose the invariant is:

```text
final_price = price * (1 - discount_rate / 100)
```

T1 updates `price`; T2 updates `discount_rate`. If both succeed via DIRTY, the final row can hold the new price and new discount while `final_price` was computed by one transaction using stale data.

Neither update touched the same field, yet the **combined result can be wrong**.

Fixes depending on business needs:

1. Use `ALL` so editing any field causes the other transaction to conflict.
2. Bundle coupled fields into one domain operation updated in the same transaction.
3. Use `@Version` if the schema permits.
4. Compute final price via a SQL expression/constraint enforceable in the database.
5. Use stronger locks or isolation when invariants span beyond one row.

Do not pick DIRTY solely because it lowers conflicts. Pick it only when independently updated fields are **truly independent by business semantics**.

## 11. Fourth limitation: write skew and multi-row conflicts

Even `ALL` primarily checks the state of the entity row being updated. It does not lock a query predicate across multiple rows.

For example: a team must have at least one person on call. T1 updates doctor A's row; T2 updates doctor B's row. Each transaction checks overall status and updates one separate row. Because neither row is updated by both transactions, per-row optimistic predicates do not detect write skew.

```text
T1: sees 2 doctors on call -> turns off doctor A
T2: sees 2 doctors on call -> turns off doctor B
Result: 0 doctors on call
```

This is an isolation/predicate-level concurrency issue, not merely a versionless-entity issue.

Solutions may require:

- `SERIALIZABLE` transactions with serialization-failure handling/retry.
- A guard row updated/locked by all transactions.
- Database constraints if expressible.
- Data modeling so contending operations touch the same row or token.

`OptimisticLockType.ALL` is not equivalent to `SERIALIZABLE`; `DIRTY` cannot replace range locks either.

## 12. Nulls, data types, and comparisons in SQL

SQL uses three-valued logic. The expression:

```sql
description = NULL
```

does not return `TRUE` when description is NULL; it returns `UNKNOWN`. Therefore, never hand-write versionless SQL comparing `= NULL` thinking it matches Hibernate.

Hibernate must generate null-aware predicates matching the dialect, such as:

```sql
description IS NULL
```

or DBMS-supported null-safe comparison operators. Exact shape varies by dialect and version.

Beyond nulls, consider semantics of:

- Strings under collations, case sensitivity, or accents.
- `BigDecimal` scale/precision.
- Timestamps, timezones, and storage precision.
- JSON/array types and DBMS-specific types.
- Whether binary/LOB types support predicate comparisons.
- Triggers or generated columns altering values after updates.

If an attribute cannot be compared reliably the way Hibernate needs, it may not be suitable in a versionless optimistic predicate. Inspect actual SQL and DBMS support before relying on it.

## 13. LOBs and large columns can make predicates heavy or infeasible

If an entity has a very large content field:

```java
@Lob
@Column(name = "document_body")
private String documentBody;
```

including LOB content in comparison predicates can cause:

- Huge SQL statements or large bind parameters.
- High data-transfer and comparison overhead.
- DBMS/JDBC driver restrictions against LOB comparisons.
- Poor optimization or inability to use standard comparisons.
- Increased risk of SQL incompatible across dialects.

Do not assume `ALL` always produces a simple predicate across every column type. For entities with LOBs or special types, test on the target DBMS and inspect generated SQL.

If you need to detect edits to a large document, consider an explicitly managed hash/checksum, a separate revision token, or separating large content from entity metadata. Checksums must still be updated atomically and protected by proper constraints/transactions.

## 14. Attributes updated by triggers or external systems

Some legacy tables have triggers that automatically modify:

- `updated_at`.
- Sync status.
- Normalization codes.
- Aggregate values.
- DBMS-managed audit columns.

If Hibernate reads a snapshot and a trigger or external writer modifies an additional field, the ALL predicate may fail to match on the next update. This may be desirable conflict detection, or it may cause frequent conflicts if a column changes automatically.

Conversely, if an attribute is outside the checked scope, non-ORM updates may go undetected.

Establish clarity on:

1. Who is the primary writer for each field?
2. Which fields do triggers modify?
3. Does Hibernate re-read generated values after updates?
4. Does that field participate in optimistic predicates?
5. Do non-Hibernate writers obey the same concurrency rules?

Versionless locking is reliable only when checked state scope and all write paths are clearly understood.

## 15. Do not confuse optimistic predicates with foreign keys or unique constraints

Database mechanisms answer different questions:

| Mechanism | What it protects |
|---|---|
| Foreign key | Referenced values must point to valid rows |
| Unique constraint | No two rows violate uniqueness |
| Check constraint | Values/rows must satisfy boolean condition |
| `@Version` or versionless optimistic locking | Detects updates based on stale state no longer matching |
| Pessimistic lock | Coordinates concurrent access via DBMS locks |
| Transaction isolation | Governs what changes transactions observe and how conflicts are handled |

For example, `UNIQUE(email)` is still necessary even if an entity uses `OptimisticLockType.ALL`. If two transactions concurrently create two customers with the same email, optimistic locking on existing customer rows cannot replace the unique constraint.

Likewise, ALL/DIRTY does not enforce `balance >= 0`. Appropriate constraints or atomic updates are still required.

## 16. Handling conflicts when Hibernate detects stale state

When an update with an optimistic predicate affects 0 rows, Hibernate can detect stale state. Depending on API and framework, the application may see:

- `jakarta.persistence.OptimisticLockException`.
- `org.hibernate.StaleObjectStateException` or equivalent stale-state error.
- Exceptions translated by Spring into the optimistic locking failure hierarchy.

Exact exception types depend on call path, Hibernate version, and integration layer.

### 16.1. Do not keep using a failed transaction normally

When an optimistic conflict happens:

1. Roll back the current transaction/unit of work via the transaction manager.
2. Do not try to re-flush stale state in the same persistence context as if nothing happened.
3. Report the conflict or reload fresh data in a new transaction.
4. If retryable, re-run the **entire business operation** on fresh state.
5. Bound retries and ensure idempotency where needed.

Never auto-retry a money transfer, order creation, or notification dispatch without accounting for side effects already executed outside the transaction.

### 16.2. Conflict does not necessarily mean "someone else just edited it"

Zero affected rows can result from:

- The row was deleted.
- A value inside the optimistic predicate changed.
- Tenant/filter or soft-delete conditions no longer match.
- Mapping and SQL predicate mismatch the data.
- A trigger or external writer altered a checked column.

User-facing messages can say "the data changed or no longer exists; please reload" rather than asserting someone else definitely edited it.

## 17. Do ALL/DIRTY reduce batching opportunities?

Versionless locking SQL can carry more predicates and bind parameters than `@Version`. With `DIRTY` combined with `@DynamicUpdate`, the number of SQL shapes depends on which attribute subsets change.

This can affect:

- JDBC statement batching when entities have differing sets of dirty fields.
- Statement caches due to varying SQL shapes.
- Bind parameter and SQL parsing overhead.
- Execution plans depending on DBMS and data types.
- Observability/logging due to longer SQL statements.

Even with multi-column predicates, `id = ?` usually still lets the DBMS locate the row via primary key; remaining comparisons validate state. Do not assume every column in WHERE needs a separate index. Evaluate via execution plans and real workloads.

## 18. Testing versionless mappings in a real environment

A minimal test should create two independent persistence contexts and coordinate transactions:

1. T1 loads product and retains old state.
2. T2 loads the same product.
3. T1 modifies a field and flushes/commits.
4. T2 modifies a field per the test scenario and flushes.
5. Inspect affected row counts, SQL, and exceptions.
6. Repeat with same-field and different-field edits.

### 18.1. ALL scenario

With `ALL`, T1 and T2 modify two different attributes. After T1 commits, T2 should normally conflict because at least one old value in the ALL predicate changed.

### 18.2. DIRTY scenario

With `DIRTY` and `@DynamicUpdate`:

- Both editing `price`: the later transaction conflicts since old price changed.
- One editing `price`, the other editing `description`: both can succeed when fields are independent and individual predicates still match.

### 18.3. Inspecting SQL

Enable SQL logging in test environments and check:

- Columns appearing in `SET`.
- Columns appearing in `WHERE`.
- Predicates for `NULL` values.
- Updated row counts.
- Exception timing: flush vs. commit.

Do not test only exceptions with mocked unit tests; the mechanism relies on actual SQL and DBMS row counts.

## 19. Two-transaction integration test example

Below illustrates coordination structure. `EntityManagerFactory` setup, fixtures, and transaction helpers depend on your project's test framework.

```java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

try {
    em1.getTransaction().begin();
    em2.getTransaction().begin();

    Product p1 = em1.find(Product.class, 10L);
    Product p2 = em2.find(Product.class, 10L);

    // T1 changes price.
    p1.changePrice(new BigDecimal("120.00"));
    em1.flush();

    // T2 changes description.
    p2.changeDescription("Compact");

    // With ALL: may conflict because price changed.
    // With DIRTY + DynamicUpdate: may succeed,
    // because T2 checks only old description.
    em2.flush();

    em1.getTransaction().commit();
    em2.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em1.getTransaction().isActive()) {
        em1.getTransaction().rollback();
    }
    if (em2.getTransaction().isActive()) {
        em2.getTransaction().rollback();
    }
    throw ex;
} finally {
    em1.close();
    em2.close();
}
```

This is an ordering illustration, not a complete portable test. In practice, if `em2.flush()` conflicts, transaction T2 may already be rollback-only; do not call commit on T2 as if flush succeeded. Each test scenario needs fresh fixtures or clean rollback/re-seeding so it does not depend on prior runs.

## 20. Versionless locking with relationships and collections

An entity may hold:

```java
@OneToMany(mappedBy = "product")
private List<ProductReview> reviews;
```

Reviews normally live in a separate table. Adding a review does not necessarily update the `product` row; hence optimistic locking `ALL` on product does not automatically detect a newly added review.

If a business rule states "price can only be changed when no new reviews exist," another mechanism is needed:

- A lock or version on a row representing business state.
- Updating a revision field on product when adding reviews under a uniform protocol.
- Using transaction isolation matching the predicate.
- Designing constraints if expressible in the database.

Never interpret `ALL` as "all rows across the entire entity graph." It scopes attributes of the mapped entity, not locks across all related tables.

## 21. When to choose `@Version` over versionless locking?

If the schema can be altered, `@Version` is usually simpler and more predictable.

| Criterion | `@Version` | Versionless `ALL` | Versionless `DIRTY` |
|---|---|---|---|
| Needs version column | Yes | No | No |
| Checking mechanism | Version token | Old values of multiple attributes | Old values of dirty attributes |
| Detects edit-and-revert | Detects via incremented version | May miss it | May miss it if relevant field reverted |
| Concurrent edits to different fields on same row | Conflicts once version increments | Usually conflicts | Both can succeed |
| JPA portability | Standard | Hibernate-specific | Hibernate-specific |
| Dependency on column type comparison | Lower | Higher | Higher |
| Suits unmodifiable legacy schema | No if column truly cannot be added | Possible | Possible |
| Multi-field invariant on same row | Token covers versioned updates | Conservative across checked fields | Must watch dirty fields and invariants |
| Stale client across multiple requests | Can send version token to client | No equivalent durable token | No equivalent durable token |

If a system can add a version column, migration cost is usually well worth avoiding the long-term limitations of whole-attribute comparisons.

## 22. Configurations to avoid

### 22.1. DIRTY without DynamicUpdate

This configuration easily causes misleading behavior: the predicate checks only dirty fields while the update writes unchanged fields too. A later transaction can overwrite edits it never checked.

Always pair `@OptimisticLocking(type = OptimisticLockType.DIRTY)` with `@DynamicUpdate` per your Hibernate version's documentation.

### 22.2. ALL on entities with many unreliably comparable columns

If an entity has LOBs, generated columns, or special data types, ALL predicates can be incompatible or very expensive. Inspect mappings and actual SQL before adopting.

### 22.3. DIRTY for data with cross-column invariants

If price, discount, tax, and final amount must remain mutually consistent, letting transactions edit fields independently can produce invalid state. Use ALL or an appropriate invariant-protection mechanism.

### 22.4. Treating @SelectBeforeUpdate as a version token

Selecting right before updating does not give the client a durable revision. It does not replace version tokens passed across requests and does not solve stale forms generally.

### 22.5. Testing inside only one persistence context

Two reads in the same context do not create concurrency. To test optimistic conflicts, use two independent contexts/transactions and coordinate update ordering.

### 22.6. Ignoring writers outside Hibernate

If batch SQL, ETL, or another service updates the same table, verify how they interact with predicates. An uncooperative writer can still create unexpected behaviors.

## 23. Practice exercise: updating a product from two screens

An admin screen edits price; a content screen edits description. Both use the same `Product` entity and a legacy schema lacking a version column.

Initial data:

```text
id = 10
name = Keyboard
price = 100.00
description = Mechanical
```

### Tasks

1. Map `Product` with `OptimisticLockType.ALL` and write the logical SQL when changing price.
2. Switch to `DIRTY` + `DynamicUpdate`. Write the logical SQL for the description-editing transaction.
3. Describe what happens when two transactions both edit `price`.
4. Describe what happens when T1 edits `price` and T2 edits `description`.
5. Explain why DIRTY should not be used if `price` and `description` participate in a single block invariant.
6. Explain why `@SelectBeforeUpdate` cannot replace a version token sent to the client.

### Solution hints

With `ALL`, when T1 changes price, the predicate checks `name`, `price`, and `description` against old state. If T2 edited description before T1 updates, one predicate value no longer matches and T1 conflicts.

With `DIRTY`, T1 changing price checks old price; T2 changing description checks old description. With `@DynamicUpdate`, each update sets only the dirty column, so two independent edits can both succeed.

If both edit price, the later transaction finds the old price no longer matches and conflicts. If fields share an invariant, DIRTY can let incompatible combinations through; use ALL or another concurrency/constraint mechanism.

`@SelectBeforeUpdate` helps certain detached update paths fetch a snapshot, yet does not retain the initial read's revision token over time and does not know which data version a request was built from.

## 24. Self-check questions

**1.** How does versionless optimistic locking differ from `@Version`?

**Answer:** It uses old attribute values in the `WHERE` clause instead of a version column incremented after updates.

**2.** How do ALL and DIRTY differ?

**Answer:** ALL checks a broader set of attributes, whereas DIRTY checks only changed attributes. Thus DIRTY can allow two independent updates on the same row to succeed concurrently.

**3.** Why does DIRTY need `@DynamicUpdate`?

**Answer:** So the `UPDATE` sets only dirty columns, avoiding writing back stale values of other fields and overwriting another transaction's changes.

**4.** Under DIRTY, can two transactions editing the same field both succeed?

**Answer:** If the first transaction changed the value, the second transaction's predicate checking the old value of the dirty field typically fails to match, detecting a conflict.

**5.** Why can ALL trigger conflicts even when two users edit different fields?

**Answer:** Because the predicate also checks old values of non-dirty fields; changing any field in the comparison scope causes the predicate not to match.

**6.** Does `@SelectBeforeUpdate` replace `@Version` for stale client requests?

**Answer:** No. It can fetch a snapshot along a detached update path, yet does not supply a durable revision token across multiple requests.

**7.** Does versionless locking detect a value that changed and then reverted back?

**Answer:** Not necessarily. If the current value equals the old value in the predicate, the update can still match; a version counter detects that update history.

**8.** Does ALL protect collections in other tables?

**Answer:** No. ALL checks attributes of the mapped entity; it does not lock rows across the entire relationship graph.

**9.** Why can DIRTY violate multi-field invariants?

**Answer:** Two transactions editing different fields can both succeed even when the final combined values violate a domain rule.

**10.** When an optimistic conflict occurs, should you re-flush the same context?

**Answer:** Normally roll back the failed unit of work, load fresh state in a new transaction, and re-evaluate business logic; do not continue using stale state as normal.

## 25. Key principles to remember

- **`@Version` remains the standard JPA choice and is usually most predictable** when a version column can be added to the schema.
- **Versionless optimistic locking is a Hibernate extension**, using old attribute values in the update predicate instead of a version token.
- **`OptimisticLockType.ALL`** detects changes across checked attributes, even on fields not modified by the current transaction.
- **`OptimisticLockType.DIRTY`** checks only dirty fields, permitting independent updates to different fields.
- **`@DynamicUpdate` must accompany DIRTY** so `UPDATE` does not write stale values back to other fields.
- **`@SelectBeforeUpdate`** helps fetch snapshots in certain detached update flows, yet is not a cross-request version token.
- **Value comparisons cannot reliably detect change history** if a value reverts to its initial state.
- **Locking scope does not automatically include relationships or collections in other tables.**
- **DIRTY can violate cross-column invariants** when coupled fields are edited independently.
- **ALL/DIRTY do not replace transaction isolation, database constraints, or pessimistic locks.**
- **After a conflict, roll back and reprocess in a fresh unit of work** under a bounded retry policy.
- **Inspect SQL and behavior on your actual Hibernate version and DBMS**, especially with LOBs, nulls, generated columns, triggers, and detached entities.

When a schema cannot have a version column, ALL and DIRTY offer two optimistic value-based checking approaches. Choose ALL when every edit to the row must be detected; choose DIRTY when attributes can be updated independently and dynamic update is configured. If business requirements demand detecting every edit, protecting data across multiple requests, or enforcing multi-row invariants, also evaluate version tokens, locks, isolation, and database constraints. No single annotation replaces concurrency design at both the ORM and data layers.
