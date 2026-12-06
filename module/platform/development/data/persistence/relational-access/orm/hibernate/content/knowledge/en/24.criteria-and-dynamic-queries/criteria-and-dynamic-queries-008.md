# CriteriaUpdate, CriteriaDelete, and Context Synchronization Rules in Hibernate ORM

In Jakarta Persistence, the **Criteria API** is not limited to building dynamic `SELECT` queries. The API also provides two write query types:

- **`CriteriaUpdate<T>`**: constructs a bulk `UPDATE` statement on entity `T`.
- **`CriteriaDelete<T>`**: constructs a bulk `DELETE` statement on entity `T`.

This lets an application build update or delete conditions at runtime without concatenating JPQL/HQL strings. For instance, a catalog maintenance job can deactivate discontinued products by tenant and cutoff date; a cleanup task can purge expired tokens.

The most important point: **`CriteriaUpdate` and `CriteriaDelete` execute bulk DML directly against the database; they do not update managed Java objects in the Persistence Context and do not go through the entity lifecycle like setters + dirty checking or `EntityManager.remove()`.**

This affects:

1. **First-level cache/Persistence Context**: already-loaded entities can retain stale data after bulk DML.
2. **`@Version` and optimistic locking**: versions are not automatically checked/incremented as when Hibernate flushes managed entities.
3. **Lifecycle callbacks**: `@PreUpdate`, `@PreRemove`, and audit listeners are not invoked individually for each affected entity.
4. **Cascade and orphan removal**: bulk delete is not equivalent to calling `remove()` on each root.
5. **Database constraints and caches**: FKs, triggers, and transactions still apply, while Hibernate cache synchronization strategies must be clearly understood.

This lesson focuses on **writing `CriteriaUpdate`/`CriteriaDelete` correctly and handling Persistence Context synchronization before, during, and after bulk DML**. Examples use Java, Jakarta Persistence, and Hibernate; the Spring Data JPA section covers a common integration rather than a mandatory part of the Criteria API.

---

## 1. Where CriteriaUpdate and CriteriaDelete Fit in the Criteria API

A normal read query uses `CriteriaQuery<T>`:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaQuery<Product> query =
    cb.createQuery(Product.class);

Root<Product> product = query.from(Product.class);

query.select(product)
     .where(cb.isTrue(product.get("active")));

List<Product> results =
    entityManager.createQuery(query).getResultList();
```

Here, the query fetches `Product` rows and Hibernate places matching entities into the persistence context as needed.

Bulk update uses `CriteriaUpdate<Product>`:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> product = update.from(Product.class);

update.set(product.<Boolean>get("active"), false);
update.where(cb.equal(product.get("id"), productId));

int affected = entityManager
    .createQuery(update)
    .executeUpdate();
```

Bulk delete uses `CriteriaDelete<Product>`:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();

CriteriaDelete<Product> delete =
    cb.createCriteriaDelete(Product.class);

Root<Product> product = delete.from(Product.class);

delete.where(cb.equal(product.get("id"), productId));

int affected = entityManager
    .createQuery(delete)
    .executeUpdate();
```

### 1.1. Comparing the Three Criteria Types

| Criterion | `CriteriaQuery<T>` | `CriteriaUpdate<T>` | `CriteriaDelete<T>` |
|---|---|---|---|
| Purpose | Read data | Update a set of rows | Delete a set of rows |
| Created via | `cb.createQuery(...)` | `cb.createCriteriaUpdate(...)` | `cb.createCriteriaDelete(...)` |
| Specify root entity | `from(...)` | `from(...)` | `from(...)` |
| Specify data | `select`/`multiselect` | `set` | No `set` |
| Condition | `where` | `where` | `where` |
| Execution | `getResultList()`/`getSingleResult()` | `executeUpdate()` | `executeUpdate()` |
| Typical result | Entities/DTOs/scalars | Affected count | Affected count |
| Managed object sync | Entities loaded per context rules | Does not sync already-loaded objects | Does not remove already-loaded objects |

`CriteriaUpdate` and `CriteriaDelete` represent **bulk mutations**, not a set of entities awaiting dirty checking.

### 1.2. Why Is It Called "Bulk" Even When WHERE Matches Only One Row?

"Bulk" describes the **execution path**, not a requirement to modify many rows. For example:

```java
delete.where(cb.equal(root.get("id"), 42L));
```

Even if only one row is deleted, it is still a bulk `CriteriaDelete`: Hibernate does not load the entity and call `remove(entity)`. Therefore, all context, version, and callback caveats still apply.

## 2. Entity Model Used in This Lesson

Suppose a multi-tenant application has a `products` table:

```java
import jakarta.persistence.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private UUID tenantId;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private boolean active;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal price;

    @Column(name = "discontinued_at")
    private Instant discontinuedAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    @Column(nullable = false)
    private long version;

    protected Product() {
    }

    public Long getId() {
        return id;
    }

    public boolean isActive() {
        return active;
    }

    public long getVersion() {
        return version;
    }

    public void deactivate() {
        active = false;
    }

    public void changePrice(BigDecimal newPrice) {
        price = newPrice;
    }

    @PreUpdate
    void updateTimestamp() {
        updatedAt = Instant.now();
    }
}
```

Three important characteristics:

- `tenantId` scopes updates to a specific tenant.
- `@Version` enables optimistic locking on the managed-entity update path.
- `@PreUpdate` updates the modification timestamp when an entity passes through the corresponding update lifecycle.

Below, we will see that bulk `CriteriaUpdate` **does not automatically invoke `updateTimestamp()`**, nor does it **automatically increment version** without explicit handling.

Examples assume the project provides `EntityManager`, Spring transactions where services are used, and matching migrations/schemas. Standalone snippets illustrate each API; when integrating into an application, add appropriate imports, DTOs, exceptions, and dependency injection.

## 3. CriteriaUpdate: Building UPDATE via a Typed API

Basic workflow:

1. Obtain `CriteriaBuilder`.
2. Create `CriteriaUpdate<Product>`.
3. Create the root via `update.from(Product.class)`.
4. Call `set(...)` for one or more attributes.
5. Build `Predicate`s in `where(...)`.
6. Execute `entityManager.createQuery(update).executeUpdate()`.

### 3.1. Example: Deactivating Discontinued Products

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.*;

import java.time.Instant;
import java.util.UUID;

public int deactivateProducts(
        EntityManager em,
        UUID tenantId,
        Instant cutoff,
        Instant now) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaUpdate<Product> update =
        cb.createCriteriaUpdate(Product.class);

    Root<Product> product = update.from(Product.class);

    update.set(product.<Boolean>get("active"), false);
    update.set(product.<Instant>get("updatedAt"), now);

    Predicate sameTenant = cb.equal(
        product.get("tenantId"),
        tenantId
    );

    Predicate currentlyActive = cb.isTrue(
        product.<Boolean>get("active")
    );

    Predicate discontinuedBefore = cb.lessThan(
        product.<Instant>get("discontinuedAt"),
        cutoff
    );

    update.where(
        cb.and(
            sameTenant,
            currentlyActive,
            discontinuedBefore
        )
    );

    return em.createQuery(update).executeUpdate();
}
```

Equivalent HQL intent:

```sql
update Product p
set p.active = false,
    p.updatedAt = :now
where p.tenantId = :tenantId
  and p.active = true
  and p.discontinuedAt < :cutoff
```

Hibernate translates the Criteria model into an SQL update against the physical table and columns.

### 3.2. `Root<Product>` Is Not a Product Object

`Root<Product> product` is a **node describing the entity in the query**, not a Product instance fetched from the database.

Therefore:

```java
update.set(product.<Boolean>get("active"), false);
```

does not call `Product.deactivate()` on each row. It adds an assignment to the UPDATE structure.

### 3.3. Adding Multiple SET Clauses

You can call `set` multiple times:

```java
update.set(product.<Boolean>get("active"), false);
update.set(product.<Instant>get("updatedAt"), now);
update.set(product.<String>get("name"), "ARCHIVED");
```

However, assignments must be valid per mapping, attribute type, and provider update rules. Avoid bulk-updating fields acting as primary identifiers or critical foreign keys unless the domain permits it.

## 4. Using Expressions in CriteriaUpdate.set

`set` accepts not only literals, but also `Expression`s.

Example increasing price by a percentage:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

Expression<BigDecimal> newPrice = cb.prod(
    p.<BigDecimal>get("price"),
    new BigDecimal("1.05")
);

update.set(p.<BigDecimal>get("price"), newPrice);
update.where(
    cb.equal(p.get("tenantId"), tenantId),
    cb.isTrue(p.<Boolean>get("active"))
);

int changed = em.createQuery(update).executeUpdate();
```

This performs the arithmetic directly in the database according to the numeric mapping. For money, you still need clear rounding, scale, and constraint policies; do not assume multiplication yields the exact business outcome across every dialect.

### 4.1. SET Expressions Differ from Java Updates

Hibernate does not load each Price, multiply it in Java, and invoke setters. The database evaluates the expression using the `NULL` semantics and numeric types of the generated SQL.

### 4.2. Incrementing Counters

Another example is incrementing a counter:

```java
CriteriaUpdate<InventoryCounter> update =
    cb.createCriteriaUpdate(InventoryCounter.class);

Root<InventoryCounter> c =
    update.from(InventoryCounter.class);

update.set(
    c.<Long>get("totalRequests"),
    cb.sum(c.<Long>get("totalRequests"), 1L)
);

update.where(cb.equal(c.get("id"), counterId));
```

This avoids the read-increment-in-Java-write race condition. Still, it remains a bulk path—callbacks do not run, and appropriate version/transaction rules are needed if other updates occur.

## 5. Building Dynamic Conditions Without Concatenating JPQL Strings

The biggest strength of the Criteria API is constructing conditions from optional inputs.

Example maintenance filter:

```java
public record DeactivationFilter(
    UUID tenantId,
    Instant discontinuedBefore,
    BigDecimal minimumPrice,
    boolean onlyCurrentlyActive
) {}
```

Building predicates:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

update.set(p.<Boolean>get("active"), false);
update.set(p.<Instant>get("updatedAt"), now);

List<Predicate> predicates = new ArrayList<>();

// Tenant restriction is always mandatory, never optional.
predicates.add(
    cb.equal(p.get("tenantId"), filter.tenantId())
);

if (filter.discontinuedBefore() != null) {
    predicates.add(
        cb.lessThan(
            p.<Instant>get("discontinuedAt"),
            filter.discontinuedBefore()
        )
    );
}

if (filter.minimumPrice() != null) {
    predicates.add(
        cb.greaterThanOrEqualTo(
            p.<BigDecimal>get("price"),
            filter.minimumPrice()
        )
    );
}

if (filter.onlyCurrentlyActive()) {
    predicates.add(cb.isTrue(p.<Boolean>get("active")));
}

update.where(
    cb.and(predicates.toArray(new Predicate[0]))
);

int changed = em.createQuery(update).executeUpdate();
```

Points to note:

- Conditions are added intentionally rather than concatenating arbitrary input into SQL syntax.
- `tenantId` is kept mandatory to prevent updating another tenant's data.
- An empty predicate set can result in an UPDATE affecting all rows. For mutations, always enforce **safety guardrails** when critical conditions are missing.
- `NULL` in SQL follows three-valued logic: `discontinuedAt < :cutoff` does not select rows where `discontinuedAt IS NULL`.

### 5.1. Using ParameterExpression

To separate query structure from values:

```java
ParameterExpression<Instant> cutoffParam =
    cb.parameter(Instant.class, "cutoff");

update.where(
    cb.equal(p.get("tenantId"), tenantId),
    cb.lessThan(
        p.<Instant>get("discontinuedAt"),
        cutoffParam
    )
);

jakarta.persistence.Query query =
    em.createQuery(update);

int changed = query
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

`ParameterExpression` is helpful when reusing query construction logic, enforcing explicit typing, or using named parameters like JPQL/HQL.

### 5.2. The Criteria API Does Not Enforce Authorization Automatically

Structurally safe dynamic predicates do not guarantee proper business scope. If you omit a tenant, project, or permission condition, the statement can modify far more rows than intended.

For mutations, model scope constraints as a mandatory part of the repository/application service contract.

## 6. CriteriaDelete: Deleting Data by Predicate

The workflow mirrors `CriteriaUpdate` without `set`.

Example deleting expired tokens:

```java
@Entity
@Table(name = "reset_tokens")
public class ResetToken {

    @Id
    private UUID id;

    @Column(nullable = false)
    private UUID tenantId;

    @Column(nullable = false)
    private Instant expiresAt;

    @Column(nullable = false)
    private boolean used;
}
```

Cleanup code:

```java
public int deleteExpiredTokens(
        EntityManager em,
        UUID tenantId,
        Instant cutoff) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaDelete<ResetToken> delete =
        cb.createCriteriaDelete(ResetToken.class);

    Root<ResetToken> token =
        delete.from(ResetToken.class);

    delete.where(
        cb.equal(token.get("tenantId"), tenantId),
        cb.lessThan(
            token.<Instant>get("expiresAt"),
            cutoff
        )
    );

    return em.createQuery(delete).executeUpdate();
}
```

Equivalent intent:

```sql
delete from ResetToken t
where t.tenantId = :tenantId
  and t.expiresAt < :cutoff
```

No `List<ResetToken>` is returned. The database deletes matching rows; managed token objects in the EntityManager can still retain stale state.

### 6.1. Delete vs. Deactivate Are Not the Same

If you want to preserve history, do not use `CriteriaDelete` merely because the API exists. Soft delete is normally a `CriteriaUpdate`:

```java
CriteriaUpdate<Product> softDelete =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = softDelete.from(Product.class);

softDelete.set(p.<Boolean>get("active"), false);
softDelete.where(cb.equal(p.get("id"), productId));
```

This is a bulk UPDATE, not an entity `remove()` call. Hibernate-specific soft-delete mappings must be verified per version and bulk DML path; never assume `CriteriaDelete` automatically translates into the entity's soft-delete workflow.

## 7. FROM and JOIN Limitations in Bulk Criteria

A `CriteriaQuery` for SELECT can declare multiple roots, joins, select expressions, and ordering.

With `CriteriaUpdate` / `CriteriaDelete`, the DML target is focused on **a single target root entity**. Standard bulk DML restricts joins on the update/delete root; you cannot take a SELECT Criteria query with multiple roots/joins and paste it into a mutation.

Example not to assume:

```java
CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

// Do not assume arbitrary joins on an UPDATE root
// are portable across all providers:
Join<Product, Category> category = p.join("category");
```

The portable rule is to avoid arbitrary JOINs on the target root of bulk UPDATE/DELETE. When you need conditions referencing another entity, use a **subquery** or valid association paths within grammar/provider limits.

### 7.1. Subqueries for Related Conditions

Example deleting tokens whose IDs appear in revoked tokens. Assume `RevokedToken` has a `tokenId` attribute of type UUID:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaDelete<ResetToken> delete =
    cb.createCriteriaDelete(ResetToken.class);

Root<ResetToken> token =
    delete.from(ResetToken.class);

Subquery<UUID> revokedIds =
    delete.subquery(UUID.class);

Root<RevokedToken> revoked =
    revokedIds.from(RevokedToken.class);

revokedIds.select(revoked.<UUID>get("tokenId"));

delete.where(
    cb.equal(token.get("tenantId"), tenantId),
    token.<UUID>get("id").in(revokedIds)
);

int affected = em.createQuery(delete).executeUpdate();
```

The subquery sits inside the condition and references `RevokedToken` via its own subquery root. The database selects the matching tokens.

Depending on the database and Hibernate version, `IN (subquery)` rendering or correlated subquery expressions can differ; verify generated SQL when using advanced structures.

### 7.2. Do Not Use Fetch Joins in Bulk Mutations

`JOIN FETCH` initializes associations on selected entities. Bulk UPDATE/DELETE does not return an object graph to fetch, so fetch joins have no role here.

If you need per-child handling and lifecycle callbacks, use the entity operation path or split workflows by aggregate instead of trying to fetch join in `CriteriaDelete`.

### 7.3. No Portable ORDER BY/LIMIT on CriteriaDelete

Standard bulk `CriteriaDelete` specifies deletion criteria, not root pagination APIs like `CriteriaQuery`.

To delete in chunks:

- Select IDs using `CriteriaQuery`/SELECT with deterministic ordering and a limit.
- Run `CriteriaDelete` with `id IN :ids` for the selected chunk.
- Loop with well-defined transaction boundaries and retries.
- Accept that concurrent changes can alter the target ID set unless suitable locking/snapshotting is designed.

Never assume "limit 100" on `CriteriaDelete` is supported across all DBs/dialects.

## 8. Context Synchronization Rules: The Central Issue

The **Persistence Context** is the set of managed entities and tracked state held by an `EntityManager`/`Session`.

Example:

```java
Product first = em.find(Product.class, 10L);
Product again = em.find(Product.class, 10L);

System.out.println(first == again); // Usually true.
```

Within the same context, Hibernate generally returns the exact same managed instance for the same entity type + ID. The context stores snapshots, state, and metadata for dirty checking.

### 8.1. What Happens After CriteriaUpdate?

Suppose `Product#10` in the database has:

```text
id = 10
active = true
version = 3
```

Code:

```java
Product managed = em.find(Product.class, 10L);

CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

update.set(p.<Boolean>get("active"), false);
update.where(cb.equal(p.get("id"), 10L));

em.createQuery(update).executeUpdate();

System.out.println(managed.isActive());
```

The output **may still be `true`** even though the database row now has `active=false`.

Diagram:

```text
Before bulk:
    Persistence Context              Database
    Product#10.active = true    <--> Product#10.active = true

Bulk CriteriaUpdate:
    UPDATE products SET active = false WHERE id = 10

After bulk:
    Persistence Context              Database
    Product#10.active = true         Product#10.active = false
             ^
             |
       managed object stale
```

Hibernate does not scan all managed `Product` instances to mutate fields matching a `CriteriaUpdate`, because the mutation executes in the database based on predicates.

### 8.2. CriteriaDelete Is Even Riskier If Old Objects Are Reused

```java
Product managed = em.find(Product.class, 10L);

CriteriaDelete<Product> delete =
    cb.createCriteriaDelete(Product.class);

Root<Product> p = delete.from(Product.class);

delete.where(cb.equal(p.get("id"), 10L));

em.createQuery(delete).executeUpdate();

// managed remains an existing Java reference;
// it is not automatically transitioned to Removed by bulk delete.
```

If code continues calling getters, it sees stale data; if it modifies the entity and flushes, it can hit stale-state/optimistic-locking exceptions or errors because the row no longer exists.

### 8.3. Calling `find()` Again in the Same Context Does Not Guarantee Fresh Data

```java
Product a = em.find(Product.class, 10L);

executeBulkCriteriaUpdate();

Product b = em.find(Product.class, 10L);
```

`b` is normally the same object `a` from the identity map. Calling `find()` does not guarantee a fresh SELECT or synchronized state.

**The solution must act on the context state**, not merely re-invoke entity lookup APIs.

## 9. The flush → bulk DML → clear Pattern

A common workflow when mixing managed changes with bulk mutations is:

```text
1. FLUSH managed changes that must be preserved
            |
            v
2. EXECUTE UPDATE/DELETE directly in DB
            |
            v
3. CLEAR context if stale objects must be avoided
            |
            v
4. RELOAD entities in a new/cleared context if needed
```

Example:

```java
@Transactional
public int deactivateAndReloadContext(Instant cutoff) {
    // Previously staged managed changes:
    em.flush();

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaUpdate<Product> update =
        cb.createCriteriaUpdate(Product.class);

    Root<Product> p = update.from(Product.class);

    update.set(p.<Boolean>get("active"), false);
    update.where(
        cb.lessThan(
            p.<Instant>get("discontinuedAt"),
            cutoff
        )
    );

    int affected = em.createQuery(update).executeUpdate();

    em.clear();

    return affected;
}
```

This is an **intentional pattern**, not a rule that all three calls must appear after every `CriteriaUpdate`/`CriteriaDelete`.

### 9.1. When Do You Need to Flush First?

When the context holds unflushed managed changes and:

- The bulk predicate needs to see those changes.
- Bulk DML depends on prior write ordering.
- Code intends to call `clear()` while preserving pending changes.

Example:

```java
Product product = em.find(Product.class, id);
product.changePrice(new BigDecimal("90.00"));

// If the bulk predicate checks price, DB must see the new price.
em.flush();

executeBulkUpdateForExpensiveProducts();
```

Hibernate has auto-flush mechanisms depending on flush mode and query spaces, but when correctness depends on ordering, an explicit flush makes intent unambiguous.

### 9.2. Flush Is Not Commit

`em.flush()` sends pending DML to the DB within the transaction; **it does not commit**. If the transaction later rolls back, flushed changes roll back together with the bulk SQL.

### 9.3. What Does Clear After DML Solve?

`em.clear()` detaches all entities in the persistence context. Afterward, `em.find(Product.class, id)` can load fresh state from the database instead of returning a stale managed entity.

However:

- `clear()` does not update Java objects already held in local variables.
- Those old objects become detached and may still hold stale field values.
- `clear()` affects the **entire context**, not just the Product entity type.
- Unflushed changes lose the chance to be automatically synchronized.

### 9.4. Never Use clear Without Understanding Pending State

```java
Order order = em.find(Order.class, orderId);
order.changeStatus("APPROVED");

executeProductBulkUpdate();

em.clear(); // Can detach order before its update is flushed.
```

If the `order` change was not flushed, committing the transaction after `clear()` will not necessarily persist it. Silent lost updates can occur.

When a transaction touches multiple distinct aggregates, it is often cleaner to **separate bulk mutations into a dedicated transaction**, rather than clearing the entire context mid-workflow.

## 10. Refresh, Detach, and Fresh Transactions

`clear()` is not the only option.

### 10.1. Refreshing a Managed Entity

If only a few entities need resynchronization:

```java
Product product = em.find(Product.class, productId);

int affected = executeBulkCriteriaUpdate(productId);

if (affected == 1) {
    em.refresh(product);
}
```

`refresh(product)` reloads the managed entity's state from the database (subject to provider semantics, locks, filters, and transactions), replacing stale values.

Warnings:

- Refresh can overwrite unflushed changes on that entity.
- Executes extra SQL.
- Cascade REFRESH can affect associations if configured in mappings.
- Refreshing an entity deleted by bulk DELETE can fail because the row no longer exists.
- Refreshing thousands of entities defeats the performance benefit of bulk DML.

### 10.2. Detaching a Single Entity

`em.detach(product)` detaches only that object without clearing the entire context. Still, the old Java reference remains stale; to read fresh state, load a managed instance after detaching.

### 10.3. Fresh Transaction After Bulk

A clean design:

```text
Transaction A:
    bulk CriteriaUpdate
    COMMIT
    EntityManager/context ends

Transaction B:
    query fresh data needed
    map DTO or run next step
```

This keeps code from accidentally reusing stale managed state. However, splitting across transactions **loses atomicity** across steps in separate transactions. Only split if business rules allow it.

### 10.4. Synchronization Choice Table

| Need | Suitable Action | Warning |
|---|---|---|
| Pending changes must be saved before bulk | `flush()` | Flushes all dirty managed state |
| Need to discard all stale managed state | `clear()` | Detaches entire context; loses unflushed changes |
| Only need to update one surviving managed entity | `refresh(entity)` | Overwrites unflushed state on that entity |
| Only want to evict one stale entity | `detach(entity)` | Old object reference still holds old fields |
| No further reads needed after bulk | End transaction/context | Usually the simplest option |
| Need fresh reads in next request | New context | Consistency depends on commit/isolation/cache |

## 11. CriteriaUpdate Does Not Invoke Dirty Checking or Domain Methods

With a managed entity:

```java
Product product = em.find(Product.class, productId);
product.deactivate();
```

Hibernate tracks state, then flushes and emits UPDATE if needed. Domain methods can enforce invariants.

With `CriteriaUpdate`:

```java
CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

update.set(p.<Boolean>get("active"), false);
update.where(cb.equal(p.get("id"), productId));

em.createQuery(update).executeUpdate();
```

`product.deactivate()` is not called per row, domain rules inside that method are not checked, and dirty checking does not run across updated instances.

If `deactivate()` contains logic:

```java
public void deactivate() {
    if (hasUnfulfilledOrders()) {
        throw new IllegalStateException("Cannot deactivate");
    }
    this.active = false;
}
```

then `CriteriaUpdate` **will not invoke** that logic. If the rule is critical, either:

- Express it via WHERE/constraints/locking/transactions; or
- Skip the bulk path, load aggregates, and invoke the domain method per entity.

### 11.1. Bulk Does Not Automatically Violate Invariants

A bulk mutation can still be completely valid when the business operation is a straightforward set-based transformation, predicates are complete, and the database enforces necessary constraints.

For example, "delete expired tokens" fits `CriteriaDelete` much better than "cancel all placed orders" with payment and shipping side effects.

## 12. `@Version`: Bulk CriteriaUpdate Does Not Automatically Increment Versions

`@Version` lets Hibernate detect optimistic locking conflicts on the managed-entity lifecycle path.

For example, a managed update can produce SQL like:

```sql
UPDATE products
SET price = ?, version = ?
WHERE id = ? AND version = ?;
```

If the row version changed concurrently, Hibernate detects the conflict by checking the updated row count.

With default `CriteriaUpdate`:

```java
CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

update.set(p.<Boolean>get("active"), false);
update.where(cb.equal(p.get("id"), productId));

em.createQuery(update).executeUpdate();
```

bulk DML **does not automatically increment `Product.version` and does not automatically check each entity's version like a managed update**.

### 12.1. Consequence Under Concurrent Updates

Suppose:

```text
Database: Product#10
    active = true
    price = 20.00
    version = 5

Transaction A: loads Product#10 at version 5

Transaction B: bulk CriteriaUpdate active=false
    version remains 5
    commit

Transaction A: modifies price
    flushes managed update WHERE version=5
```

If the version did not change, Transaction A can succeed even though B already altered state. Depending on SQL/`@DynamicUpdate`, A might overwrite `active` back to the old value or miss a business conflict.

**Never treat `@Version` as an automatic shield for bulk updates.**

## 13. Explicitly Incrementing Numeric Versions in CriteriaUpdate

With a numeric `@Version`, you can express the version increment in SET.

Assuming the entity uses `Long version` or `long version`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

update.set(p.<Boolean>get("active"), false);

update.set(
    p.<Long>get("version"),
    cb.sum(p.<Long>get("version"), 1L)
);

update.where(
    cb.equal(p.get("tenantId"), tenantId),
    cb.isTrue(p.<Boolean>get("active"))
);

int affected = em.createQuery(update).executeUpdate();
```

This is a **manual version increment**. Verify numeric type compatibility across the `@Version` mapping, `CriteriaBuilder.sum`, Hibernate version, and database dialect.

If using custom or temporal versions, numeric addition cannot be applied arbitrarily.

### 13.1. Incrementing Version Does Not Check Expected Version

If the statement only runs:

```text
WHERE active = true
SET active = false, version = version + 1
```

it increments the version on matching rows without checking which version the user originally read.

When updating an entity based on a client-known snapshot, add `WHERE version = :expectedVersion`.

### 13.2. Conditional Update with Expected Version

```java
public boolean changePriceIfUnmodified(
        EntityManager em,
        Long productId,
        long expectedVersion,
        BigDecimal newPrice,
        Instant now) {

    CriteriaBuilder cb = em.getCriteriaBuilder();

    CriteriaUpdate<Product> update =
        cb.createCriteriaUpdate(Product.class);

    Root<Product> p = update.from(Product.class);

    update.set(
        p.<BigDecimal>get("price"),
        newPrice
    );

    update.set(
        p.<Instant>get("updatedAt"),
        now
    );

    update.set(
        p.<Long>get("version"),
        cb.sum(p.<Long>get("version"), 1L)
    );

    update.where(
        cb.equal(p.get("id"), productId),
        cb.equal(p.get("version"), expectedVersion)
    );

    int affected = em.createQuery(update).executeUpdate();
    return affected == 1;
}
```

Behavior:

- Returns `true` if one row matching ID + expected version was updated.
- Returns `false` if no row matched; either the ID does not exist or the version changed.
- Version increments in the database atomically with the row update on success.
- Previously managed entity objects remain stale; context synchronization is still needed.
- Callbacks do not run because this is bulk DML.

### 13.3. When Should You Use the Managed-Entity Path?

If price updates involve rich aggregate invariants, callbacks, and domain events, using:

```java
Product product = em.find(Product.class, productId);
product.changePrice(newPrice);
```

with `@Version` is usually easier to maintain than manual `CriteriaUpdate`. Conditional bulk updates fit when update rules are simple, performance matters, and side effects are fully controlled.

## 14. HQL "update versioned" vs. CriteriaUpdate

Hibernate HQL offers the `update versioned` extension in supported versions:

```java
em.createQuery("""
    update versioned Product p
    set p.active = false
    where p.discontinuedAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

This is **HQL-specific**, not part of standard Jakarta Persistence `CriteriaUpdate`.

In `CriteriaUpdate`, there is no portable `setVersioned(true)` method in the JPA API. If version bumping is needed, express it explicitly via `set` with the appropriate version expression or choose the HQL extension if Hibernate dependency is acceptable.

Do not assume a vendor-specific extension exists in standard Criteria and treat it as portable.

## 15. CriteriaDelete and Optimistic Locking

`EntityManager.remove(managedProduct)` can enforce version checks on versioned entities under managed removal semantics.

`CriteriaDelete` does not load individual Products, so it does not automatically verify each Product's snapshot version before deleting.

To delete Product#10 **only if version still equals 5**:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaDelete<Product> delete =
    cb.createCriteriaDelete(Product.class);

Root<Product> p = delete.from(Product.class);

delete.where(
    cb.equal(p.get("id"), productId),
    cb.equal(p.get("version"), expectedVersion)
);

int affected = em.createQuery(delete).executeUpdate();

if (affected == 0) {
    // No matching row: either nonexistent or already modified.
}
```

This is a conditional delete. It checks the condition stated in WHERE, yet:

- Does not invoke `@PreRemove` or `@PostRemove`.
- Does not cascade entity removal to children like `em.remove(root)`.
- Can fail with FK violations if child rows still reference it.
- Managed Products in the context may remain present/stale unless cleared or detached.

## 16. Lifecycle Callbacks Are Bypassed by Bulk Criteria DML

An entity may define:

```java
@PreUpdate
void onUpdate() {
    updatedAt = Instant.now();
}

@PreRemove
void onRemove() {
    // Record valid local audit information.
}
```

When modifying/removing individual managed entities, callbacks execute according to JPA lifecycle rules.

However, `CriteriaUpdate` and `CriteriaDelete` are bulk operations and **do not invoke those callbacks per affected row**.

### 16.1. @PreUpdate Does Not Automatically Update updatedAt

If an entity has a callback updating `updatedAt`, this CriteriaUpdate:

```java
update.set(p.<Boolean>get("active"), false);
```

will not trigger `@PreUpdate` to update the timestamp.

If the timestamp must change, set it explicitly:

```java
update.set(p.<Instant>get("updatedAt"), now);
```

### 16.2. @PreRemove Is Not Invoked by CriteriaDelete

If code uses:

```java
em.remove(managedProduct);
```

then `@PreRemove` runs per the lifecycle.

If code uses:

```java
em.createQuery(criteriaDelete).executeUpdate();
```

no per-entity Java callback fires for each deleted Product.

### 16.3. Entity Listeners and Hibernate Envers

Audit mechanisms relying on entity lifecycle events, such as certain Hibernate Envers/listener setups, may not record per-entity revisions for bulk DML.

If the application strictly requires change history:

- Use managed-entity updates/removals when row counts are reasonable.
- Use database triggers or audit tables.
- Design appropriate bulk audit SQL/CDC/outbox mechanisms.
- Or write a single batch-level audit record describing the job if business rules allow batch granularity.

Never replace an entity loop with `CriteriaUpdate` assuming all audit listeners continue working automatically.

### 16.4. Database Triggers Are a Separate Mechanism

An SQL `BEFORE UPDATE` trigger in the database still runs when bulk DML executes. That is not JPA `@PreUpdate`.

If a trigger updates timestamps or computed columns, managed entities in the context still do not automatically see those changes. Refresh or reload if subsequent code reads the new values.

## 17. Cascade REMOVE and orphanRemoval Do Not Run Automatically with CriteriaDelete

Order model:

```java
@Entity
public class PurchaseOrder {

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.REMOVE,
        orphanRemoval = true
    )
    private List<OrderLine> lines;
}
```

Entity lifecycle path:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, id);
em.remove(order);
```

Hibernate can cascade removal to `OrderLine` children per the mapping.

Bulk `CriteriaDelete` path:

```java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> o =
    delete.from(PurchaseOrder.class);

delete.where(cb.equal(o.get("status"), "DRAFT"));

em.createQuery(delete).executeUpdate();
```

There is **no** loop calling `remove(order)` and `remove(line)` for each entity.

### 17.1. Foreign Keys Are Still Enforced by the Database

If `order_lines.order_id` references `purchase_orders.id` with `ON DELETE RESTRICT`/`NO ACTION`, the database will reject deleting parents while children still exist.

If the FK has `ON DELETE CASCADE`, the database deletes child rows automatically, yet:

- Java callbacks do not run.
- The persistence context does not automatically synchronize loaded child entities.
- Entity-listener audits or events are not emitted.
- Soft-delete and retention policies must be handled separately.

### 17.2. Business Deletion vs. Data Deletion

For expired tokens with no children and no mandatory callbacks, `CriteriaDelete` is usually a great fit.

For paid orders, "deleting" may require preserving audits, issuing refunds, cancelling shipments, and emitting domain events. Never choose `CriteriaDelete` solely because one SQL statement runs faster.

## 18. Bulk DML and Optimistic Concurrency Are Parallel Concerns

A transaction containing `CriteriaUpdate` remains atomic in the database per the resource/transaction manager. However, **atomicity does not automatically provide per-entity optimistic locking semantics**.

Three scenarios:

1. **Bulk maintenance**: batch state changes independent of client versions; optionally increment version on every touched row so other transactions notice.
2. **Single-row conditional mutation**: `WHERE ID + expectedVersion`, `SET version+1`; check affected count.
3. **Domain aggregate update**: load managed entity, call domain method, let Hibernate verify `@Version` on flush.

The choice depends on invariants, row counts, and conflict-detection needs.

### 18.1. Do Not Rely on Affected Count as a Global Optimistic Lock

`executeUpdate()` returns the count of logically affected entities/rows per query/provider semantics. If updating 5,000 rows while another transaction changed fields on a few rows, the affected count alone does not tell you each row's expected version unless the query and inputs explicitly encode those checks.

### 18.2. Retries Must Open a Fresh Transaction/Context

If a mutation fails due to deadlock, serialization conflict, or a persistence exception marking the transaction rollback-only, never retry the bulk mutation inside the broken `EntityManager`/transaction. Retry the entire unit of work in a new transaction, ensuring idempotency if external side effects exist.

## 19. Semantics of executeUpdate() and Affected Count

`int affected = em.createQuery(update).executeUpdate();` generally reports the number of logical entities/rows affected by the bulk statement per provider semantics.

Be careful, though:

- An SQL UPDATE can match a row even when the new value equals the old value.
- Databases/drivers can differ in affected-row reporting for certain operations.
- With multi-table inheritance, Hibernate may emit multiple SQL statements for one bulk operation.
- The returned count does not necessarily equal the sum of physical rows across all hierarchy tables.

If business logic needs the count of products **transitioned from active to inactive**, include the old state in WHERE:

```java
update.where(
    cb.isTrue(p.<Boolean>get("active")),
    cb.equal(p.get("tenantId"), tenantId)
);
```

Then the query targets only rows that are active at the moment of mutation.

### 19.1. No List of IDs Is Returned

Standard `CriteriaUpdate`/`CriteriaDelete` returns an affected count, not a list of IDs or old/new values. If you need to know exactly which rows changed:

- Select IDs beforehand under suitable transaction/isolation.
- Use native SQL with `RETURNING` if the DB supports it.
- Record audits in the database or use outbox/CDC.
- Use the entity path when per-entity lifecycle is required.

Selecting IDs first and mutating afterward is a two-step window subject to races unless proper locking/transactions are used.

## 20. Mixing Criteria DML with Criteria SELECT

A common workflow:

```java
CriteriaQuery<Product> select = cb.createQuery(Product.class);
Root<Product> p1 = select.from(Product.class);

select.select(p1).where(cb.isTrue(p1.get("active")));

List<Product> products =
    em.createQuery(select).getResultList();

// Later run CriteriaUpdate on the same Product entity.
executeBulkDeactivate();
```

After the mutation, `products` still holds the already-loaded managed Java objects. A subsequent `CriteriaQuery` SELECT can even return those same identity-map objects, causing confusion when inspecting state.

### 20.1. SELECT Count and Getters Can Disagree

Example:

```java
Product managed = em.find(Product.class, productId);

executeBulkDeactivate(productId);

Long stillActiveCount = em.createQuery("""
    select count(p)
    from Product p
    where p.id = :id and p.active = true
    """, Long.class)
    .setParameter("id", productId)
    .getSingleResult();

boolean managedValue = managed.isActive();
```

`stillActiveCount` reflects the database; `managedValue` may reflect the stale object state. Two answers can disagree inside the exact same transaction.

This is not a random Criteria bug; it is two unsynchronized layers of state.

### 20.2. When Should You Split Transactions?

If a job has a bulk-maintenance phase followed by a reporting read phase, splitting into two units of work keeps each context clean. However, do not split if business rules require all steps to commit atomically.

## 21. Query Cache, Second-Level Cache, and First-Level Cache

Hibernate has:

- **First-level cache**: the Session/EntityManager persistence context.
- **Second-level cache**: cross-Session cache if enabled and configured.
- **Query cache**: cached query results/metadata if enabled.

Bulk `CriteriaUpdate`/`CriteriaDelete` passes through Hibernate's mutation engine. The provider can perform cache invalidations based on query spaces/entity mappings depending on version.

Always remember one core rule:

**Evicting the L2/query cache does not refresh managed Java objects sitting in the first-level cache.**

### 21.1. Why `EntityManagerFactory.getCache().evict(...)` Is Not Enough

Example:

```java
Product managed = em.find(Product.class, id);

executeBulkDeactivate();

em.getEntityManagerFactory()
  .getCache()
  .evict(Product.class);
```

Even after L2 cache entries are evicted, `managed` remains the stale object in the current context. To update it, you must `refresh`, `clear` + reload, or end the context.

### 21.2. Native SQL and External Writers

If a JDBC job or external system modifies the same table outside Hibernate, Hibernate does not automatically know to invalidate caches. With native SQL, synchronized query spaces/entity mappings may need explicit configuration per Hibernate API/version.

Do not assume `CriteriaUpdate`'s cache behavior applies automatically to stored procedures or external database writers.

## 22. Transaction Boundaries for CriteriaUpdate/CriteriaDelete

Bulk mutations normally must execute inside an active write transaction.

Spring service example:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.*;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductMaintenanceService {

    private final EntityManager em;

    public ProductMaintenanceService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public int deactivateBefore(
            UUID tenantId,
            Instant cutoff,
            Instant now) {

        CriteriaBuilder cb = em.getCriteriaBuilder();

        CriteriaUpdate<Product> update =
            cb.createCriteriaUpdate(Product.class);

        Root<Product> p = update.from(Product.class);

        update.set(p.<Boolean>get("active"), false);
        update.set(p.<Instant>get("updatedAt"), now);

        update.where(
            cb.equal(p.get("tenantId"), tenantId),
            cb.isTrue(p.<Boolean>get("active")),
            cb.lessThan(
                p.<Instant>get("discontinuedAt"),
                cutoff
            )
        );

        return em.createQuery(update).executeUpdate();
    }
}
```

This is a **bulk-only unit of work**: the service does not load Product lists beforehand. Hence there is usually no stale managed Product state requiring refresh/clear. The transaction commits or rolls back under the transaction manager's rules.

### 22.1. executeUpdate Is Not Commit

`executeUpdate()` executes DML and returns the affected count, yet the transaction has not committed yet. If a later step in the same transaction throws and the transaction rolls back, the bulk changes roll back with it per DB guarantees.

### 22.2. `@Transactional(readOnly = true)` Is Inappropriate

Some integrations configure flush modes or connections for read-only optimization. Bulk mutations are write operations; declare an explicit read-write transaction.

### 22.3. Self-Invocation in Spring

Under standard Spring proxy-based transaction management, an internal method directly invoking a `@Transactional` method on the same object bypasses the proxy interceptor.

Do not assume the annotation created a transaction if the call does not cross a Spring-managed proxy. Place `@Transactional` at the application service entry point or call through an injected bean.

## 23. The Criteria API Does Not Change JPA Transaction Rules

Using `CriteriaUpdate` does not make transactions "safer" or "more atomic" than an equivalent HQL bulk query.

Compare:

```java
// HQL:
em.createQuery("""
    update Product p
    set p.active = false
    where p.tenantId = :tenant
    """)
    .setParameter("tenant", tenantId)
    .executeUpdate();
```

and:

```java
// CriteriaUpdate:
CriteriaUpdate<Product> u =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = u.from(Product.class);

u.set(p.<Boolean>get("active"), false);
u.where(cb.equal(p.get("tenantId"), tenantId));

em.createQuery(u).executeUpdate();
```

They differ in **query construction syntax**, yet both take the exact same bulk mutation path and share the exact same considerations:

- Pending managed changes before DML.
- Stale managed state after DML.
- Versions, callbacks, and cascades.
- Transactions, isolation, and locks.
- Database constraints and caches.

The Criteria API does not bypass bulk mutation limitations merely because the query is built with Java objects.

## 24. Comparing CriteriaUpdate, HQL Update, and Managed Entities

| Need | CriteriaUpdate | HQL Update | Managed Entity |
|---|---|---|---|
| Optional/complex conditions | Convenient with Predicate builders | Must assemble query safely or maintain variants | Usually loads entities and checks in Java |
| Type safety with static metamodel | Can be high | Mostly query strings | Java entity fields/methods |
| Auto-sync context after write | No | No | Yes, modifies managed object directly |
| `@PreUpdate` callbacks | No per-entity | No per-entity | Yes, per lifecycle |
| Default `@Version` | Not like entity updates | Not like entity updates | Yes |
| Multi-row DML | Yes | Yes | Potentially many statements/batches |
| Need modified managed entity back | No | No | Yes |
| Good for dynamic filters | Yes | Yes, though strings get complex | Depends on use case |
| Readability for simple queries | Can be verbose | Usually concise | Simple for a single aggregate |

**Choose based on business logic and lifecycle**, not merely line count or how "modern" an API looks.

## 25. Static Metamodel: Stronger Type Safety and Fewer Attribute-Name Errors

The Criteria API can use string attribute names:

```java
p.<Instant>get("discontinuedAt")
```

If the field is renamed to `retiredAt` and the string is missed, the error surfaces only at runtime or when the provider validates mappings.

Jakarta Persistence offers a static metamodel, usually generated by an annotation processor:

```java
// Example after annotation processor generates Product_:
Path<Instant> discontinued =
    p.get(Product_.discontinuedAt);

Path<Boolean> active =
    p.get(Product_.active);

update.set(active, false);
update.where(
    cb.lessThan(discontinued, cutoff)
);
```

`Product_` is generated per build configuration; it does not exist automatically unless the project enables the corresponding annotation processing.

### 25.1. Practical Benefits

- Compiler helps catch rename mistakes.
- Attribute types are explicit.
- IDE refactoring is safer.
- Less chance of confusing field names with SQL column names.

Still, the metamodel **does not alter bulk DML semantics**: managed objects still are not updated automatically, and callbacks still do not run.

## 26. Dynamic Conditions Need Safety Bounds

A helper might accept arbitrary options:

```java
public record DeleteTokenFilter(
    UUID tenantId,
    Instant expiresBefore,
    Boolean onlyUsed
) {}
```

If both `tenantId` and `expiresBefore` are null and code builds a `CriteriaDelete` without a WHERE clause, the query can delete **every** token. That is the single biggest risk of filter-driven mutations.

A safe design:

```java
if (filter.tenantId() == null) {
    throw new IllegalArgumentException(
        "tenantId is required for bulk mutation"
    );
}

if (filter.expiresBefore() == null) {
    throw new IllegalArgumentException(
        "expiresBefore is required for cleanup"
    );
}
```

Only then construct the `CriteriaDelete`.

### 26.1. Never Accept Arbitrary Attribute Names from Clients

The Criteria API does not stop a user from passing a dangerous attribute name if the backend takes a client string and runs:

```java
root.get(clientSuppliedField)
```

Dynamic field selection must be whitelisted:

```java
switch (sortField) {
    case "name" -> root.get("name");
    case "price" -> root.get("price");
    default -> throw new IllegalArgumentException(
        "Unsupported field"
    );
}
```

For UPDATE/DELETE, controls must be even stricter: the application should statically decide which columns are permitted to be updated or filtered on for deletion.

### 26.2. Never Build SET Clauses from Arbitrary JSON

An endpoint allowing "bulk patch any column named by client" can violate invariants or bypass authorization. Create well-defined use cases instead, such as `deactivateExpired`, `markTokensUsed`, or `expireSessions`.

## 27. Null Semantics and Time Conditions

SQL uses three-valued logic: true, false, unknown. On nullable columns:

```java
cb.lessThan(
    root.<Instant>get("discontinuedAt"),
    cutoff
)
```

rows with `discontinuedAt = NULL` normally do not satisfy the condition.

If you also want to delete records whose expiration timestamp is null, express it explicitly:

```java
Predicate expired = cb.lessThan(
    root.<Instant>get("expiresAt"),
    cutoff
);

Predicate missingExpiry = cb.isNull(
    root.get("expiresAt")
);

delete.where(cb.or(expired, missingExpiry));
```

However, deleting tokens without an expiration date might be a business bug. Never add `isNull` merely to match more rows; establish the meaning of NULL first.

### 27.1. Use Instant and a Consistent Clock

Within a bulk job, passing the same `Instant now`/`cutoff` into the query evaluates all rows against a single consistent timestamp.

Calling `Instant.now()` repeatedly at multiple steps can create slightly shifted boundaries. For critical expiration/retention rules, obtain timestamps from a `Clock` or an explicit system-time policy.

## 28. Soft Delete, Tenant Filters, and Visibility Policies

An entity may be soft-deleted via a `deletedAt` column:

```java
@Column(name = "deleted_at")
private Instant deletedAt;
```

A soft delete using `CriteriaUpdate`:

```java
CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

update.set(p.<Instant>get("deletedAt"), now);

update.where(
    cb.equal(p.get("tenantId"), tenantId),
    cb.isNull(p.get("deletedAt"))
);
```

This is a bulk UPDATE. Because per-row entity callbacks do not run, if `updatedAt` or version bumps are also required, specify them explicitly.

### 28.1. Hibernate `@SoftDelete` Does Not Replace Mutation Design

Hibernate provides built-in soft-delete mechanisms in supporting versions, alongside older custom SQL/annotation approaches.

Do not assume a `CriteriaDelete` always honors soft-delete logic identically to `EntityManager.remove()`. Verify the version, mapping, actual SQL, and test the bulk path.

If the requirement is "never hard-delete an Order", enforce it at the service layer, permissions, and database strategy rather than relying solely on entity annotations.

### 28.2. Tenant Filters Are No Reason to Omit the Tenant Predicate

Multi-tenancy and Hibernate filters depend on mapping style, session configuration, and version. Never assume every filter applies automatically to every bulk DML statement just like SELECTs.

For sensitive mutations, either include the tenant/owner scope explicitly in the predicate or rely on verified database RLS, paired with integration tests covering the exact `CriteriaUpdate`/`CriteriaDelete` path.

## 29. CriteriaDelete and Foreign Keys

Suppose `OrderLine` references `PurchaseOrder`.

If you execute:

```java
CriteriaDelete<PurchaseOrder> delete =
    cb.createCriteriaDelete(PurchaseOrder.class);

Root<PurchaseOrder> o =
    delete.from(PurchaseOrder.class);

delete.where(cb.equal(o.get("status"), "DRAFT"));

em.createQuery(delete).executeUpdate();
```

the database can reject it because child rows in `order_lines` still reference those orders.

### 29.1. When Should Children Be Deleted First?

If the domain genuinely permits physically deleting draft orders and their lines, you can design a workflow deleting children first and then parents via SQL/bulk Criteria. Still:

- Ensure both execute in the same transaction.
- Deleting children first must not accidentally delete shared data.
- Per-entity callbacks will not run, so handle audits/events separately.
- Child selection conditions must match the exact set of orders being deleted.
- Guard against concurrent child inserts with appropriate locking.

### 29.2. When Is Database `ON DELETE CASCADE` Appropriate?

If children strictly belong to the parent lifecycle and the schema has an `ON DELETE CASCADE` FK, the database cleans up children automatically when the parent is deleted. Note that this triggers neither Java callbacks nor domain lifecycle events for the children.

If per-child domain logic must run, use `em.remove(root)` per mapping or an explicitly modeled workflow.

### 29.3. Never Add Cascade Just to Silence SQL Errors

Deletion rules must follow ownership and retention policies. A product referenced by many order lines should not be hard-deleted with `CriteriaDelete` merely because it was discontinued.

## 30. Limitations with Inheritance and Multiple Tables

With `@Inheritance(strategy = JOINED)`, a single logical entity spans multiple tables.

Bulk mutations over an inheritance hierarchy do not necessarily map to one physical SQL statement. Hibernate may employ multi-table mutation strategies (such as temporary tables or dialect/version-specific approaches) to satisfy the mapping.

Consequences:

- `executeUpdate()` does not necessarily equal the total physical rows modified/deleted across all tables.
- Generated SQL can be much more complex than the HQL/Criteria source.
- Query performance depends on dialect and indexes.
- Per-row entity callbacks still do not run.

If your entities use inheritance, never conclude "`CriteriaDelete` only deletes the base table" or "it always emits a single DELETE" without inspecting mappings and generated SQL.

## 31. Large Volumes: Chunking and Transactions

`CriteriaDelete` can delete hundreds of thousands of rows in one logical query, but a single transaction can hold locks for too long, generate massive undo/WAL, and lag replication.

If business rules allow chunked cleanup:

```text
Round 1:
    SELECT a batch of IDs in deterministic order
    DELETE WHERE id IN :ids
    COMMIT

Round 2:
    SELECT the next batch of IDs
    DELETE WHERE id IN :ids
    COMMIT

...
```

Key considerations:

- **The chunk boundary is a transaction boundary**, not `flush()/clear()`.
- When each chunk commits independently, the overall job can complete partially.
- Retries must be idempotent with checkpointing/monitoring.
- Between chunks, concurrent transactions may modify data.
- If whole-set atomicity is required, committing per chunk is not equivalent to one transaction.

### 31.1. Deleting by ID List

```java
CriteriaDelete<ResetToken> delete =
    cb.createCriteriaDelete(ResetToken.class);

Root<ResetToken> token =
    delete.from(ResetToken.class);

delete.where(token.<UUID>get("id").in(ids));

int changed = em.createQuery(delete).executeUpdate();
```

Cap `ids` size within bind-parameter/dialect limits. If `ids` is empty, return 0 before building the query rather than relying on non-portable `IN ()` SQL.

### 31.2. Selecting IDs via Keyset Pagination

On large, actively changing tables, keyset pagination by ID or timestamp/ID can be more stable than offset pagination. Still, define clearly "eligible as of what point in time" and how concurrent changes are handled.

## 32. Spring Data JPA: `@Modifying` and CriteriaUpdate

Spring Data JPA commonly uses:

```java
@Modifying
@Query("""
    update Product p
    set p.active = false
    where p.discontinuedAt < :cutoff
    """)
int deactivateExpired(@Param("cutoff") Instant cutoff);
```

`@Modifying` applies primarily to repository query methods declared with DML `@Query` annotations. It is not required on custom methods that directly invoke `EntityManager.createQuery(criteriaUpdate).executeUpdate()`.

When a custom repository implementation uses `CriteriaUpdate`:

```java
@Repository
public class ProductBulkRepository {

    @PersistenceContext
    private EntityManager em;

    public int deactivateExpired(
            UUID tenantId,
            Instant cutoff,
            Instant now) {

        CriteriaBuilder cb = em.getCriteriaBuilder();

        CriteriaUpdate<Product> update =
            cb.createCriteriaUpdate(Product.class);

        Root<Product> p = update.from(Product.class);

        update.set(p.<Boolean>get("active"), false);
        update.set(p.<Instant>get("updatedAt"), now);

        update.where(
            cb.equal(p.get("tenantId"), tenantId),
            cb.lessThan(
                p.<Instant>get("discontinuedAt"),
                cutoff
            )
        );

        return em.createQuery(update).executeUpdate();
    }
}
```

The application service should open an appropriate write transaction. If the context needs refreshing, the service/repository must invoke flush/clear/refresh per the use case contract.

### 32.1. flushAutomatically and clearAutomatically

Spring Data `@Modifying` offers options:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
```

These flush the EntityManager before and clear it after the annotated query method. However, they do not make bulk DML invoke per-entity callbacks or versioning. `clearAutomatically` can also detach unrelated entities; understand pending state before enabling it.

With custom `CriteriaUpdate`, call the corresponding `EntityManager` operations explicitly.

### 32.2. Derived Delete vs. Bulk Delete Have Different Semantics

A Spring Data derived method like `deleteByStatus` may load and delete entities through the lifecycle depending on implementation and version. A repository `@Modifying @Query("delete ...")` executes bulk DML.

**Never infer semantics solely from method names.** Inspect the implementation and actual SQL.

## 33. Dynamic Criteria Queries and Portability

`CriteriaUpdate`/`CriteriaDelete` belong to the Jakarta Persistence Criteria API. Using them is generally more portable than concatenating HQL-specific syntax, provided expressions and mappings conform to the specification.

However, portability is never absolute:

- Databases differ in data types, functions, and collations.
- Hibernate provides proprietary Criteria extensions.
- Some expressions/association paths are restricted in bulk DML.
- Multi-table mutations depend on dialect.
- Timestamps, numeric arithmetic, and NULL semantics can differ.
- Hibernate-specific mappings such as custom types, filters, and soft deletes must be verified.

**A typed API does not mean the query behaves identically on every database.**

### 33.1. When to Use HQL Instead of Criteria?

When conditions are fixed and the query is short:

```java
em.createQuery("""
    update Product p
    set p.active = false
    where p.discontinuedAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

can be easier to read than many lines of Criteria.

When the query has many optional conditions, uses the static metamodel, or shares reusable predicate builders, Criteria is usually more helpful.

### 33.2. When to Use Native SQL?

- Need DB-specific `RETURNING` for modified rows.
- Need dialect-specific `UPDATE ... FROM` or `DELETE ... USING`.
- Need database-specific locks, hints, or operators.
- Need complex CTE bulk mutations or window-driven updates outside JPA Criteria.
- Need exact control over the execution plan after measurement.

Native SQL also requires explicit cache invalidation, tenant scoping, and result-mapping policies.

## 34. Auditing and Outbox with Bulk Mutations

Suppose deactivation must emit an event for each Product. If that event is emitted from `Product.deactivate()` or `@PostUpdate`, `CriteriaUpdate` will not emit it.

Viable designs include:

1. **Entity-based path**: load entities, call the domain method, write events/outbox, using batching if needed.
2. **Database-level audit**: triggers or mechanisms capturing affected rows to write audit/event records.
3. **Bulk job event**: emit a summary event like "N products for tenant X deactivated" if downstream consumers accept it.
4. **Separate ID capture**: select IDs under appropriate locking/snapshotting, execute the bulk mutation, and insert matching outbox rows inside the same transaction if correctness is rigorously designed.

### 34.1. Outbox Records Must Be Written in the Same Transaction for Atomicity

```text
BEGIN TRANSACTION
    bulk update products
    insert outbox/audit records
COMMIT
```

If the database rolls back, both the business change and outbox rows roll back together.

Never publish messages directly to a broker before commit expecting rollback to retract them. An outbox plus idempotent consumers are essential when workflows deliver messages outside the DB.

### 34.2. Do Not Assume "After-Commit Callbacks" Are Durable Delivery

If the DB commits and the process crashes before the callback sends the message, downstream systems may miss the event. A persistent outbox is far more reliable for retryable delivery.

## 35. Isolation, Locks, and Concurrent Criteria Mutations

Bulk updates running directly against the DB remain governed by transaction isolation and locking.

Example on the same Product:

```text
Transaction A:
    SELECT Product#10 version=4

Transaction B:
    CriteriaUpdate Product#10 active=false
    (does not increment version)
    COMMIT

Transaction A:
    updates managed Product#10
    may not detect B if version stayed unchanged
```

To protect invariants:

- Use an expected version predicate + version increment.
- Use database atomic predicates/state transitions.
- Or load the managed aggregate with appropriate locking.
- Define isolation levels and retries for deadlocks/serialization failures.

### 35.1. Atomic Conditional State Transitions

Example transitioning a product from ACTIVE to INACTIVE only if currently active:

```java
CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

update.set(p.<Boolean>get("active"), false);

update.where(
    cb.equal(p.get("id"), id),
    cb.isTrue(p.<Boolean>get("active"))
);

int affected = em.createQuery(update).executeUpdate();

if (affected != 1) {
    // Expected state did not match.
}
```

This validates state inside the SQL mutation itself, closing the gap between SELECT and UPDATE. If a rule spans multiple rows or aggregates, appropriate locking, isolation, or constraints are needed rather than a simple single-row predicate.

### 35.2. Avoid Unnecessarily Long Transactions

Large bulk DML can hold row locks for a long time. Measure row counts, indexes, query plans, duration, and lock waits; do not assume one `CriteriaUpdate` is always faster than batched entity updates on every database.

## 36. Testing CriteriaUpdate and CriteriaDelete Behavior

A meaningful test inspects both the database **and** the persistence context.

### 36.1. Testing That CriteriaUpdate Changes the DB

- Seed Product with active=true, version=3.
- Execute CriteriaUpdate setting active=false.
- Flush/commit the transaction.
- Open a fresh EntityManager.
- Verify the database stores active=false.

### 36.2. Testing Stale Managed State

- Load Product into context A.
- Execute CriteriaUpdate within the same context/transaction.
- Verify the getter can still return the old value.
- Call `refresh()` or `clear()` + reload.
- Verify the updated value is observed.

### 36.3. Testing That Callbacks Do Not Run

- Have `@PreUpdate` increment a test counter or update an observable field.
- Compare managed setter + flush against CriteriaUpdate.
- Verify the bulk path skips per-entity callbacks; if timestamps are required, include them in SET.

### 36.4. Testing Versions

- Managed update increments version per mapping.
- Default CriteriaUpdate does not auto-increment version.
- CriteriaUpdate with explicit version increment bumps version.
- Conditional query with stale expectedVersion returns affected=0 or handles conflict as designed.

### 36.5. Testing Deletion and FKs

- Create parent/child with FK.
- Test `em.remove(parent)` with cascade mapping.
- Test CriteriaDelete(parent) and observe constraint or DB cascade behavior.
- Verify callbacks are not called on the bulk path.

### 36.6. Testing Flush and Clear

- Modify another entity in the same context.
- Run CriteriaUpdate and then clear.
- Observe what happens to pending changes.
- Verify explicit flush before clear preserves changes as intended.

### 36.7. Testing Tenant and Soft Delete Isolation

- Seed data for two tenants.
- Run CriteriaUpdate/Delete for tenant A.
- Verify zero rows of tenant B were modified.
- Test filters/soft-delete mappings on the actual bulk path.

### 36.8. Do Not Use Auto-Rollback Test Transactions to Prove Production Commits

Some Spring integration tests wrap test methods in transactions that roll back automatically. To verify transaction boundaries, ensure tests exercise proxy invocation and real commit/rollback behavior matching runtime.

Do not turn writing this lesson into a project test run; these testing guidelines are educational material.

## 37. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating CriteriaUpdate like calling setters per entity | Domain methods and callbacks do not run | Treat CriteriaUpdate as bulk DML |
| Treating CriteriaDelete like calling `remove(entity)` | No per-entity cascade or callbacks | Use entity removal when lifecycle matters |
| Reading stale managed entities after bulk | Sees stale values | Refresh or clear + reload |
| Calling `find()` immediately without clear/refresh | Identity map returns the same object | Manage context intentionally |
| `clear()` before flushing changes to keep | Unflushed state is lost | Flush intentionally or separate transactions |
| Not incrementing version | Other transactions may miss bulk changes | Explicit version policy |
| Incrementing version without checking expectedVersion when needed | Still overwrites concurrent changes | `WHERE ID + version` |
| Expecting `@PreUpdate` to update timestamps | `updatedAt` stays unchanged | Explicitly SET timestamp or use DB audit |
| Bulk DELETE on parent with child FKs | Constraint error or unintended DB cascade | Design FKs and ownership properly |
| Missing tenant predicate | Modifies/deletes another tenant's data | Mandatory tenant scope + tests |
| Empty filters | Overly broad UPDATE/DELETE | Validate required conditions |
| Using JOIN FETCH in CriteriaDelete | No fetching in DML | Use subquery or change workflow |
| Treating affected count as list of changed IDs | Unknown which rows changed | Audit/RETURNING/explicit ID selection |
| Using L2 eviction to fix first-level cache | Managed instances stay stale | Clear/refresh |
| Adding `@Modifying` to custom Criteria methods | Wrong mechanism | Custom EntityManager Criteria + transaction |
| Holding long transactions mutating millions of rows | Lock contention, timeouts | Indexes, chunking, retry policy |
| Using bulk DML for complex domain invariants | Bypasses per-entity logic | Managed aggregate path |
| Retrying inside a broken EntityManager | Transaction/context may be corrupted | Rollback and open a fresh unit of work |

## 38. Practice Exercises

### Exercise 1 — Building CriteriaUpdate

Requirement: for tenant `tenantId`, set `active=false` on Products where `discontinuedAt < cutoff` and `active=true`.

Hint:

```java
CriteriaUpdate<Product> u =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = u.from(Product.class);

u.set(p.<Boolean>get("active"), false);
u.where(
    cb.equal(p.get("tenantId"), tenantId),
    cb.isTrue(p.<Boolean>get("active")),
    cb.lessThan(p.<Instant>get("discontinuedAt"), cutoff)
);
```

**Question:** If `tenantId` is missing from WHERE, what business bug can occur?

**Answer:** The query can deactivate products across all tenants matching the cutoff date rather than only the current tenant.

### Exercise 2 — Context After Mutation

```java
Product p = em.find(Product.class, 10L);

executeCriteriaUpdateActiveFalse(10L);

System.out.println(p.isActive());
```

**Question:** Is it guaranteed to print `false`?

**Answer:** No. The `p` object managed before the bulk operation may be stale; `CriteriaUpdate` does not automatically update fields on that Java instance.

### Exercise 3 — Choosing clear vs. refresh

You only need to re-read Product#10 after a bulk update, while the context holds an unflushed modified Order.

**Question:** Is calling `em.clear()` right away safe?

**Answer:** Probably not. Clearing detaches Order too, risking loss of pending changes. If you only need Product#10 and it is still managed and exists, consider refreshing it individually—or flush changes you want to keep before clearing at an intentional boundary.

### Exercise 4 — Version

```java
CriteriaUpdate<Product> update =
    cb.createCriteriaUpdate(Product.class);

Root<Product> p = update.from(Product.class);

update.set(p.<BigDecimal>get("price"), newPrice);

update.where(cb.equal(p.get("id"), id));
```

**Question:** Does `@Version` increment automatically?

**Answer:** Not like managed updates. If versioning must protect updates, add an explicit version increment and expected-version condition, or use the entity lifecycle path.

### Exercise 5 — Callback

An entity has `@PreUpdate` updating `updatedAt`. `CriteriaUpdate` only sets `active=false`.

**Question:** Is `updatedAt` guaranteed to change?

**Answer:** Not via JPA callbacks. If needed, the bulk query must explicitly set `updatedAt` or rely on an appropriate DB trigger/audit mechanism.

### Exercise 6 — Deleting Parent

`PurchaseOrder` has `OrderLine`s with `cascade = REMOVE`. You run `CriteriaDelete` on `PurchaseOrder`.

**Question:** Does Hibernate call `@PreRemove` on each `OrderLine`?

**Answer:** No. Bulk `CriteriaDelete` does not take the entity-removal path. DB FK/`ON DELETE` rules govern SQL deletion, and auditing needs its own mechanism.

### Exercise 7 — Choosing the Right Tool

Task A: delete 100,000 expired tokens with no mandatory per-token callbacks or audits.

Task B: cancel 500 paid orders where each requires issuing a refund and checking shipments.

**Hint:** Task A can use `CriteriaDelete` with an appropriate batching/transaction policy. Task B should use workflow/domain operations coordinating state and side effects; direct `CriteriaDelete` is usually inappropriate.

## 39. Design Checklist Before Using Bulk Criteria DML

1. **Mutation target:** Which entities are updated or deleted, and by what predicate?
2. **Mandatory scope:** Are tenant, owner, project, status, and cutoff boundaries enforced?
3. **Empty conditions:** If inputs are absent, is there any risk of updating/deleting the whole table?
4. **Row count:** Are mutation size, indexes, and lock durations acceptable?
5. **Domain logic:** Are there setters/methods that must run to uphold invariants?
6. **Version:** Do you need version bumps, expectedVersion checks, or retries?
7. **Callbacks:** Do `@PreUpdate`/`@PreRemove` contain logic that must be preserved?
8. **Auditing:** Are there Envers/listeners/outbox/triggers requiring adjustment?
9. **Cascade/FK:** For DELETE, how are child rows and shared references handled?
10. **Soft delete:** Should the mutation hard-delete or only flip a status/timestamp?
11. **Persistence context:** Are there already-loaded entities or pending changes?
12. **Flush:** Do pending managed changes need flushing before the mutation?
13. **Clear/refresh:** Will code after the mutation still access stale objects?
14. **Cache:** Are there L2/query/custom caches or external writers?
15. **Transaction:** Does the commit/rollback boundary cover the right business scope?
16. **Concurrency:** Are atomic predicates, optimistic locking, deadlocks, and isolation clear?
17. **Return data:** Is the affected count enough, or are IDs/old-new states needed?
18. **Testing:** Have you verified database state vs. managed state vs. entity lifecycle paths?
19. **Portability:** Does the query use standard JPA Criteria or Hibernate/DB extensions?
20. **Operations:** Are there logs/metrics for affected counts, duration, retries, and constraint failures?

This checklist helps decide **whether to use** `CriteriaUpdate`/`CriteriaDelete` and which safeguards must accompany them for the use case.

## 40. Takeaways

- **`CriteriaUpdate<T>` and `CriteriaDelete<T>`** are Jakarta Persistence bulk mutation APIs; they differ from `CriteriaQuery<T>` used for SELECTs.
- General sequence: get `CriteriaBuilder` → create CriteriaUpdate/Delete → `from(...)` → `set` (update only) and `where` → `executeUpdate()`.
- Bulk DML **operates directly on the database** by predicate rather than iterating and calling setters/remove on individual managed entities.
- **The Persistence Context can become stale** after bulk DML: previously loaded Java objects do not automatically update fields or transition to removed state.
- `find()` in the same context normally returns the already-managed entity and does not guarantee loading fresh state.
- When pending changes must be persisted, use **`flush()` before bulk DML** for ordering/synchronization; flush does not commit.
- If stale managed state must not be reused, use **`clear()` and reload**, or `refresh()` surviving entities.
- **Clear can discard unflushed pending changes**; it affects the entire context, not only entities touched by the bulk query.
- **`@Version` is not automatically checked/incremented** in bulk `CriteriaUpdate` like managed updates. Use explicit version increments/expectedVersion or the entity path when needed.
- **Lifecycle callbacks** like `@PreUpdate` and `@PreRemove` do not execute per entity for `CriteriaUpdate`/`CriteriaDelete`.
- **Cascade REMOVE/orphanRemoval** does not run automatically like `EntityManager.remove(root)` during bulk deletes; FKs and DB `ON DELETE CASCADE` still apply independently.
- `executeUpdate()` returns an affected count, not modified entities/IDs; with multi-table inheritance, physical SQL row counts may differ.
- Criteria bulk mutations have **one target root** and join restrictions; use subqueries when related-entity conditions are needed, subject to grammar/provider support.
- **Transaction boundaries** remain mandatory; `executeUpdate` is not commit. Concurrent updates need appropriate locking, conditional predicates, or versioning.
- **`@Modifying`** in Spring Data applies to repository DML query methods; custom `CriteriaUpdate` via `EntityManager` does not require it.
- The Criteria API helps build dynamic predicates and leverage the static metamodel, yet **does not automatically enforce authorization, tenant scope, auditing, or domain invariants**.
- Choose Criteria DML for straightforward set-based SQL transformations; choose the managed-entity path when per-entity lifecycle, callbacks, cascades, or domain logic are required.

**Conclusion:** `CriteriaUpdate` and `CriteriaDelete` are highly useful when performing dynamic updates or deletes across many records without loading every entity. However, they follow the **bulk DML path**, not an alternate syntax for dirty checking or `remove(entity)`. A sound implementation explicitly manages persistence context synchronization via flush, refresh, clear, or fresh contexts; addresses optimistic versioning, callbacks, cascades, and auditing by policy; and keeps mutations within proper transactions and authorized data boundaries. Understanding those distinctions lets the Criteria API make dynamic mutations easier to maintain while avoiding stale-state bugs and unintended side effects.
