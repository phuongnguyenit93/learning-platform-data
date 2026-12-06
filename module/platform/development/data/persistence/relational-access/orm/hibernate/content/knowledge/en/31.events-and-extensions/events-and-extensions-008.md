# Limits of Callbacks When Using Bulk Queries or SQL Outside the ORM

## 1. The Problem: Why Did the UPDATE Succeed Yet the Callback Never Ran?

In applications using Hibernate ORM, developers often leverage **entity lifecycle callbacks** to automatically populate update timestamps, validate certain attributes, or perform secondary processing when an entity changes:

~~~java
@PreUpdate
public void beforeUpdate() {
    updatedAt = Instant.now();
}
~~~

If a service loads an entity as a **managed object**, modifies a field, and flushes, Hibernate can invoke this callback before executing the corresponding UPDATE:

~~~java
@Transactional
public void rename(Long id, String newName) {
    Product product = entityManager.find(Product.class, id);
    product.rename(newName);
    // When flushing an actual UPDATE, @PreUpdate may be invoked.
}
~~~

However, when switching to a bulk statement for performance optimization:

~~~java
@Transactional
public int archiveAllOlderThan(Instant cutoff) {
    return entityManager.createQuery(
        """
        update Product p
           set p.archived = true
         where p.createdAt < :cutoff
        """
    )
    .setParameter("cutoff", cutoff)
    .executeUpdate();
}
~~~

the SQL statement can modify thousands of records **without calling `@PreUpdate`/`@PostUpdate` for each entity**. A native UPDATE, JDBC UPDATE, or SQL executed by another application also does not automatically trigger Hibernate entity callbacks.

Practical consequences can include:

- `updatedAt` is not populated by the callback.
- Audit logs relying on `@PreUpdate`/`@PostUpdate` are missing.
- Domain validation placed inside listeners does not run.
- `@Version` may not increment according to entity-level update rules.
- Already loaded managed objects may continue holding stale values.
- Caches/query results or outgoing events may diverge from the database.
- A bulk DELETE statement may bypass `@PreRemove` and entity-graph cascade rules.

**Foundational conclusion:** lifecycle callbacks belong to the **entity lifecycle managed by the persistence provider**, not database triggers. They do not monitor every change on the underlying tables.

This lesson belongs to the **Events and Extensions** chapter of the *Data Persistence Relational Access ORM Hibernate* module. The goal is identifying **the exact boundary of callbacks**, recognizing different kinds of bulk operations, and choosing how to guarantee correctness when using HQL/JPQL bulk DML, native SQL, JDBC, stored procedures, or external systems.

### 1.1. What Will You Be Able to Do After This Lesson?

1. Describe when JPA lifecycle callbacks and entity listeners are invoked.
2. Distinguish bulk SELECT/streaming from **bulk UPDATE/DELETE/INSERT**.
3. Understand why HQL `MutationQuery`, JPQL bulk DML, and native SQL do not execute per-entity callbacks.
4. Grasp the differences among JPA lifecycle callbacks, Hibernate event listeners, interceptors, and database triggers.
5. Recognize impacts on `@Version`, validation, auditing, cascades, orphan removal, persistence contexts, and caches.
6. Use Spring Data JPA `@Modifying`, `deleteAllInBatch`, and derived deletes purposefully.
7. Choose among entity-by-entity updates, set-based SQL, database triggers, transactional outbox, CDC, or database-level auditing.
8. Design integration tests proving callbacks run or are bypassed across actual data write paths.

## 2. Four Distinct "Event" Mechanisms

Not everything bearing the word *event*, *callback*, or *listener* originates from the same place or has the same coverage.

| Mechanism | Triggered By | Typically Used For | Monitors External SQL? |
|---|---|---|---|
| JPA entity lifecycle callbacks | Lifecycle of a managed entity in the JPA provider | Populating fields, lightweight checks, handling around persist/update/remove/load | **No** |
| Hibernate entity event listeners | Corresponding event/action in Hibernate Session event system | Extending Hibernate entity processing, audit integration | **No** for SQL from other apps |
| Hibernate SQL/statement interception | SQL prepared/executed by Hibernate per specific extension | Logging, instrumentation, SQL inspection | Not for standalone JDBC/SQL outside Hibernate |
| Database trigger | Real INSERT/UPDATE/DELETE on a table per database rules | Enforcing invariants, writing DB-level audits | **Yes**, if writes touch that table/trigger |

An additional mechanism is **Spring application/domain events**. They are published by application code and are not automatically triggered when another actor runs SQL. An event handler can listen to after-commit events, yet that is Spring-layer transaction event integration, **not** an entity callback or database trigger.

### 2.1. Remember Three Boundaries

~~~text
         Java managed entity lifecycle
  persist / dirty check / remove / load
                   |
                   v
        JPA callbacks / Hibernate
          per-entity event listeners
                   |
                   v
        Hibernate-generated JDBC SQL
                   |
                   v
                 Database
                   ^
                   |
       JDBC / native SQL / ETL / job
                   |
                   v
      Database trigger (if installed)
~~~

When SQL goes straight to the database via a path that does not execute entity-level operations, it may still fire **database triggers**, yet will not automatically execute Java `@PreUpdate`, `@PreRemove`, or Hibernate entity event listeners per row.

## 3. An Entity Model to Observe Callbacks

Suppose a product management app, where a `Product` has:
- `name` and `price`;
- `archived` marking discontinuation;
- `createdAt`/`updatedAt`;
- `version` for optimistic locking.

Example SQL schema on a database supporting the corresponding types/syntax:

~~~sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    price DECIMAL(18,2) NOT NULL,
    archived BOOLEAN NOT NULL,
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT ck_price_nonnegative CHECK (price >= 0)
);
~~~

### 3.1. Entity Using `@EntityListeners`

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "products")
@EntityListeners(ProductLifecycleListener.class)
public class Product {

    @Id
    private Long id;

    @Column(nullable = false, length = 150)
    private String name;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean archived;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Version
    private long version;

    protected Product() {}

    public Product(Long id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
        this.archived = false;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public boolean isArchived() { return archived; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
    public long getVersion() { return version; }

    public void rename(String nextName) {
        if (nextName == null || nextName.isBlank()) {
            throw new IllegalArgumentException("Name required");
        }
        this.name = nextName;
    }

    public void changePrice(BigDecimal nextPrice) {
        if (nextPrice == null || nextPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        this.price = nextPrice;
    }

    public void archive() {
        this.archived = true;
    }

    void markCreated(Instant now) {
        createdAt = now;
        updatedAt = now;
    }

    void markUpdated(Instant now) {
        updatedAt = now;
    }
}
~~~

This is a minimal example illustrating the entity lifecycle. A real application may need an ID generator, appropriate validation/constructors, and schema migrations.

### 3.2. Listener Performing Only Lifecycle-Safe Operations

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.time.Instant;

public class ProductLifecycleListener {

    @PrePersist
    public void beforePersist(Product product) {
        product.markCreated(Instant.now());
    }

    @PreUpdate
    public void beforeUpdate(Product product) {
        product.markUpdated(Instant.now());
    }

    @PreRemove
    public void beforeRemove(Product product) {
        // Hook illustration only; do not send email/HTTP here.
        // Do not use as mandatory audit for every SQL DELETE.
    }

    @PostLoad
    public void afterLoad(Product product) {
        // E.g., initialize @Transient state if genuinely needed.
        // Avoid calling DB/API inside listener.
    }

    @PostUpdate
    public void afterUpdate(Product product) {
        // Does not mean the transaction committed!
    }
}
~~~

Callbacks in the example are **not a reliable financial auditing mechanism**. `Instant.now()` from the JVM also differs from database server time; if strict time consistency is required, design explicit time sources and auditing.

### 3.3. Callbacks Placed Directly on the Entity

Aside from a listener class, callbacks can be methods on the entity:

~~~java
@Entity
public class SimpleProduct {

    @Id
    private Long id;

    private Instant updatedAt;

    @PreUpdate
    void updateTimestamp() {
        updatedAt = Instant.now();
    }
}
~~~

Its activation scope is **no broader** just because the callback lives directly on the entity. It remains a JPA entity lifecycle callback; bulk DML/native SQL do not pass through per-row entity callbacks.

### 3.4. JPA Callbacks to Recognize

| Annotation | When Relevant to the Entity Lifecycle |
|---|---|
| `@PrePersist` | Before the provider's persist operation on the entity |
| `@PostPersist` | After the entity insert action per lifecycle semantics |
| `@PreUpdate` | Before the provider updates a managed entity's row |
| `@PostUpdate` | After the entity update action per lifecycle semantics |
| `@PreRemove` | Before the provider's remove operation on the entity |
| `@PostRemove` | After the entity removal action per lifecycle semantics |
| `@PostLoad` | After entity state is loaded from the DB or refreshed per provider rules |

**Detailed timing** of post-callbacks relative to flush and transaction commit is not "after commit." Post-DML callbacks can be called **before the transaction commits**; if the transaction rolls back, they must not be interpreted as successful commit events.

### 3.5. Limits on Processing Inside Callbacks

In the spirit of portable JPA lifecycle callbacks, you should:
- Keep callbacks simple and local, such as updating scalar fields or lightweight checks.
- Avoid calling `EntityManager`, running queries, mutating relationship graphs, manipulating other entities, or talking to external systems inside callbacks.
- Avoid relying on transaction callbacks to send HTTP emails/call payment APIs while the transaction can still roll back.
- Avoid treating listeners arbitrarily as "Spring services" when listener instantiation/injection is managed differently by provider and framework.
- Avoid recursion where a listener indirectly triggers additional entity operations.

Exact restrictions depend on the Jakarta Persistence specification, listener type, and provider; for cross-entity business workflows, use **application services inside transactions**, not lifecycle hooks.

## 4. Entity-by-Entity UPDATE: The Path Where `@PreUpdate` Normally Takes Effect

### 4.1. Processing Flow

~~~java
@Transactional
public void rename(Long productId, String nextName) {
    Product product = entityManager.find(
        Product.class, productId
    );

    if (product == null) {
        throw new IllegalArgumentException("Product missing");
    }

    product.rename(nextName);
    // Hibernate checks dirty state and flushes when appropriate.
}
~~~

At flush:
1. Hibernate sees the managed `Product` has a change requiring an UPDATE.
2. Lifecycle update callbacks are invoked per provider semantics.
3. The listener sets `updatedAt`.
4. Hibernate generates UPDATE for the entity (possibly including a version predicate).
5. SQL is sent via JDBC.
6. The transaction continues and commits/rolls back at the boundary.

Conceptual diagram:

~~~text
EntityManager.find(Product, 42)
               |
               v
  Managed Product#42 (L1)
               |
       product.rename(...)
               |
               v
       Flush / dirty checking
               |
               v
        @PreUpdate(Product)
               |
               v
    UPDATE products ... WHERE id=42
               |
               v
        @PostUpdate(Product)
               |
               v
      COMMIT or ROLLBACK later
~~~

### 4.2. Not Every Setter Leads to `@PreUpdate`

~~~java
@Transactional
public void noActualChange(Long id) {
    Product product = entityManager.find(Product.class, id);
    product.rename(product.getName());
}
~~~

If Hibernate determines no persistent change requires an UPDATE, there may be no SQL UPDATE and no `@PreUpdate`.

Likewise, `@PreUpdate` is not a timer/periodic callback; it does not run automatically when an entity is merely read.

Depending on provider and mapping, behavior with embeddables, collections, dirty checking, and update timing can vary. When correctness depends on changing a timestamp even when *no UPDATE occurred*, design an explicit business operation instead of assuming `@PreUpdate` always fires.

### 4.3. `flush()` Does Not Mean Commit

~~~java
@Transactional
public void updateThenFail(Long id) {
    Product product = entityManager.find(Product.class, id);
    product.rename("Changed");

    entityManager.flush();

    throw new IllegalStateException("rollback demonstration");
}
~~~

Callbacks and SQL UPDATE may already have executed at `flush()`. Yet the Spring transaction subsequently rolls back: no successful commit occurred.

If `@PostUpdate` sent an email or published a message to an external system, that email/message **does not automatically roll back** with the DB transaction. This is why mandatory audits/events should use transactionally coordinated designs (like an outbox), never attaching non-rollbackable side effects to post-entity callbacks.

## 5. Entity-by-Entity DELETE: `@PreRemove` and Cascades

### 5.1. Removing a Managed Entity

~~~java
@Transactional
public void deleteOne(Long id) {
    Product product = entityManager.find(Product.class, id);

    if (product != null) {
        entityManager.remove(product);
    }
}
~~~

In the entity removal lifecycle, `@PreRemove`/`@PostRemove` get an opportunity to execute per JPA provider rules. If the mapping includes cascade REMOVE/`orphanRemoval`, Hibernate can execute additional entity-level operations with corresponding semantics.

### 5.2. Removing Multiple Entities in a Loop

~~~java
@Transactional
public int deleteSelected(List<Long> ids) {
    int removed = 0;

    for (Long id : ids) {
        Product product = entityManager.find(Product.class, id);
        if (product != null) {
            entityManager.remove(product);
            removed++;
        }
    }

    return removed;
}
~~~

This is still multiple **entity removal operations**, not a bulk DELETE. It can trigger per-entity callbacks and cascade mappings, at the trade-off of:
- Multiple entity loads.
- Persistence context holding many objects.
- Potentially large number of SQL actions.
- Needing batched flush/clear if the set is very large and domain semantics allow.
- Requiring careful transaction and memory design.

Do not equate "processing multiple entities in a loop" with "bulk SQL mutation" when discussing callbacks.

## 6. Does Bulk SELECT Bypass Callbacks?

The phrase "bulk queries" easily causes confusion. Distinguish **loading many entities for reading** from **DML modifying many rows directly in the database**.

### 6.1. SELECT Returning Managed Entities

~~~java
List<Product> products = entityManager.createQuery(
    "select p from Product p where p.archived = false",
    Product.class
).getResultList();
~~~

If Hibernate actually loads entity state from the DB into the context, `@PostLoad` callbacks can be invoked for loaded entities per JPA semantics.

However:
- If an entity is **already managed in L1**, Hibernate can return the existing instance without reloading or invoking `@PostLoad` again.
- If the result returns a DTO/scalar, there is no `Product` entity lifecycle load for each DTO row.
- `@PreUpdate` does not run merely because a SELECT executed.
- Query cache/L2 cache and fetch plans can affect actual loads; do not use `@PostLoad` as a counter of SQL rows.
- Large bulk reads may use streaming/scrolling and require managing persistence context and resource lifecycles.

### 6.2. DTO Projections Do Not Create `Product` Entities for Callbacks

~~~java
public record ProductCard(
    Long id,
    String name,
    BigDecimal price
) {}
~~~

~~~java
List<ProductCard> cards = entityManager.createQuery(
    """
    select new com.example.catalog.ProductCard(
        p.id, p.name, p.price
    )
    from Product p
    where p.archived = false
    """,
    ProductCard.class
).getResultList();
~~~

The result is a DTO, not a managed `Product`. Do not expect `@PostLoad(Product)` to run for each `ProductCard` when the query projects only scalar fields.

### 6.3. Stream, Scroll, and Pagination When Reading Entities

~~~java
try (Stream<Product> stream = entityManager.createQuery(
        "select p from Product p order by p.id",
        Product.class
    ).getResultStream()) {

    stream.forEach(product -> {
        // Work with the managed entity once loaded.
        // Not a bulk DML mutation.
    });
}
~~~

Streams must be used inside an appropriate transaction/`Session` and closed when required by the query provider. They can produce `@PostLoad` for actually loaded entities; that does not guarantee one callback per SQL row or per object traversal.

**Conclusion:** bulk SELECT is about reading; "callbacks do not run in bulk operations" normally targets **bulk DML** and SQL outside the entity lifecycle, rather than claiming every multi-row SELECT skips `@PostLoad`.

## 7. JPQL Bulk UPDATE: Set-Based, Not Per-Entity

### 7.1. Two Code Snippets with the Same Goal Yet Different Semantics

**Entity lifecycle path:**

~~~java
@Transactional
public int archiveUsingEntities(Instant cutoff) {
    List<Product> products = entityManager.createQuery(
        """
        select p from Product p
        where p.createdAt < :cutoff
          and p.archived = false
        """,
        Product.class
    )
    .setParameter("cutoff", cutoff)
    .getResultList();

    for (Product product : products) {
        product.archive();
    }

    // May invoke @PreUpdate when flushing each updated entity.
    return products.size();
}
~~~

**Bulk JPQL path:**

~~~java
@Transactional
public int archiveUsingBulkJpql(Instant cutoff) {
    return entityManager.createQuery(
        """
        update Product p
           set p.archived = true
         where p.createdAt < :cutoff
           and p.archived = false
        """
    )
    .setParameter("cutoff", cutoff)
    .executeUpdate();
}
~~~

Both can lead to the same `archived=true` values on matching rows, yet **are not equivalent** regarding lifecycle:

| Aspect | Load Entities + Mutate | JPQL Bulk UPDATE |
|---|---|---|
| Managed `Product` object per row | Yes | Not required, typically no |
| `@PreUpdate`/`@PostUpdate` per `Product` | Can run if entity actually updates | **No** |
| Entity-level dirty checking | Yes | Bypassed |
| Cascades and domain methods | Per entity/mapping operations | Not run automatically per entity |
| `@Version` optimistic check per managed entity | Yes, per mapping | Not automatically equivalent |
| `updatedAt` updated by listener | Possible | Not automatic |
| Updates already-managed L1 objects | Yes, on modified objects | Not synchronized automatically |
| Number of SQL UPDATEs | Potentially many, sometimes JDBC-batched | Set-based mutation translated by Hibernate |
| Large datasets | Costs memory/entity loads | Typically reduces entity materialization |

**Why?** Bulk JPQL directly expresses a set-based row transformation by predicate, rather than instructing "fetch every `Product` and call a method on it."

### 7.2. Callbacks Do Not Run Even Though JPQL Uses Entity Names

~~~sql
update Product p set p.archived = true
where p.createdAt < :cutoff
~~~

Having entity name `Product` and path `p.archived` means the provider uses entity metadata to translate the query. It **does not** turn the UPDATE into a sequence of `entityManager.find(Product, id)` and `product.archive()` calls.

Do not assume "raw SQL has no listeners, while JPQL always has listeners." **Bulk JPQL/HQL DML also bypasses per-entity callbacks.**

### 7.3. Manually Updating Columns Normally Filled by Callbacks

If business rules require `updatedAt` to be current right after a bulk UPDATE, put that rule directly in the DML:

~~~java
@Transactional
public int archiveUsingBulkJpql(Instant cutoff, Instant now) {
    return entityManager.createQuery(
        """
        update Product p
           set p.archived = true,
               p.updatedAt = :now
         where p.createdAt < :cutoff
           and p.archived = false
        """
    )
    .setParameter("now", now)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
}
~~~

In a multi-node system, `now` from the JVM can skew from the DB clock. If strict timestamp consistency is needed, consider controlled provider/database functions or DB defaults/triggers. Do not assume every JPQL function has identical SQL translation.

### 7.4. `@Version` in Bulk UPDATE Does Not Auto-Increment Like Entity-Level Updates

Suppose `Product` has `@Version private long version`. When Hibernate dirty-checks an entity and writes an UPDATE, optimistic locking normally checks the current version and increments it.

Conversely, bulk JPQL UPDATE **does not automatically increment version/timestamp fields by default**. If an application runs a bulk update without updating version, a managed `Product` in another transaction can still hold the old version and optimistic checks may fail to catch external changes.

You can design explicit bulk DML:

~~~java
int affected = entityManager.createQuery(
    """
    update Product p
       set p.archived = true,
           p.updatedAt = :now,
           p.version = p.version + 1
     where p.archived = false
    """
)
.setParameter("now", Instant.now())
.executeUpdate();
~~~

This example applies to **numeric versions**. Do not apply it mechanically to timestamp versions/UUIDs/custom version types. Hibernate HQL also has an `update versioned` extension for certain cases, though it is not portable JPQL and has version-type limits; check the guide for your exact version before using.

**Important:** incrementing version on every row in bulk DML does not mean an expected version was checked per entity. When optimistic conflict detection against client-read data is needed, add a version predicate per business contract and check affected-row counts; bulk updates across many IDs/versions need a dedicated strategy.

### 7.5. Update Count Is Not Callback Count

`executeUpdate()` returns a number representing affected entities/rows per provider semantics. With inheritance mappings, one logical bulk mutation can generate multiple SQL statements across tables. Do not assume this count always equals SQL statement count or callback count.

Even if `executeUpdate()` returns 15,000, **it does not mean `@PreUpdate` was called 15,000 times**.

## 8. JPQL/HQL Bulk DELETE: No `@PreRemove` Per Row

### 8.1. Deleting via `EntityManager`

~~~java
@Transactional
public void deleteManaged(Long id) {
    Product product = entityManager.find(Product.class, id);
    if (product != null) {
        entityManager.remove(product);
    }
}
~~~

The entity removal lifecycle runs through the provider. `@PreRemove` gets to run, along with mapped relationships/cascades.

### 8.2. Deleting via Bulk Query

~~~java
@Transactional
public int deleteArchivedBefore(Instant cutoff) {
    return entityManager.createQuery(
        """
        delete from Product p
        where p.archived = true
          and p.updatedAt < :cutoff
        """
    )
    .setParameter("cutoff", cutoff)
    .executeUpdate();
}
~~~

Here Hibernate sends a set-based DELETE per mapping/dialect, **without loading each `Product`** and without invoking `@PreRemove`/`@PostRemove` for each `Product`.

Consequences:

- Cleanup logic placed only inside `@PreRemove` is skipped.
- `CascadeType.REMOVE` and `orphanRemoval` across the entity graph are not executed like `remove(entity)`.
- Database foreign key constraints still apply; DELETE can fail if child rows remain.
- DB-level `ON DELETE CASCADE`, if configured, **can** delete child rows, yet will not invoke JPA `@PreRemove` for each child.
- Bulk DELETE can make managed `Product`/associations already loaded in L1 stale.

### 8.3. Domain Cleanup and DB Cascades Are Different Mechanisms

~~~text
EM.remove(parent)
  -> Hibernate entity lifecycle
  -> @PreRemove(parent)
  -> cascade REMOVE via mapping (if configured)
  -> callbacks on managed children being removed
  -> SQL DELETE(s)

Bulk DELETE parent
  -> SQL DELETE per query
  -> DB FK / ON DELETE CASCADE if configured
  -> NO per-entity Java callbacks for deleted rows
~~~

If cleanup touches files on object storage, search indexes, payment holds, or event notifications, **do not** rely on `@PreRemove` as the sole mechanism when bulk SQL paths exist.

### 8.4. Soft Delete Must Be Designed for All Deletion Paths

An entity may have soft-delete behavior via custom SQL, Hibernate annotations, or domain methods instead of physical DELETE. However, a native:

~~~sql
DELETE FROM products WHERE id = ?;
~~~

can still physically delete the row if the DB permits it. An HQL bulk DELETE also has its own version-dependent handling and must not be assumed to go through custom per-entity soft-delete callbacks.

If "never physically delete" is a critical invariant, you need to:
- Restrict database privileges.
- Centralize write APIs.
- Add appropriate DB triggers/constraints or policies.
- Audit all bulk/native SQL routes.
- Test the deletion path specifically on your active Hibernate version.

Do not rely solely on an entity listener to protect an invariant that external SQL can break.

## 9. HQL `MutationQuery` and Hibernate-Specific Bulk Mutations

### 9.1. Syntax via Hibernate `Session`

Hibernate ORM 6.x has `MutationQuery` for HQL mutations:

~~~java
import jakarta.persistence.EntityManager;
import org.hibernate.Session;
import org.hibernate.query.MutationQuery;

@Transactional
public int archiveViaHibernate(Instant cutoff) {
    Session session = entityManager.unwrap(Session.class);

    MutationQuery query = session.createMutationQuery(
        """
        update Product p
           set p.archived = true,
               p.updatedAt = :now
         where p.createdAt < :cutoff
        """
    );

    return query
        .setParameter("now", Instant.now())
        .setParameter("cutoff", cutoff)
        .executeUpdate();
}
~~~

`MutationQuery` makes clear this is DML; **it does not turn bulk HQL into an entity-by-entity mutation**. There is no `@PreUpdate`/`@PostUpdate` per affected `Product`.

### 9.2. HQL Bulk INSERT Also Bypasses `@PrePersist` Per Row

Depending on Hibernate version and query shape, HQL can support `insert ... select ...` or advanced mutation forms.

Conceptual example:

~~~sql
insert into ArchivedProduct (id, name, archivedAt)
select p.id, p.name, :now
from Product p
where p.archived = true
~~~

This is an HQL bulk INSERT per mapping (assuming an `ArchivedProduct` entity with compatible fields and identifier). Rows inserted via set-based INSERT **are not equivalent** to instantiating each `ArchivedProduct` and calling `entityManager.persist(entity)`; `@PrePersist` is not invoked per row.

If `ArchivedProduct` has required fields normally populated in callbacks, the INSERT must supply them or DB defaults/triggers must guarantee them.

### 9.3. Multi-Table Entity Inheritance and Mutations

Hibernate may use specialized execution strategies for bulk mutations on multi-table/inheritance mappings. One HQL mutation can produce more than one SQL statement or use temporary tables/CTEs depending on dialect/provider.

That **does not** magically trigger per-entity callbacks. It simply reflects the provider translating a logical mutation into schema-compatible SQL.

When checking results, focus on:
- Business-affected rows/entity instances.
- Constraints and versions.
- Stale persistence context/caches.
- Whether callbacks ran.
- SQL generation per Hibernate version/dialect.

### 9.4. Quick Recognition Rule

If code writes:

~~~java
session.createMutationQuery("delete from Product ...").executeUpdate();
~~~

ask yourself: **was any managed `Product` loaded and passed individually to `remove()`?** Usually the answer is no. Therefore, do not expect `@PreRemove` to run for rows deleted by the query.

## 10. Native SQL, JDBC, and SQL Executed Outside the Application

### 10.1. Native UPDATE via `EntityManager`

~~~java
@Transactional
public int nativeArchive(Instant cutoff, Instant now) {
    return entityManager.createNativeQuery(
        """
        UPDATE products
           SET archived = true,
               updated_at = :now,
               version = version + 1
         WHERE created_at < :cutoff
           AND archived = false
        """
    )
    .setParameter("now", now)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
}
~~~

This is **native SQL** (actual table/column names), not HQL/JPQL. It executes through Hibernate `EntityManager`, yet creates no update lifecycle for individual `Product` objects, so it does not call `@PreUpdate` per row.

A good detail in this example is that updating `updated_at` and `version` is **expressed explicitly in SQL**, rather than relying on a callback that will not run.

### 10.2. Plain JDBC/`JdbcTemplate`

~~~java
int count = jdbcTemplate.update(
    """
    UPDATE products
       SET price = ?,
           updated_at = ?,
           version = version + 1
     WHERE id = ?
    """,
    nextPrice,
    Timestamp.from(now),
    id
);
~~~

Spring `JdbcTemplate` simply executes JDBC SQL; it does not load managed `Product`s and does not call Hibernate entity lifecycle callbacks. If JDBC and JPA share the right `DataSource`/transaction manager, the SQL can participate in the same transaction, yet transaction participation **does not change** callback scope.

JDBC `PreparedStatement.addBatch()/executeBatch()` also does not mean "ORM per-entity callbacks run per batch." It only batches SQL executions at the JDBC layer.

### 10.3. `Session.doWork` Does Not Trigger Entity Callbacks

~~~java
Session session = entityManager.unwrap(Session.class);

session.doWork(connection -> {
    try (PreparedStatement ps = connection.prepareStatement(
        """
        UPDATE products
           SET archived = true,
               updated_at = CURRENT_TIMESTAMP,
               version = version + 1
         WHERE id = ?
        """
    )) {
        ps.setLong(1, id);
        ps.executeUpdate();
    }
});
~~~

Even though `doWork` receives the Hibernate `Session`'s connection, the JDBC UPDATE still bypasses `Product.archive()`, dirty checking, and `@PreUpdate`. Moreover, Hibernate does not parse arbitrary `PreparedStatement`s executed by the application to update all managed `Product`s in L1.

Never call `connection.close()`, `commit()`, or `rollback()` inside the callback when the connection belongs to the transaction manager/Hibernate. Close only statements/result sets your code opened.

### 10.4. SQL Executed by Another Application

~~~sql
UPDATE products
SET archived = true,
    updated_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE created_at < TIMESTAMP '2025-01-01 00:00:00';
~~~

If the SQL comes from an ETL job, administrator, migration tool, or service B, the JVM running Hibernate in service A may **have no idea any operation occurred**.

Consequences:
- No JPA callbacks.
- No Hibernate entity event listeners.
- No Spring application events unless explicitly integrated.
- Database triggers may still run.
- L1/L2/query caches in service A can go stale.
- Any business rule residing solely in a Java listener can be bypassed.

### 10.5. Stored Procedures and Trigger Side Effects

~~~java
StoredProcedureQuery procedure =
    entityManager.createStoredProcedureQuery("archive_old_products");

procedure.registerStoredProcedureParameter(
    1, Instant.class, ParameterMode.IN
);
procedure.setParameter(1, cutoff);
procedure.execute();
~~~

A stored procedure can alter multiple tables; you cannot assume Hibernate understands every affected row/relationship. Even when invoked via `EntityManager`, it is not equivalent to `remove(entity)`/`persist(entity)` on rows touched by the procedure.

Conversely, **database triggers** on updated/deleted tables can run per DB rules because they belong to the database layer. A trigger is not JPA `@PreUpdate`. If using triggers as an auditing source of truth, design schema/transaction/security properly rather than conflating them with "Hibernate listeners."

## 11. Spring Data JPA: `@Modifying`, `deleteAllInBatch`, and Derived Deletes

### 11.1. `@Modifying` + JPQL Bulk UPDATE

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Query(
        """
        update Product p
           set p.archived = true,
               p.updatedAt = :now
         where p.createdAt < :cutoff
        """
    )
    int archiveOld(
        @Param("cutoff") Instant cutoff,
        @Param("now") Instant now
    );
}
~~~

`@Modifying` tells Spring Data JPA that `@Query` is a modifying query; it **does not tell Hibernate to load every `Product`** to execute callbacks.

- `flushAutomatically=true`: Spring Data flushes the `EntityManager` before running the query.
- `clearAutomatically=true`: Spring Data clears the `EntityManager` after the query.
- Both flags help manage L1/pending state, **without causing `@PreUpdate` to be called**.
- `clearAutomatically` detaches all managed entities in the context; be careful if callers still use the graph or have unflushed changes.
- The method requires a write transaction (e.g., `@Transactional` in the service).

### 11.2. `deleteAllInBatch` and `deleteAllByIdInBatch`

Spring Data JPA provides batch delete APIs such as:

~~~java
@Transactional
public void purge() {
    productRepository.deleteAllInBatch();
}
~~~

Batch delete methods like this use bulk deletion in the DB instead of invoking the entity remove lifecycle one by one. Spring Data JPA documentation warns that batch delete operations can:
- Ignore JPA cascade semantics unlike entity-by-entity removal.
- Not emit corresponding lifecycle callbacks.
- Leave the first-level cache and database out of sync.

Do not pick `deleteAllInBatch()` if `@PreRemove` is the sole place implementing mandatory business cleanup for every `Product`.

### 11.3. Derived Deletes Can Differ from `@Modifying` Bulk Deletes

Spring Data JPA distinguishes derived delete queries from bulk modifying queries. Illustrative intent:

~~~java
long deleteByArchivedTrue();
~~~

For certain derived delete methods, Spring Data JPA may **query for entities and then delete each entity** so lifecycle callbacks like `@PreRemove` have an opportunity to run. This differs from:

~~~java
@Modifying
@Query("delete from Product p where p.archived = true")
int deleteArchivedInBulk();
~~~

The second method represents **a bulk JPQL DELETE**, bypassing per-entity callbacks.

However, do not guess implementations solely from method names like `deleteBy...` or `deleteAll...`; check your Spring Data JPA version, repository implementation, mapping, and actual SQL. Derived deletes loading many entities can consume significant memory; at very large scales, decide between callback semantics and performance.

### 11.4. Spring Data Auditing Annotations

Spring Data JPA provides auditing annotations such as `@CreatedDate`, `@LastModifiedDate`, and auditing infrastructure; these values are typically updated via entity lifecycle listeners/callbacks.

When running a JPQL bulk UPDATE or native SQL that does not trigger per-entity lifecycle callbacks, **do not assume Spring Data auditing automatically updates `@LastModifiedDate` for every row**.

Include the timestamp in the DML, use a DB trigger/generated policy, or choose entity operations as required.

### 11.5. Do Not Confuse Issuing Bulk SQL with Flushing Managed Changes

~~~java
@Transactional
public void mixedOperation(Long id) {
    Product product = entityManager.find(Product.class, id);
    product.changePrice(new BigDecimal("99.00"));

    productRepository.archiveOld(cutoff, Instant.now());
}
~~~

Depending on `flushAutomatically`, flush mode, and query spaces, the UPDATE from `product.changePrice` may flush **before** the bulk query. At that moment `@PreUpdate` can run for **the `Product` modified via the entity lifecycle**. Yet that **does not mean the bulk query ran callbacks for every row it affected**.

This is a frequent source of confusion when a developer sees a few listener logs in a transaction mixing managed updates and bulk DML: trace back which operation actually triggered the callback.

## 12. Persistence Context Can Become Stale After Bulk DML

### 12.1. Managed Entity Holding Old Values

~~~java
@Transactional
public void demonstrateStaleState(Long id) {
    Product product = entityManager.find(Product.class, id);
    boolean before = product.isArchived();

    entityManager.createQuery(
        """
        update Product p
           set p.archived = true
         where p.id = :id
        """
    )
    .setParameter("id", id)
    .executeUpdate();

    boolean after = product.isArchived();

    // after may still equal before:
    // bulk SQL did not update fields on the managed Product.
}
~~~

Even if code calls:

~~~java
Product another = entityManager.find(Product.class, id);
~~~

Hibernate may return the same managed `product` instance from the identity map. Another `find` in the same context **does not guarantee reloading** from the DB.

### 12.2. Flush Before Bulk DML If Pending Changes Must Be Preserved

If the context has managed changes not yet written to SQL and the bulk DML depends on them, control the ordering:

~~~java
@Transactional
public void updateThenArchive(Long id, Instant cutoff) {
    Product product = entityManager.find(Product.class, id);
    product.rename("Renamed");

    entityManager.flush();  // Managed changes -> DB within transaction.

    entityManager.createQuery(
        """
        update Product p
        set p.archived = true, p.updatedAt = :now
        where p.createdAt < :cutoff
        """
    )
    .setParameter("now", Instant.now())
    .setParameter("cutoff", cutoff)
    .executeUpdate();

    // If product is still needed fresh, refresh/clear as required.
}
~~~

JPA/Hibernate have auto-flush rules per flush mode and query spaces, yet an explicit flush makes ordering clear when correctness depends on SQL state.

`flush()` may cause `@PreUpdate` to run for the `Product` modified via dirty checking in the first step; **it does not invoke callbacks for the other rows touched by the bulk statement**.

### 12.3. Refreshing an Existing Entity

~~~java
entityManager.refresh(product);

boolean refreshedArchived = product.isArchived();
~~~

`refresh` re-reads DB state for an existing managed entity per transaction visibility. Unflushed local changes on the entity can be overwritten. If the row was removed by a bulk DELETE, `refresh` can fail because the row no longer exists.

### 12.4. Clearing the Entire Persistence Context

~~~java
entityManager.flush(); // Only if pending changes must be kept.

int affected = entityManager.createQuery(
    "update Product p set p.archived = true"
).executeUpdate();

entityManager.clear();

Product reloaded =
    entityManager.find(Product.class, productId);
~~~

`clear()` detaches all managed entities in the context; older Java references do not automatically receive new field values.

Specifically:
- Calling `clear` before `flush` can lose pending entity changes.
- `clear` does not commit/roll back the transaction.
- `clear` does not automatically evict all second-level caches/query caches.
- If the caller uses multiple repositories in the same transaction, clearing from one repository can affect entities managed by another.

### 12.5. Shared Caches After SQL Outside Hibernate

A Hibernate native mutation can coordinate invalidation via query spaces/provider version, yet **external JDBC** or an admin SQL script does not automatically notify another Hibernate process's second-level cache/query cache.

Example:
- Service A caches `Product#42` with `archived=false`.
- ETL uses JDBC to set `archived=true` and commits.
- Service A opens a new Session, yet L2/query cache may still hold stale info.

Possible mitigations:
- Cache eviction/invalidation by entity/collection/query region.
- Event-driven/CDC invalidation.
- Do not cache entities with multiple external writers.
- Bound stale windows via TTL when business permits.
- Read the authoritative DB when strong consistency is required for a decision.

**Callbacks are pre/post entity-action mechanisms; cache invalidation is a read-consistency mechanism.** Do not conflate the two problems.

### 12.6. `NativeQuery` Query Spaces Do Not Turn SQL into Entity Updates

Hibernate has an API to declare query spaces related to native SQL:

~~~java
Session session = entityManager.unwrap(Session.class);

NativeQuery<?> query = session.createNativeQuery(
    """
    UPDATE products
       SET archived = true, updated_at = CURRENT_TIMESTAMP
     WHERE id = :id
    """
);

query.addSynchronizedEntityClass(Product.class);
query.setParameter("id", productId);

query.executeUpdate();
~~~

`addSynchronizedEntityClass(Product.class)` tells Hibernate which entity/table spaces are affected for auto-flush/cache coordination depending on version. However, **it does not cause `@PreUpdate` to run for `Product#id`**, does not load the entity, and does not refresh managed instances.

## 13. Validation Placed in Callbacks Can Also Be Bypassed

### 13.1. Bean Validation Integrated with the ORM Lifecycle

An entity may declare:

~~~java
@Entity
public class Subscription {

    @Id
    private Long id;

    @NotNull
    @Min(0)
    private Integer remainingCredits;

    @PreUpdate
    void checkBusinessCondition() {
        if (remainingCredits != null &&
            remainingCredits > 1_000_000) {
            throw new IllegalStateException("Credits out of range");
        }
    }
}
~~~

When the entity is saved via the JPA lifecycle, Bean Validation integration (if configured) and callbacks validate the entity per corresponding event groups/rules.

Yet SQL like:

~~~sql
UPDATE subscriptions
SET remaining_credits = -100
WHERE id = 42;
~~~

produces no entity validation event in Java. Without a database `CHECK` constraint, invalid data can be written.

### 13.2. Java-Layer Validation Is Not a Database Constraint

| Rule | Blocks External JDBC SQL? |
|---|---|
| Java constructor/domain method | No |
| `@PreUpdate` throwing an exception | No |
| Bean Validation `@Min(0)` when entity is processed by ORM | Does not automatically block standalone JDBC |
| SQL `CHECK (remaining_credits >= 0)` | Yes, if DB constraint is installed and enforced |
| SQL `NOT NULL`/`UNIQUE`/`FK` | Yes, if DB constraint exists and is active |
| DB trigger checking rules | Yes, within scope of enabled DB trigger and permissions |
| Service/API authorization | Only blocks paths going through that service |

### 13.3. Database Constraints Are the Last Line of Defense

~~~sql
ALTER TABLE subscriptions
ADD CONSTRAINT ck_nonnegative_credits
CHECK (remaining_credits >= 0);
~~~

This is illustrative DDL on a DB supporting `CHECK`; in systems with migration tools, put changes into reviewed migrations rather than running manually.

If multiple applications have write access, invariants expressible as DB constraints should be enforced in the database. Complex business rules may still require service/domain logic, yet never place all integrity solely in lifecycle callbacks assuming bulk SQL cannot break it.

### 13.4. `@PreUpdate` Is Not a Validation Hook for Every Row Change

If `@PreUpdate` is used to check business state ordering, bulk UPDATEs can bypass it. Choose:
- Entity operations when domain validation must execute per entity.
- Predicates/`CASE`/`CHECK`/triggers when set-based mutations are needed.
- A command service governing all writers if cross-system consistency is required.
- Database-level restrictions/permissions forbidding invariant-breaking write paths.

## 14. Can Hibernate Event Listeners and Interceptors Rescue Bulk Callbacks?

JPA callbacks are only one extension layer. Hibernate also has the Event System, `Interceptor`, `Integrator`, and `StatementInspector`. They are **not identical** in timing and scope.

### 14.1. Hibernate Entity Event Listeners

Hibernate has related event types:
- `PreInsertEvent` / `PreInsertEventListener`;
- `PreUpdateEvent` / `PreUpdateEventListener`;
- `PreDeleteEvent` / `PreDeleteEventListener`;
- `PostInsertEvent` / `PostUpdateEvent` / `PostDeleteEvent`;
- Load/flush/collection events per SPI.

They attach to entity actions occurring inside Hibernate `Session` event processing. If a `Product` is loaded and dirty-checked for UPDATE, entity event listeners can run.

However, a query:

~~~java
session.createMutationQuery(
    "update Product p set p.archived = true"
).executeUpdate();
~~~

is a **bulk mutation**, and does not emit a sequence of `PreUpdateEvent(Product#1)`, `PreUpdateEvent(Product#2)`, ... for each row.

Even a Hibernate event listener registered on `EventListenerRegistry` cannot automatically receive external UPDATEs from an independent JDBC client.

### 14.2. An Example Listener via Hibernate SPI

Example signature:

~~~java
import org.hibernate.event.spi.PreUpdateEvent;
import org.hibernate.event.spi.PreUpdateEventListener;

public class ProductPreUpdateListener
        implements PreUpdateEventListener {

    @Override
    public boolean onPreUpdate(PreUpdateEvent event) {
        if (!(event.getEntity() instanceof Product product)) {
            return false;
        }

        // Can read property state/metadata of the entity update.
        // Avoid calling external systems from here.
        return false; // false: do not veto update.
    }
}
~~~

Registering this listener requires an SPI/integrator/registry suited to your Hibernate version; merely defining the class above **does not auto-register** it.

The return value in `PreUpdateEventListener` has veto semantics under Hibernate's contract. Do not copy a listener from Hibernate 5 to 6/7 without checking Javadocs, as SPIs can change.

**Most importantly:** even when properly registered, the listener is a **per-entity event listener**; it does not turn one set-based SQL UPDATE into N entity UPDATE events.

### 14.3. `Interceptor.onFlushDirty` and `StatementInspector`

Hibernate `Interceptor` has hooks tied to entity lifecycle/flush such as `onFlushDirty` in corresponding versions. This mechanism sees dirty entity state managed by Hibernate, not a database change feed.

`StatementInspector` allows observing/modifying the SQL string prepared by Hibernate, e.g.:

~~~java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public class SqlTagInspector implements StatementInspector {
    @Override
    public String inspect(String sql) {
        return sql; // Minimal example, does not transform SQL.
    }
}
~~~

`StatementInspector` can be invoked with Hibernate-generated SQL, including bulk HQL mutation SQL along the standard Hibernate path, yet:
- Does not know the full row values actually modified.
- Does not receive per-entity callbacks.
- Does not see standalone JDBC SQL sent by other processes.
- Is not ideal for emitting commit-dependent audit events.
- Has no universal contract covering direct JDBC inside `doWork`.

**SQL interception differs from entity lifecycle interception.** A SQL inspector callback can see one aggregate UPDATE statement without automatically knowing the 10,000 affected `Product` IDs.

### 14.4. Hibernate Envers

Hibernate Envers is an auditing/versioning module using Hibernate integration with entity operations/events. It can record audit revisions for Hibernate-managed entity mutations along the appropriate event path.

However, **bulk HQL/JPQL DML, native SQL, and external JDBC do not automatically create Envers audit revisions per entity**. If a system relies on Envers as its audit source of truth, it must:
- Restrict direct/bulk writes to audited tables;
- Or integrate a dedicated audit path for writes outside the entity lifecycle;
- Or design database/CDC auditing covering all writers.

Do not assume the Envers audit table is complete merely because `@Audited` sits on the entity while the system also runs direct UPDATE scripts.

### 14.5. `@UpdateTimestamp` and Annotation-Generated Values

Hibernate provides annotations like `@CreationTimestamp`/`@UpdateTimestamp` and generated-value mechanisms per version. They apply to Hibernate-managed entity persistence/update paths.

When native SQL/JDBC/bulk mutations bypass per-entity generation logic, do not assume fields managed by those annotations are updated. If the DB has defaults/triggers/computed columns, **DB behavior** may supply values — which is a separate mechanism requiring its own tests.

### 14.6. Domain Events vs. Hibernate Events

An application service may publish:

~~~java
applicationEventPublisher.publishEvent(
    new ProductArchived(productId)
);
~~~

This is an **application event invoked by code**. It is not automatically published when someone executes `UPDATE products SET archived=true` outside that service.

If using `@TransactionalEventListener(phase = AFTER_COMMIT)`, the listener handles only events published by the application inside a suitable transaction context. External SQL knows nothing of Spring events. Furthermore, in-process after-commit listeners can be lost if the process crashes after DB commit before the handler finishes; high durability requires outbox/CDC.

## 15. Why Are Post-Callbacks Not After-Commit Hooks?

### 15.1. `@PostUpdate` Can Occur Before COMMIT

~~~text
Transaction begin
       |
       v
Entity changed in memory
       |
       v
Hibernate flush
       |
       +-- @PreUpdate
       |
       +-- SQL UPDATE products
       |
       +-- @PostUpdate
       |
       v
Additional work / more SQL
       |
       +-- Exception possible
       |
       v
COMMIT / ROLLBACK
~~~

If `@PostUpdate` calls an external payment gateway and the transaction later rolls back, the external side effect occurred while the DB state reverted.

`@PostPersist`/`@PostRemove` must also not be treated by default as **committed domain events**. For sending emails, message-bus events, or invalidating caches after a transaction, use a dedicated transaction-aware mechanism and understand its durability.

### 15.2. "Callback Ran" Audit Does Not Mean "DB Committed"

A test logging from `@PostUpdate` can show the callback ran even when the transaction rolls back. If a system uses callback logs as proof that a business action committed, it produces false audit records.

### 15.3. Spring `afterCommit` Is a Different Boundary

In Spring:

~~~java
@Transactional
public void archiveOne(Long id) {
    Product product = entityManager.find(Product.class, id);
    product.archive();

    applicationEventPublisher.publishEvent(
        new ProductArchived(id)
    );
}
~~~

An event listener can register `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` to wait for commit before sending notifications. Still:
- The event must be published by the application; other bulk/native SQL will not publish it.
- In-process callbacks are **not atomic** with the DB commit.
- The process can crash after commit before the event reaches the broker.
- Async handlers need proper idempotency/retries.

When domain events must not be lost, a transactional outbox is usually preferable to pure in-memory callbacks.

## 16. Choosing Techniques Based on Business Invariants

There is no blanket rule that "bulk UPDATE is always bad" or "entity listeners are always right." Each technique solves a different class of needs.

| Requirement | Typically Reasonable Approach | Trade-Off |
|---|---|---|
| Update dozens of entities needing callbacks/validation/cascades | Load entities, call domain methods, flush | Multiple entity loads, memory/SQL |
| Update millions of rows, setting one column | JPQL/HQL bulk DML or native SQL | Bypasses per-entity callbacks, must maintain invariants manually |
| Timestamps/versions always accurate even on direct SQL | DB triggers/generated semantics or explicit SQL DML | Schema/dialect coupling |
| Audit every table update across all writers | Database audit triggers/CDC or DB-enforced control | Operational, schema/audit overhead |
| Domain events from an app-owned service | Application service + transactional outbox | Must operate outbox/dispatcher |
| All write sources use the same service API | Enforce business rules in service/domain model | Must restrict bypassing DB write privileges |
| Cache consistency after external DML | Event invalidation/CDC/eviction/TTL per SLA | Stale windows and failure handling |
| Cleanup outside DB (search/files/object storage) on delete | Service workflow + events/outbox | Distributed consistency/retries |
| Guarantee non-negative values, valid FKs | SQL `CHECK`/`FK`/`NOT NULL`/`UNIQUE` | Cannot replace all complex business rules |
| Detect update conflicts across writers | Version predicates/locks/concurrency design | May need retries and conflict UI |

Ask **who has permission to write this data** and **what must remain true across every write path** before deciding between callbacks and bulk SQL.

## 17. Pattern 1: Keep Entity Callbacks While Processing in Chunks

If the requirement **mandates running `@PreUpdate`/`@PreRemove` per entity**, no batch-size setting turns a bulk HQL UPDATE into N entity callback invocations.

One option is loading entities in chunks, applying domain operations, and flushing/clearing to avoid retaining too many managed objects.

### 17.1. UPDATE via Entity Lifecycle

~~~java
@Transactional
public int archiveSelected(List<Long> productIds) {
    final int flushInterval = 200;
    int changed = 0;

    for (int i = 0; i < productIds.size(); i++) {
        Product product = entityManager.find(
            Product.class, productIds.get(i)
        );

        if (product != null && !product.isArchived()) {
            product.archive();
            changed++;
        }

        if ((i + 1) % flushInterval == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
    return changed;
}
~~~

For each `Product` actually updated:
- `@PreUpdate` can run at flush.
- `updatedAt` is set by the listener.
- `@Version` is managed by Hibernate per entity-level update.
- Mapped callbacks/cascades tied to entity actions have a chance to execute.

Yet this approach has trade-offs:
- Issues SELECTs to load each `Product` (or batch fetching/paged queries).
- Persistence context holds entities until flush.
- Multiple row updates rather than one set-based UPDATE.
- `flush()/clear()` can affect other entities if the transaction shares a context.
- ID lists can be huge, requiring paging/streaming and transaction chunks when appropriate.
- `@PreUpdate` only runs for entities that actually update, not necessarily every iterated ID.

### 17.2. JDBC Batching Is Not Bulk DML

~~~properties
hibernate.jdbc.batch_size=25
hibernate.order_updates=true
~~~

In the entity-by-entity example, Hibernate can group **multiple compatible entity-level UPDATE statements** via JDBC batching when mapping/driver allow. Even though the JDBC driver uses `PreparedStatement.addBatch()/executeBatch()`, entity callbacks have already executed per the Hibernate entity lifecycle.

Thus:

~~~text
Multiple managed Products modified
     |
     +--> @PreUpdate(Product#1)
     +--> @PreUpdate(Product#2)
     +--> @PreUpdate(Product#3)
     |
     v
Hibernate SQL actions
     |
     v
JDBC batch addBatch / executeBatch
~~~

is completely different from:

~~~text
One HQL bulk UPDATE
     |
     v
Set-based SQL UPDATE over many rows
     |
     v
Database
     |
     +--> No per-entity JPA @PreUpdate callbacks
~~~

**"JDBC batching" and "bulk HQL mutation" are not synonymous.** The former groups multiple SQL executions; the latter modifies a set of rows directly via one mutation query.

### 17.3. Transaction Chunks Are Not Flush Intervals

- JDBC batch size: number of executions grouped in one batch.
- Flush/clear interval: number of entity actions between flushes/detaches.
- Transaction chunk size: number of records/operations committed together.

A transaction executing 10,000 updates and flushing every 200 entities is still **one 10,000-update transaction** if an outer `@Transactional` wraps the whole method. To commit per chunk, use separate transaction boundaries—for instance, a Spring bean processing a chunk inside `@Transactional`, invoked via proxy from a job bean with no outer transaction.

However, if business rules require all-or-nothing across 10,000 rows, splitting into multiple commits changes semantics. Never alter transaction design solely for batch throughput.

## 18. Pattern 2: Bulk DML with Explicitly Written Business Invariants

When data is too large to load per entity, instead of hoping callbacks run, encode the critical rules directly in SQL/JPQL and DB constraints.

### 18.1. JPQL Bulk UPDATE Including Timestamp and Version

~~~java
@Transactional
public int archiveOldProducts(Instant cutoff, Instant now) {
    int affected = entityManager.createQuery(
        """
        update Product p
           set p.archived = true,
               p.updatedAt = :now,
               p.version = p.version + 1
         where p.archived = false
           and p.createdAt < :cutoff
        """
    )
    .setParameter("now", now)
    .setParameter("cutoff", cutoff)
    .executeUpdate();

    entityManager.clear();
    return affected;
}
~~~

This statement:
1. Sets `archived=true` itself.
2. Sets `updatedAt` itself.
3. Increments numeric `version` itself.
4. Uses a predicate to avoid updating already archived rows.
5. Does not rely on `@PreUpdate`.

`clear()` is only safe if the current transaction context no longer needs other managed entities and all pending changes to preserve have already been flushed. In a service sharing a caller's transaction, an unexpected `clear` can be a serious bug.

### 18.2. Native SQL with CHECK and Version Predicate

Example updating price conditionally without allowing negative prices:

~~~sql
UPDATE products
   SET price = :new_price,
       updated_at = CURRENT_TIMESTAMP,
       version = version + 1
 WHERE id = :product_id
   AND version = :expected_version
   AND :new_price >= 0;
~~~

The application must check the affected-row count:

~~~java
int affected = entityManager.createNativeQuery(
    """
    UPDATE products
       SET price = :newPrice,
           updated_at = CURRENT_TIMESTAMP,
           version = version + 1
     WHERE id = :id
       AND version = :expectedVersion
       AND :newPrice >= 0
    """
)
.setParameter("newPrice", newPrice)
.setParameter("id", productId)
.setParameter("expectedVersion", expectedVersion)
.executeUpdate();

if (affected != 1) {
    throw new IllegalStateException(
        "Row missing, invalid price or version conflict"
    );
}
~~~

Do not skip needed `CHECK` constraints or database predicates just because `@PreUpdate` or Bean Validation exists on the entity. DB rules are the final line protecting data against direct SQL.

### 18.3. Constraints Inexpressible in a Single SQL Statement

For example, "before archiving a Product, release holds in the billing system, remove from search, and notify the owner" is a cross-service workflow. A plain HQL bulk UPDATE cannot guarantee all those side effects.

Feasible approaches:
- Use per-entity application service/domain workflows if volume and throughput allow.
- Use bulk database mutations + durable events/outbox + downstream handlers.
- Use staged workflows: mark archive request, let workers process external actions, then confirm status.
- Put core invariants into DB constraints/transactional operations where possible.

Do not put a chain of HTTP calls inside `@PreUpdate` expecting a distributed atomic transaction.

## 19. Pattern 3: Database Triggers for Rules Applying to Every SQL Writer

If **every write source touching a table** must update audits/timestamps and you cannot force all of them through Hibernate, database triggers may be a better fit.

### 19.1. Triggers Execute at the Database Layer

Illustrative PostgreSQL example automatically updating `updated_at` whenever rows in `products` are UPDATEd:

~~~sql
CREATE OR REPLACE FUNCTION set_product_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_products_updated_at
BEFORE UPDATE ON products
FOR EACH ROW
EXECUTE FUNCTION set_product_updated_at();
~~~

With this trigger, a Hibernate entity UPDATE, JDBC UPDATE, HQL bulk UPDATE translated to SQL, or SQL from another application **can** fire the trigger whenever they execute UPDATE on the table and the trigger is enabled.

Keep in mind:
- This is **PostgreSQL-specific DDL**, not usable verbatim on MySQL/SQL Server/Oracle.
- A bulk UPDATE can run the trigger for every row via `FOR EACH ROW`.
- Triggers do not call Java entity `@PreUpdate`; they are a separate mechanism.
- `updated_at` on a managed Java `Product` may stay stale until refreshed if a DB trigger modifies it after Hibernate builds entity state.
- Audit tables/triggers carry write, locking, and migration costs.
- DB privileges may allow disabling triggers or bulk-load bypassing in certain workflows; design security/operations accordingly.

### 19.2. Auditing Rows with a Database Trigger

Example audit table:

~~~sql
CREATE TABLE product_price_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL,
    old_price DECIMAL(18,2),
    new_price DECIMAL(18,2),
    changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Trigger function:

~~~sql
CREATE OR REPLACE FUNCTION audit_product_price()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.price IS DISTINCT FROM NEW.price THEN
        INSERT INTO product_price_audit (
            product_id, old_price, new_price
        )
        VALUES (
            NEW.id, OLD.price, NEW.price
        );
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_product_price_audit
AFTER UPDATE ON products
FOR EACH ROW
EXECUTE FUNCTION audit_product_price();
~~~

With `FOR EACH ROW`, the trigger creates an audit record for every row whose price actually changed, even when the SQL is a bulk UPDATE.

Because both the `Product` UPDATE and audit INSERT belong to **the same database transaction**, when the transaction rolls back, the audit insert rolls back too per transaction semantics. This is a critical difference from sending an email in `@PostUpdate`.

### 19.3. Triggers Do Not Replace Application-Layer Domain Events

Database triggers see OLD/NEW row data, yet typically lack full knowledge of:
- What the end user requested and for what business reason.
- Correlation IDs, tenant contexts, authorization decisions.
- State from external systems.
- Business events like `"CheckoutCompleted"` versus a single column edit.

If auditing needs user/reason context, establish a safe way to pass it (e.g., safe transaction metadata/session variables or explicit columns), or write outbox records from the application service.

Do not turn triggers into places making HTTP calls; DB triggers must be fast, predictable, and transactionally safe.

## 20. Pattern 4: Transactional Outbox Instead of Callbacks Emitting External Events

### 20.1. Why Do After-Commit Application Events Still Have a Gap?

Suppose:

~~~text
Database UPDATE commits successfully
            |
            v
Java @PostUpdate / afterCommit handler prepares to send message
            |
            X  Process crashes before sending
            |
            v
External service does not know Product changed
~~~

`@PostUpdate` has an even earlier flaw: it can run **before commit** and then the transaction rolls back. An after-commit callback avoids publishing before commit, yet if the process dies between commit and send, the message is still lost.

A transactional outbox closes this gap by **writing the state change and event intent inside the same DB transaction**.

### 20.2. Sample Outbox Table

~~~sql
CREATE TABLE outbox_events (
    event_id VARCHAR(64) PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id VARCHAR(80),
    event_type VARCHAR(120) NOT NULL,
    payload TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMP NULL
);
~~~

### 20.3. Entity Update + Outbox Insert in One Transaction

~~~java
@Transactional
public void archiveOne(Long productId) {
    Product product = entityManager.find(
        Product.class, productId
    );

    if (product == null) {
        throw new IllegalArgumentException("Product missing");
    }

    product.archive();

    OutboxEvent event = new OutboxEvent(
        UUID.randomUUID().toString(),
        "Product",
        productId.toString(),
        "ProductArchived",
        "{\"productId\":" + productId + "}"
    );

    entityManager.persist(event);
}
~~~

This example assumes `OutboxEvent` is an entity mapped to the table above with a matching constructor. In real code, serialize JSON via a JSON library instead of string concatenation, especially with strings/user data.

On commit:
- `Product` UPDATE (if dirty) and Outbox INSERT share one transaction.
- If the transaction rolls back, both roll back.
- A worker/publisher reads committed outbox events and sends them to the message broker.
- Consumers process idempotently and update published/retry status.
- Events can be replayed if sent before being marked published.

### 20.4. Bulk UPDATE + Outbox: Choosing the Right Granularity

If a bulk SQL statement archives 50,000 `Product`s, there are at least two distinct requirements:

**Requirement A: only notify "the archive batch ran."**

An event like `ProductsArchivedInBulk` with `batchId`, cutoff, affected count, and metadata may suffice if downstream knows how to rebuild/reconcile the dataset.

**Requirement B: emit an exact event for every changed `Product` ID.**

Running a bulk UPDATE and emitting one event with `affected=50000` is not enough. You must capture **the exact IDs that changed**, without running a naive pre-SELECT before UPDATE that ignores concurrency/races.

Strategies:
- Database-specific DML `UPDATE ... RETURNING`/CTE or a staging table storing impacted IDs in the same transaction.
- A database trigger writing an audit/outbox row for each updated row.
- Running an entity-by-entity workflow if extreme throughput is not required.
- A two-phase job with lock/version/claim semantics and full impacted-ID tracking.

Ensure the update and outbox write are atomic within the same database transaction; writing to an outbox in another system after commit reopens a dual-write failure window.

### 20.5. Event Consumers and Cache Invalidation

Outbox/CDC can feed change events to:
- Search indexing.
- Cache eviction/invalidation.
- Analytics projections.
- Notifications.
- Downstream workflows.

Yet event processing is usually **eventually consistent**. You need:
- Idempotent consumers keyed by `event_id`.
- Retry/backoff/dead-letter handling.
- Ordering/version handling.
- Lag monitoring and reconciliation.
- Preventing stale out-of-order events from overwriting newer state.

Transactional outbox is not a direct replacement for `@PreUpdate` when the requirement is validation **before writing to the DB**. It fits **reliable effects after committed state changes**.

## 21. Pattern 5: CDC When Multiple Applications Have Write Access

### 21.1. When One Service's Callbacks Cannot Cover Every Writer

If the `Product` table is modified by:
- A Java/Hibernate service.
- A Python/JDBC ETL pipeline.
- Admin SQL.
- A .NET service.
- DB stored procedures.

then each service has different callbacks/ORMs (or no ORM). There is no reason to expect service A's Java listeners to cover every write.

**Change Data Capture (CDC)** can extract committed changes from the transaction log/database change feed (depending on DB/connector) and turn them into events for auditing/indexing/caching systems.

~~~text
Hibernate service ------\
JDBC ETL ----------------+--> Database commit / log
Admin SQL --------------/
                             |
                             v
                        CDC connector
                             |
                             v
                        Message stream
                             |
            +----------------+----------------+
            |                |                |
            v                v                v
          Audit         Search index      Cache invalidation
~~~

### 21.2. CDC Does Not Automatically Know Domain Event Semantics

CDC normally sees row changes, not necessarily business intent. For instance, `Product` flipping `archived=false → true` could stem from:
- Merchant actively archiving it.
- Product expiration.
- Data maintenance.
- Direct admin edit.

If downstream needs to distinguish those intents, encode reason/correlation/batch ID into the database schema/outbox/event payload, or emit domain events from the source of truth.

### 21.3. CDC Also Needs a Consistency Contract

- Latency exists between commit and event delivery.
- Duplicates and change ordering must be handled.
- Schema migrations can alter payloads.
- Consumers need idempotency and replay strategies.
- Bulk operations can emit huge bursts of change records.
- Monitoring/connectors require dedicated operations.

CDC suits observability/change propagation across multiple DB writers, rather than directly replacing Bean Validation/domain rules before commit.

## 22. Integration Tests: Proving Callbacks Run or Are Bypassed

This is a topic that **must be tested against a real Hibernate provider and database** when an application relies on auditing/validation correctness. Unit tests mocking repositories and calling listener methods directly do not prove the JPA provider lifecycle.

### 22.1. Creating a Test-Scoped Callback-Counting Listener

A test fixture can use counters to **observe**:

~~~java
import jakarta.persistence.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class CallbackProbe {

    public static final AtomicInteger prePersist =
        new AtomicInteger();

    public static final AtomicInteger preUpdate =
        new AtomicInteger();

    public static final AtomicInteger preRemove =
        new AtomicInteger();

    private CallbackProbe() {}

    public static void reset() {
        prePersist.set(0);
        preUpdate.set(0);
        preRemove.set(0);
    }
}

public class ProbeListener {

    @PrePersist
    public void prePersist(Object entity) {
        CallbackProbe.prePersist.incrementAndGet();
    }

    @PreUpdate
    public void preUpdate(Object entity) {
        CallbackProbe.preUpdate.incrementAndGet();
    }

    @PreRemove
    public void preRemove(Object entity) {
        CallbackProbe.preRemove.incrementAndGet();
    }
}
~~~

Put `@EntityListeners(ProbeListener.class)` on a dedicated **test fixture** entity, never injecting static counters into production code. Static counters only suit sequential/isolated tests and are unreliable if suites run in parallel or share listeners.

### 22.2. Testing Entity-Level Updates Trigger Callbacks

~~~java
@Test
@Transactional
void managedEntityUpdateInvokesPreUpdate() {
    CallbackProbe.reset();

    ProbeProduct product = entityManager.find(
        ProbeProduct.class, fixtureId
    );

    product.rename("Changed-" + UUID.randomUUID());

    entityManager.flush();

    assertTrue(CallbackProbe.preUpdate.get() > 0);
}
~~~

Assumes `ProbeProduct` maps the listener above and `fixtureId` already exists. To ensure Hibernate detects a dirty change, the test assigns a name differing from initial data.

If the test calls `product.rename(...)` and asserts immediately before flush, the callback may not have run yet—because the update action has not executed.

### 22.3. Testing That Bulk JPQL UPDATE Does Not Call `@PreUpdate` Per Row

~~~java
@Test
@Transactional
void bulkUpdateBypassesPreUpdate() {
    CallbackProbe.reset();

    int affected = entityManager.createQuery(
        """
        update ProbeProduct p
        set p.archived = true
        where p.archived = false
        """
    ).executeUpdate();

    assertTrue(affected >= 0);
    assertEquals(0, CallbackProbe.preUpdate.get());
}
~~~

With an isolated fixture, ensure there are no pending managed updates from setup or another test in the same context; flush/clear before resetting the probe if needed. The key is **isolating the bulk DML path** so events from managed entities are not miscounted.

Even if a DB trigger modifies columns after UPDATE, that still does not emit a JPA `@PreUpdate`. To verify database effects, query SQL state separately.

### 22.4. Testing Entity-Level Remove vs. Bulk Delete

Two separate cases:

**Remove path:**

~~~java
@Test
@Transactional
void removeManagedEntityInvokesPreRemove() {
    CallbackProbe.reset();

    ProbeProduct product = entityManager.find(
        ProbeProduct.class, fixtureId
    );

    entityManager.remove(product);
    entityManager.flush();

    assertTrue(CallbackProbe.preRemove.get() > 0);
}
~~~

**Bulk delete path:**

~~~java
@Test
@Transactional
void bulkDeleteBypassesPreRemove() {
    CallbackProbe.reset();

    int affected = entityManager.createQuery(
        "delete from ProbeProduct p where p.archived = true"
    ).executeUpdate();

    assertTrue(affected >= 0);
    assertEquals(0, CallbackProbe.preRemove.get());
}
~~~

Use separate fixtures and handle foreign keys cleanly so tests do not depend on previous cases' data. Some callbacks like `@PreRemove` fire at `remove` or flush depending on provider; assert only after `flush` to avoid brittle timing assumptions.

### 22.5. Testing `@PostLoad` and DTO Projections

Two queries:
1. `select p from ProbeProduct p` after clearing context beforehand to force loading.
2. `select new ...Dto(p.id, p.name) ...` projecting only scalars/DTOs.

A `@PostLoad` probe can count hydrated entities in case 1. Case 2 should not expect entity callbacks per DTO row since the query does not materialize `ProbeProduct` entities.

**Never** use `PostLoad` counts as a measure of SQL row counts: caches, same-context identity, and entity reuse cause callback counts to diverge from result rows.

### 22.6. Testing Native SQL and Standalone JDBC

~~~java
@Test
@Transactional
void nativeUpdateDoesNotCallPreUpdatePerEntity() {
    CallbackProbe.reset();

    entityManager.createNativeQuery(
        """
        UPDATE probe_products
           SET archived = true
         WHERE archived = false
        """
    ).executeUpdate();

    assertEquals(0, CallbackProbe.preUpdate.get());
}
~~~

JDBC tests use `PreparedStatement`/`JdbcTemplate` analogously. Tests require the right `ProbeProduct` table and transaction fixtures.

To prove **external applications** do not trigger Hibernate callbacks, use two independent connections/transactions or a separate integration test process; running JDBC in the same process still triggers no per-entity callbacks, yet does not verify multi-process behavior.

### 22.7. Testing Audits and Versions

If auditing is mandatory, **do not test only callback counts**. Also test:
- DB row `updated_at` after bulk updates.
- Whether `version` increments per strategy.
- Whether the audit table records the right count/IDs.
- On rollback, does the audit record stay or disappear?
- When external JDBC edits data, is the audit complete?
- Are L2/query caches invalidated per policy?
- If the outbox publisher crashes, are events retried/replayed?

A system whose JPA callbacks "pass" yet leaves DB audits incomplete still fails the business goal.

### 22.8. Spring Tests Can Accidentally Mask Transaction Bugs

A `@SpringBootTest @Transactional` test opens a transaction itself, so a service/repository missing `@Transactional` in production can still pass when called from the test.

To verify service transaction boundaries:
1. Call the service bean through the Spring proxy.
2. Avoid test-level transactions wrapping cases where you need to test the service's own commit/rollback.
3. Inspect DB state in a new transaction after the service returns.
4. For outbox, verify commit state and publisher behavior independently.
5. With `REQUIRES_NEW`, verify the inner transaction can commit independently even if the outer rolls back.

## 23. Real-World Scenario: Archiving All Expired Products

### 23.1. Business Problem

Every night, 300,000 expired `Product`s must be archived. Requirements:

- `archived=true` and accurate `updated_at`.
- Version increments so clients editing an entity detect conflicts.
- Products vanish from search/caches.
- One audit record for every `Product` actually transitioning from active to archived.
- Job can rerun after a crash without producing duplicate audits/events.
- Cannot load 300,000 managed entities into the JVM at once.

Merely adding:

~~~java
@PreUpdate
void audit() { ... }
~~~

**cannot satisfy all requirements** if the job runs a bulk UPDATE. A proper workflow must be designed.

### 23.2. Entity-by-Entity Approach

~~~text
Page IDs needing archiving
      |
      v
Load entities in transaction/chunk
      |
      v
product.archive() for each Product
      |
      v
@PreUpdate / Hibernate lifecycle
      |
      v
Flush / JDBC batching / commit
      |
      v
Emit events/outbox from service
~~~

Advantages:
- Preserves domain operations, validation/lifecycle per entity.
- Hibernate optimistic locking works with managed entities.
- Easy to tie Business Events per `Product` ID in the service layer.

Disadvantages:
- Many SQL SELECT/UPDATEs.
- Memory/dirty checking/transaction overhead.
- Callbacks still are not reliable commit events for external systems.
- Requires transaction chunks, idempotency, and sensible batch fetching.

### 23.3. Set-Based + DB Audit/Outbox Approach

~~~text
Claim batch / identify rows needing archiving
                 |
                 v
Database transaction:
  UPDATE products
    SET archived=true,
        updated_at=...,
        version=version+1
    WHERE archived=false AND expired...
                 |
                 +--> DB trigger audit rows or
                 |    UPDATE...RETURNING / staging impacted IDs
                 |
                 +--> Outbox event(s) for impacted rows/batch
                 |
                 v
              COMMIT
                 |
                 v
        Outbox/CDC publisher
          /             \
         v               v
      Search           Cache
      update          invalidation
~~~

Advantages:
- Database performs set-based DML, typically well-suited to high volumes.
- Can audit every row via DB trigger in the same transaction.
- Can guarantee event intent is saved atomically with the DB update.

Disadvantages:
- Depends on dialect/schema/triggers/CDC.
- Needs a mechanism to capture exact impacted IDs, handle retries, and manage concurrency.
- Java listeners do not participate per row; domain rules move into SQL/DB/services.
- Needs idempotency policies and duplicate event handling.

### 23.4. Mistake with Pre-Selecting IDs Before UPDATE

Unsafe example without concurrency handling:

~~~java
List<Long> ids = selectIdsEligibleForArchive(cutoff);

// Another transaction may have changed status/conditions
// between SELECT and UPDATE.

int count = bulkArchive(cutoff);

// Emitting an event for every id in ids even though the actual
// UPDATE set may differ due to race: unreliable.
~~~

The solution must guarantee **the set of IDs emitting events** matches the rows actually changed. Implementation depends on the DB:
- `UPDATE ... RETURNING` in the same transaction if supported by the DB.
- Staging/claiming IDs with locks/version predicates and verifying the affected set.
- DB trigger writing outbox rows per row.
- Entity-by-entity workflow if extreme throughput is unnecessary.
- Two-phase job with lock/version/claim semantics and complete affected-ID tracking.

Do not use an aggregate count as proof that every preselected ID was updated.

### 23.5. Versions and Client Conflicts

If the archive job bulk-archives `Product#42` without incrementing version, a client that loaded `Product#42` earlier might attempt to edit name/price with the stale version and overwrite or leave unwanted state, depending on SQL/mapping.

Incrementing numeric `version = version + 1` in bulk DML helps conflict detection. However, if business logic forbids editing archived `Product`s, enforce that condition on the update path as well (e.g., rechecking archived status/DB predicate), rather than relying solely on version.

### 23.6. Auditing and Callbacks in Each Option

| Requirement | Per-Entity Path | Set-Based Path |
|---|---|---|
| JPA `@PreUpdate` | Can run per entity UPDATE | No |
| Auto-setting timestamp in callback | Possible | Must set via SQL/trigger |
| Optimistic locking per managed entity | Per mapping | Design explicit version/predicate |
| Audit record per `Product` | Service/Envers/DB per config | DB trigger/`RETURNING`/outbox |
| External notification after commit | Outbox/event integration | Outbox/CDC |
| Memory for 300k rows | Needs chunk/clear | Minimal entity materialization |
| DB throughput | JDBC batching possible | Set-based SQL |
| Portability | JPA-centric | SQL/triggers/dialects can be vendor-specific |
| External JDBC coverage | Not via callbacks | DB trigger/CDC can cover |

## 24. Common Mistakes and Misconceptions

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `@PreUpdate` did not run after `executeUpdate()` | Bulk JPQL/HQL bypasses entity lifecycle | Put invariants in DML/DB or process per-entity |
| `@PreRemove` did not run after `deleteAllInBatch()` | Bulk DELETE instead of per-entity remove | Pick delete path matching callback/cascade needs |
| `@LastModifiedDate` unchanged after bulk query | Spring Data auditing relies on entity lifecycle | Set timestamp in DML/trigger |
| `updatedAt` accurate for entity updates, wrong for JDBC | JDBC skips Java listeners | Set manually in SQL or DB trigger |
| `@Version` unchanged after JPQL bulk UPDATE | Bulk update does not auto-version per entity semantics | Increment numeric version deliberately/test |
| `@PostUpdate` ran yet transaction rolled back | Post callbacks are not after-commit | Outbox/commit-aware design |
| Envers missing audit rows after bulk SQL | No per-row entity events | Move auditing to DB/outbox/CDC or restrict writes |
| `NativeQuery` has `addSynchronizedEntityClass`, listener still silent | Query-space metadata creates no managed entity actions | Do not use sync APIs expecting callbacks |
| Hibernate `PreUpdateEventListener` misses external SQL | External JDBC bypasses Session event system | DB trigger/CDC |
| `StatementInspector` sees an UPDATE but not IDs | Inspector sees SQL text, not modified rows | `RETURNING`/staging/audit triggers |
| Bulk DELETE fails on FK | No Java-graph cascade REMOVE | Design DB FK/cascade or entity deletion |
| DB `ON DELETE CASCADE` deletes children, Java listener silent | Database cascade bypasses ORM lifecycle | Dedicated DB audit/cleanup workflow |
| `@PostLoad` skipped when reading DTO | DTO not hydrated as a managed entity | Never use entity callbacks for DTOs |
| `@PostLoad` skipped on second `find` | Entity already in L1 | Refresh/fresh context when needed |
| `PreUpdate` skipped after setter with same value | No dirty UPDATE needed | Do not use callbacks as timers |
| Managed `Product` still `archived=false` after bulk SQL | L1 retains stale state | Refresh/clear/fresh context |
| `clear` loses other managed changes | Clearing before flush in shared context | Flush intentionally; scope services cleanly |
| Transaction logs callbacks for some entities, looks like bulk fired listeners | Pending managed changes flushed | Trace actual operation source |
| DB trigger modifies field yet entity stays stale | Trigger modified DB after SQL, L1 not reloaded | Refresh/generated-value handling |
| Native UPDATE through Hibernate behaves unexpectedly with caches | Query-space metadata, cache provider/dialect | Audit SQL paths and invalidation strategy |
| Callback sends email despite DB rollback | Non-transactional external side effect | Outbox or explicit saga/retry |
| After-commit event occasionally lost | Process crash after commit before publish | Transactional outbox/CDC |
| Bulk event count matches yet per-ID events wrong | Preselected IDs raced with bulk mutation | Concurrency-safe `RETURNING`/trigger/staging |
| Listener causes recursion/deadlock | Calling EM/queries/other writes inside callback | Keep callbacks local; move logic to service |
| `@PreRemove` skipped when deleting via SQL script | SQL scripts do not run Java ORM | Database audits/permissions |
| `@Min` validation bypassed by ETL | DB lacks `CHECK` constraint | Add DB constraints |
| Batch import uses JDBC `addBatch` without `@PrePersist` | JDBC batching is not entity persist | Put defaults in SQL/DB or use entity ops |
| Hibernate interceptor misses JDBC from another app | Interceptor applies only inside Hibernate | CDC/DB triggers |

## 25. Hands-On Exercises

### Exercise 1 — Two UPDATE Paths

Given two snippets:

~~~java
// A
Product p = em.find(Product.class, id);
p.changePrice(new BigDecimal("19.90"));
em.flush();

// B
em.createQuery(
    "update Product p set p.price = :price where p.id = :id"
).setParameter("price", new BigDecimal("19.90"))
 .setParameter("id", id)
 .executeUpdate();
~~~

**Question:** Does `@PreUpdate` necessarily run in both A and B?

**Answer:** No. A goes through entity dirty checking if a real update happens; B is a JPQL bulk UPDATE and does not invoke per-entity callbacks.

### Exercise 2 — Bulk DELETE and Auditing

An entity has `@PreRemove` writing an audit log. A job calls `deleteAllInBatch()`.

**Question:** Can the audit be considered complete?

**Answer:** No. Bulk delete bypasses the per-entity lifecycle. Choose entity removal or auditing guaranteed via DB/CDC/outbox.

### Exercise 3 — `@PostLoad` with Multiple Results

A query `select p from Product p` returns 500 managed `Product`s.

**Question:** Is `@PostLoad` guaranteed to run 500 times under all circumstances?

**Answer:** No. Only entities loaded per lifecycle semantics trigger it; instances already managed in L1 can be reused, and caches/queries affect loading. Never use `PostLoad` as a row counter.

### Exercise 4 — DTO Query

~~~sql
select new com.example.catalog.ProductCard(p.id, p.name, p.price)
from Product p
~~~

**Question:** Does `ProductCard` run `@PostLoad(Product)`?

**Answer:** No `Product` entity lifecycle load occurs just because a DTO was constructed from scalar projections.

### Exercise 5 — Updating Timestamp

`@PreUpdate` sets `updatedAt=now`, while bulk SQL sets `archived=true`.

**Question:** What must be added?

**Answer:** Set `updatedAt` in the bulk SQL statement or via DB trigger/generated policy. Do not rely on the callback.

### Exercise 6 — Optimistic Version

A bulk JPQL UPDATE omits `version`.

**Question:** Does `version` increment automatically per entity-level update rules?

**Answer:** Not by default. Explicit version increments and concurrency predicates may be needed depending on requirements.

### Exercise 7 — Hibernate Event Listener

An application registers `PreUpdateEventListener`.

**Question:** Will a JDBC script outside the JVM invoke that listener?

**Answer:** No. The script touches only the DB and never enters Hibernate's Session event system.

### Exercise 8 — `StatementInspector`

An inspector sees the SQL string `UPDATE products SET archived=true`.

**Question:** Does it already know the exact `Product` IDs modified?

**Answer:** No. SQL text does not contain the affected row set for a general predicate; use `RETURNING`/staging/DB audits if needed.

### Exercise 9 — Database Trigger

PostgreSQL has a row-level `AFTER UPDATE` trigger creating price audits.

**Question:** Does a JDBC bulk UPDATE create audit rows?

**Answer:** Potentially yes, if the trigger is enabled and the UPDATE executes on the table per DB rules. This is a DB trigger, not a JPA callback.

### Exercise 10 — `@PostUpdate` and Rollback

`@PostUpdate` sends an email, then the transaction rolls back.

**Question:** Does the email roll back automatically?

**Answer:** No. Choose appropriate event/outbox/transactional coordination.

### Exercise 11 — After-Commit Crash

After DB commit, the app crashes before sending a message.

**Question:** Which solution prevents dropping the event intent?

**Answer:** Transactional outbox saving state + event in the same transaction, with a retrying/replaying publisher; or appropriate CDC.

### Exercise 12 — Bulk UPDATE of 100,000 Rows

Business rules only require setting archived, timestamp, and version; no cross-service actions.

**Question:** Do you need to load all entities so callbacks run?

**Answer:** Not necessarily. Set-based DML with explicit field updates, DB constraints, and tests may be far more sensible.

### Exercise 13 — Domain Validation

`@PreUpdate` throws if price is negative; ETL writes `price=-1` via JDBC.

**Question:** Is the invariant protected?

**Answer:** Not by the Java callback. You need a `CHECK` constraint, validation in the ETL pipeline, or restricted DB permissions.

### Exercise 14 — FK Cascade

A bulk SQL DELETE on parent fires DB `ON DELETE CASCADE` to children.

**Question:** Does Hibernate call `@PreRemove` for each child?

**Answer:** No. DB cascades do not pass through the Java entity removal lifecycle.

### Exercise 15 — Stale State

A managed `Product` has `archived=false`. Bulk JPQL sets true, yet getter still returns false.

**Question:** How to handle?

**Answer:** Refresh `Product` if it still exists, or `clear`/open a fresh context for multiple rows after handling pending changes.

### Exercise 16 — Spring Data Derived Delete

Compare `deleteByArchivedTrue()` with `@Modifying @Query("delete ...")`.

**Question:** Do they always behave identically regarding callbacks?

**Answer:** No. Derived deletes on certain Spring Data JPA paths may load and remove entities; bulk modifying queries skip per-entity callbacks. Check implementation/version.

### Exercise 17 — JDBC Batching vs. Bulk HQL

A loop calls `persist(entity)` for 1,000 entities and Hibernate JDBC-batches INSERTs.

**Question:** Can `@PrePersist` run?

**Answer:** Yes. JDBC batching occurs after entity lifecycle actions; unlike HQL bulk INSERT/`INSERT SELECT`.

### Exercise 18 — Auditing Multiple Write Sources

The `Product` table is modified by Hibernate, Python ETL, and admin scripts.

**Question:** Is auditing solely with Envers sufficient?

**Answer:** Not by default. Envers generally tracks Hibernate entity events and does not cover all external writers. Change write ownership or add database/CDC auditing.

### Exercise 19 — Pre-Selecting IDs and Concurrency

A job SELECTs eligible IDs first, then runs bulk UPDATE. Another transaction alters some rows in between.

**Question:** Can you emit events for all preselected IDs?

**Answer:** Not if accurate per-updated-row events are required. Capture impacted IDs via DML/locking/triggers/`RETURNING` or a staged workflow.

### Exercise 20 — Query Space Synchronization

`session.createNativeQuery(...).addSynchronizedEntityClass(Product.class)`.

**Question:** Does that metadata invoke `@PreUpdate` per entity?

**Answer:** No. It handles Hibernate query-space/flush/cache coordination, without turning raw SQL into an entity lifecycle.

### Exercise 21 — Are Callbacks Transaction Boundaries?

`@PostPersist` runs, then the service throws an exception.

**Question:** Can you claim the persist committed because the post-callback ran?

**Answer:** No. Flush/post-lifecycle and commit are distinct phases; the DB transaction can roll back.

### Exercise 22 — Transactional Outbox and Transactions

A job bulk-UPDATEs `Product` and INSERTs an outbox event in **the same database transaction**.

**Question:** If the transaction rolls back, does the event intent survive?

**Answer:** No, if both UPDATE and outbox INSERT truly share the same transaction and atomic DB resource. That is the key advantage of a transactional outbox.

### Exercise 23 — Choosing Between Triggers and Application Listeners

Requirement: `updated_at` must change on every SQL UPDATE, including admin SQL.

**Question:** Is Java `@PreUpdate` or a DB trigger better as the final safeguard?

**Answer:** DB trigger/generated policy because it sits at the DB layer passed by all table write paths (aside from cases allowing trigger disabling/bypass that require governance).

### Exercise 24 — Multiple Service Notifications

A `Product` is archived and requires search reindexing, cache invalidation, and audit export.

**Question:** Should three HTTP APIs be called inside `@PreUpdate`?

**Answer:** No. Transactions can still roll back and external failures introduce tight coupling. Use outbox/CDC + idempotent consumers or an appropriate workflow.

## 26. Summary

### 26.1. Conclusion Table by Operation Path

| Operation Path | Per-Entity JPA Callbacks? | Database Triggers? | Notes |
|---|---|---|---|
| `EntityManager.persist(entity)` | Yes, per lifecycle | Yes, if DB INSERT and matching trigger | `@PrePersist`, `@PostPersist` |
| Managed entity dirty checking + flush | Possible, if actual UPDATE | Yes, if DB UPDATE and matching trigger | `@PreUpdate`, `@PostUpdate` |
| `EntityManager.remove(entity)` | Yes, per lifecycle | Yes, if DB DELETE and matching trigger | `@PreRemove`, `@PostRemove` |
| SELECT loading entities | `@PostLoad` when entity loads | No DML trigger from SELECT | Do not use `PostLoad` to count rows |
| SELECT DTO/scalar | No entity callback for DTO | No | DTO is not a managed entity |
| JPQL/HQL bulk UPDATE | **No** per updated row | Possible, per DB UPDATE | Set timestamps/version explicitly |
| JPQL/HQL bulk DELETE | **No** per deleted row | Possible, per DB DELETE | No entity-graph cascade REMOVE |
| HQL bulk INSERT | **No** per inserted row | Possible, per DB INSERT | Must supply defaults/invariants |
| Native SQL via `EntityManager`/`Session` | **No** per affected row | Possible, per SQL/DB | Hibernate query-space metadata != callbacks |
| JDBC/`JdbcTemplate`/`doWork` | **No** per affected row | Possible, per SQL/DB | Bypasses entity lifecycle |
| Stored procedure modifying rows | **No** per affected row | Possible, per statement and DB | Account for side effects |
| SQL from another application | **No** in current Hibernate JVM | Possible, per DB | Needs separate cache/audit/event strategy |
| DB FK `ON DELETE CASCADE` | **No** for DB-deleted children | Possible, per DB trigger rules | Does not call child JPA `PreRemove` |

### 26.2. Five Design Principles

1. **Callbacks are entity lifecycle hooks, not database triggers.** Their scope covers only operations managed by JPA/Hibernate along the corresponding lifecycle.
2. **Bulk DML optimizes row volume by bypassing per-entity hooks.** Java callbacks will not run merely because a query names an entity.
3. **Business invariants must live at a layer covering every required writer.** Use DB constraints/triggers where appropriate, explicit DML, or centralized service APIs.
4. **Auditing and external notifications need transaction-aware, durable designs.** `@PostUpdate` does not mean after commit; Envers does not cover external SQL.
5. **Persistence contexts and caches can become stale after bulk/native writes.** Refresh/clear/invalidate at the right layer, separate from callback concerns.

### 26.3. One Question to Pick the Right API

When about to write a statement updating multiple rows, ask:

> "Is this merely a set-based data state transition, or does each entity have its own business lifecycle with mandatory validation, cascades, auditing, and side effects?"

If it is purely a set-based mutation, bulk HQL/JPQL/native SQL may fit, provided timestamps/versions/constraints/audits are handled explicitly. If each entity has its own lifecycle, consider entity-by-entity operations combined with JDBC batching and transaction chunks. If audits/events must cover external writers too, the application needs a mechanism outside Java lifecycle callbacks, such as database triggers, CDC, or a properly designed outbox.

## Official References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity lifecycle callbacks, entity listeners, persistence contexts, bulk update/delete semantics.
- [Jakarta Persistence API](https://jakarta.ee/specifications/persistence/) — `EntityManager`, `@PreUpdate`, `@PreRemove`, `@PostLoad`, `@EntityListeners`.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — select User Guide/Javadocs matching your dependency version.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — entity lifecycle, event system, HQL/JPQL bulk DML, flush, native SQL.
- [Hibernate ORM 6.6 HQL Guide](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/) — mutation statements and limits when executing bulk DML.
- [Hibernate ORM 6.6 Event System Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/event/spi/package-summary.html) — entity event types/listener contracts.
- [Hibernate ORM 6.6 StatementInspector Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/resource/jdbc/spi/StatementInspector.html) — SQL inspection extension.
- [Hibernate Envers](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#envers) — entity auditing integration, scope, and configuration.
- [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/) — deleting queries, modifying queries, repository lifecycles, and transactions.
- [Spring Data JPA — Modifying Queries](https://docs.spring.io/spring-data/jpa/reference/jpa/modifying-queries.html) — `@Modifying`, `flushAutomatically`, `clearAutomatically`, derived delete vs. bulk.
- [PostgreSQL — Trigger Functions](https://www.postgresql.org/docs/current/plpgsql-trigger.html) — `OLD`/`NEW`, row-level triggers.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — `@TransactionalEventListener` and transaction phases.

> Code snippets illustrate mechanisms in Hibernate ORM 6.x/Jakarta Persistence/Spring Data JPA. JPA callback timing, Hibernate SPI, Spring Data derived-delete execution, HQL extensions, database trigger syntax, and native DML invalidation can vary across versions/providers/dialects. Write integration tests on your actual stack; audit/business invariants should never rely solely on a callback when write paths exist outside the entity lifecycle.
