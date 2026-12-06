# Limitations with Bulk DML or Direct Updates Outside the Event Mechanism

Hibernate Envers provides history recording (auditing) for entities marked with `@Audited`. When an application creates, modifies, or deletes entities through Hibernate's normal persistence lifecycle, Envers can write additional historical rows into audit tables and associate them with a revision.

However, there is an important limitation: **Envers primarily relies on Hibernate entity events, not on every data change occurring in the database**.

Therefore, the following operations generally do not create Envers revisions for each modified entity:

- Bulk `UPDATE` and `DELETE` via HQL/JPQL.
- `CriteriaUpdate` and `CriteriaDelete` from the Jakarta Persistence Criteria API.
- Spring Data JPA `@Modifying` executing bulk JPQL/native DML.
- Native SQL via `EntityManager.createNativeQuery(...).executeUpdate()` or Hibernate native queries.
- Direct JDBC, stored procedures, ETL, migration scripts, and external applications.
- Write mechanisms that do not pass through the same Hibernate entity lifecycle event system.

When a Product changes price from 100 to 130 via bulk SQL, the source table updates and the transaction commits successfully, yet Envers **does not know to record state 130**. If Product is later edited to 140 via normal ORM, history may only show 100 → 140. This missing revision cannot be fixed by a cleverer `AuditReader` query: data about the intermediate event was never saved.

This lesson belongs to the **History with Envers** chapter of the *Data Persistence Relational Access ORM Hibernate* module. It focuses on Hibernate ORM 6.x, Jakarta Persistence, and Spring Data JPA, clarifying technical limits, consistency risks, alternative designs, and how to test systems with full audit requirements.

## 1. Operating Model: At Which Layer Does Envers Record History?

For audited entities, Envers integrates into Hibernate's event listener system. When Hibernate processes changes along the entity lifecycle, Envers receives the data needed to write revisions and audited columns.

~~~mermaid
flowchart TD
    A["Service / repository"] --> B{"Data write path"}
    B --> C["persist / managed dirty checking / remove"]
    B --> D["HQL, JPQL, Criteria bulk DML"]
    B --> E["Native SQL, JDBC or external SQL"]
    C --> F["Hibernate entity events"]
    F --> G["Envers listeners"]
    F --> H["ORM-generated SQL"]
    G --> I["REVINFO + _AUD tables"]
    D --> J["Bulk SQL statements"]
    E --> K["Direct SQL statements"]
    H --> DB[("Base data table")]
    J --> DB
    K --> DB
    I --> AUD[("History tables")]
~~~

This high-level diagram distinguishes **entity-change paths** from **direct SQL execution paths**. Both may be invoked through Hibernate and share a Spring transaction, yet they do not emit the same kinds of events.

### 1.1. Envers Is Not a Database Trigger

A database trigger can execute whenever a table receives `INSERT`/`UPDATE`/`DELETE` from any writer. Envers, by contrast, receives events from Hibernate ORM inside the JVM. An audit table commonly named `products_AUD` does not automatically monitor `products` simply because both live in the same database.

~~~text
Managed entity update
    -> Hibernate update event
    -> Envers audit action + SQL update

Bulk UPDATE products
    -> Direct SQL
    -> No per-entity Hibernate update event
    -> No automatic Envers revision
~~~

### 1.2. Do Not Confuse SQL Execution with Entity Events

Hibernate can translate a bulk HQL query into SQL, flush pending state before the query, or synchronize cache regions after the mutation. **None of that turns a bulk query into a loop updating individual managed entities.**

Envers needs the appropriate event, entity identity, and audited state. A single bulk UPDATE can affect millions of rows without Hibernate loading each row into Java to generate audit information.

## 2. Configuring an Entity for Envers Auditing

Product example:

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import org.hibernate.envers.Audited;
import java.math.BigDecimal;

@Entity
@Audited
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    @Column(name = "name", nullable = false)
    private String name;

    @Column(name = "price", nullable = false,
            precision = 12, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private ProductStatus status;

    @Version
    private long version;

    protected Product() {}

    public Long getId() {
        return id;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        this.price = newPrice;
    }
}
~~~

~~~java
package com.example.catalog;

public enum ProductStatus {
    DRAFT, ACTIVE, ARCHIVED
}
~~~

Each `public` type is placed in its own Java file. Examples assume the entity code and corresponding schema already exist in the project.

### 2.1. Hibernate Envers Dependency

With Hibernate ORM 6.x, Envers is typically integrated via the `hibernate-envers` module matching `hibernate-core`'s version:

~~~xml
<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-core</artifactId>
    <version>6.6.0.Final</version>
</dependency>

<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-envers</artifactId>
    <version>6.6.0.Final</version>
</dependency>
~~~

Versions are illustrative only. In Spring Boot, follow the appropriate dependency management/BOM and never mix different Hibernate versions manually.

Envers must be bootstrapped/integrated properly and entities must have valid audit mappings. However, **adding the dependency and `@Audited` does not cause bulk DML to be audited automatically**.

### 2.2. Common Audit Tables

Under default conventions, a model may consist of:

~~~text
products
  id | name | price | status | version

REVINFO
  REV | REVTSTMP

products_AUD
  id | REV | REVTYPE | name | price | status | ...
~~~

Table/column names depend on Envers configuration, naming strategy, and audit strategy. Certain properties may not be audited; in particular, optimistic-locking `@Version` fields commonly have a policy excluding them from auditing under default Envers config. Do not assume `_AUD` is a verbatim copy of every column in the base table.

### 2.3. Revision Types

Envers uses change types such as:

| Type | Meaning |
| --- | --- |
| `RevisionType.ADD` | Entity was created |
| `RevisionType.MOD` | Entity was modified |
| `RevisionType.DEL` | Entity was deleted |

One transaction with multiple audited changes typically shares matching revision metadata for the group of recorded changes in the transaction. Revision numbers are identifiers of recorded history, not a per-entity contiguous counter; IDs can have gaps due to other entities, rollbacks, or identifier allocation.

## 3. Standard Managed Entity Update Path

Service example:

~~~java
@Service
public class ProductService {

    private final EntityManager em;

    public ProductService(EntityManager em) {
        this.em = em;
    }

    @Transactional
    public void changePrice(Long productId, BigDecimal newPrice) {
        Product product = em.find(Product.class, productId);

        if (product == null) {
            throw new EntityNotFoundException("Product not found");
        }

        product.changePrice(newPrice);
    }
}
~~~

When the transaction flushes:

1. Hibernate knows the Product ID and its managed state.
2. Dirty checking determines whether the change requires an SQL UPDATE.
3. The entity lifecycle event system processes the update action.
4. Envers listeners receive the audited entity change.
5. An audit row is written alongside revision metadata.
6. Database SQL UPDATE and audit DML participate in the transaction under standard integration.

~~~mermaid
sequenceDiagram
    participant S as Service
    participant H as Hibernate
    participant E as Envers
    participant DB as Database
    S->>H: find(Product, 42)
    H->>DB: SELECT products
    DB-->>H: Managed Product
    S->>H: changePrice(120)
    S->>H: flush / commit
    H->>E: Update event
    E->>DB: Write audit revision
    H->>DB: UPDATE products
    Note over H,DB: Actual statement order depends on Hibernate action queue
    H->>DB: COMMIT
~~~

Do not infer `product.changePrice(...)` creates a revision immediately. If the price did not change, the transaction rolls back, or the ORM emits no update action, no corresponding revision is created.

### 3.1. Transaction Rollback

In a typical configuration, Envers audit DML runs in the same database transaction as the matching ORM changes. When the transaction rolls back, both data DML and audit DML inside the transaction roll back. Sequence revision IDs may still show gaps due to number allocation; do not treat ID gaps as evidence of missing entity audits.

## 4. Bulk HQL/JPQL UPDATE: Changes DB Without Envers MOD

Example increasing prices of all ACTIVE Products:

~~~java
@Transactional
public int increaseActivePrices(BigDecimal factor) {
    return em.createQuery(
            """
            update Product p
            set p.price = p.price * :factor
            where p.status = :status
            """
        )
        .setParameter("factor", factor)
        .setParameter("status", ProductStatus.ACTIVE)
        .executeUpdate();
}
~~~

This is a bulk mutation. Hibernate may translate the HQL into one or more SQL statements depending on inheritance mapping and Dialect, yet it **does not load each Product into the Persistence Context to invoke dirty checking, `@PreUpdate`, and Envers listeners**.

If the query updates 5,000 Products, `executeUpdate()` reports the count of affected entities/rows per provider semantics, while Envers **does not automatically create 5,000 audit rows**.

### 4.1. Two Distinct Execution Paths

~~~text
Managed path:
    SELECT Product
      -> Persistence Context
      -> modify field
      -> ORM update action
      -> Envers MOD
      -> SQL UPDATE

Bulk path:
    HQL UPDATE
      -> SQL mutation plan
      -> SQL UPDATE many rows
      -> no per-Product update action
      -> no per-row Envers MOD
~~~

The final SQL statement shape alone does not reveal whether Envers ran. An UPDATE emitted by Hibernate could come from either the managed path or the bulk path.

### 4.2. Cannot Be Fixed with a Query Hint

An `@Audited` annotation, query hint, or SQL logging setting will not automatically materialize every affected Product and record its audited state. If the business requires per-entity history, change **the data write strategy**.

## 5. `CriteriaUpdate` and `CriteriaDelete` Are Not Managed Entity Updates

The Criteria API gives type-safe query construction without **changing bulk DML semantics**.

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaUpdate<Product> update =
        cb.createCriteriaUpdate(Product.class);

Root<Product> product = update.from(Product.class);

update.set("price", new BigDecimal("199.00"));
update.where(
        cb.equal(
                product.get("status"),
                ProductStatus.ACTIVE
        )
);

int changed = em.createQuery(update).executeUpdate();
~~~

Even though it calls `createCriteriaUpdate(Product.class)`, this command does not instantiate a managed Product for each row. It does not trigger Envers `MOD` for each updated Product.

Similarly:

~~~java
CriteriaDelete<Product> delete =
        cb.createCriteriaDelete(Product.class);

Root<Product> root = delete.from(Product.class);

delete.where(
        cb.equal(
                root.get("status"),
                ProductStatus.ARCHIVED
        )
);

int deleted = em.createQuery(delete).executeUpdate();
~~~

This is a bulk DELETE, not an `em.remove(product)` loop.

### 5.1. API Comparison

| Operation | Goes Through Entity Lifecycle Events? | Per-Entity Envers Revisions? |
| --- | --- | --- |
| `em.persist(entity)` | Yes, per lifecycle | Possibly when `@Audited` |
| Modify managed entity then flush | Yes, when actually UPDATED | Possibly |
| `em.remove(entity)` | Yes, per lifecycle | Possibly |
| HQL/JPQL bulk UPDATE | No per-row | **No** |
| HQL/JPQL bulk DELETE | No per-row | **No** |
| `CriteriaUpdate`/`CriteriaDelete` | No per-row | **No** |
| Native SQL/JDBC | No matching entity events | **No** |

"Possibly" for managed operations also depends on mapping, change detection, event registration, flush, and transaction commit.

## 6. Bulk DELETE Also Leaves Deletion Traces Missing

Example:

~~~java
@Transactional
public int purgeArchived() {
    return em.createQuery(
            "delete from Product p where p.status = :status"
        )
        .setParameter("status", ProductStatus.ARCHIVED)
        .executeUpdate();
}
~~~

After commit, the database no longer has those rows. Yet Envers does not automatically record `RevisionType.DEL` for each bulk-deleted Product.

Consequences:

- `AuditReader` may lack an appropriate deletion event.
- The history timeline does not explain why the entity disappeared.
- Historical state lookups at revisions after the direct delete may keep resolving the old audit row, giving the impression the entity still exists.
- It is impossible to know from Envers which actor performed the deletion without another audit source.

### 6.1. ORM Cascades and Callbacks Are Also Skipped

Bulk DELETE is not equivalent to calling `em.remove` on each entity:

- `CascadeType.REMOVE` and `orphanRemoval` do not execute per entity like managed removal.
- `@PreRemove`/`@PostRemove` do not execute per affected entity.
- Bean Validation pre-remove groups, if configured, do not execute per entity.
- Envers does not create corresponding delete audit events.

If the DB has `ON DELETE CASCADE`, the database may delete child rows, yet that **does not create Envers DEL revisions for child entities**.

At the same time, if an FK blocks deletion, bulk DELETE will fail; database constraints are still enforced.

## 7. Native SQL via EntityManager Still Bypasses Envers Entity Events

A direct SQL statement:

~~~java
@Transactional
public int updatePriceNative(
        Long productId,
        BigDecimal newPrice
) {
    return em.createNativeQuery(
            """
            update products
            set price = :price
            where id = :id
            """
        )
        .setParameter("price", newPrice)
        .setParameter("id", productId)
        .executeUpdate();
}
~~~

Even when executed through `EntityManager` inside `@Transactional`, this is not a managed entity UPDATE. There is no mechanism for Envers to automatically create a MOD revision for that Product.

The same applies to Hibernate Session mutation APIs:

~~~java
Session session = em.unwrap(Session.class);

int changed = session.createMutationQuery(
        "update Product p set p.price = :newPrice where p.id = :id"
    )
    .setParameter("newPrice", newPrice)
    .setParameter("id", productId)
    .executeUpdate();
~~~

and to Spring JDBC:

~~~java
jdbcTemplate.update(
        "update products set price = ? where id = ?",
        newPrice,
        productId
);
~~~

**The deciding factor is not whether the API is named `EntityManager` or `Session`, but whether it passes through Hibernate's event-driven entity lifecycle.**

### 7.1. Transactional SQL Does Not Equal Transactional Auditing

Native SQL still commits or rolls back with the database transaction. Yet if Envers is never invoked, there are no audit rows to roll back or commit.

- **Atomicity:** a set of SQL operations commits/rolls back together.
- **Audit completeness:** every tracked change has a historical record.

These are two different properties. Having atomicity does not automatically yield audit completeness.

## 8. Spring Data JPA `@Modifying`: Flush/Clear Does Not Create Revisions

~~~java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Query("""
        update Product p
        set p.price = p.price * :factor
        where p.status = :status
        """)
    int increasePrices(
            @Param("status") ProductStatus status,
            @Param("factor") BigDecimal factor
    );
}
~~~

In this statement:

- `@Modifying` marks this as a modifying query.
- `flushAutomatically=true` flushes pending changes before running bulk SQL per Spring Data mechanics.
- `clearAutomatically=true` clears managed state after the query to avoid certain stale values in L1.
- **No flag converts a bulk UPDATE into audited entity events.**

A repository deleting via:

~~~java
@Modifying
@Query("delete from Product p where p.status = :status")
int deleteByStatus(
        @Param("status") ProductStatus status
);
~~~

is also a bulk delete. Distinguish it from code loading entities and calling `delete(entity)`/`remove(entity)` within the transaction. Certain repository methods are translated by Spring Data into entity-by-entity operations in specific scenarios, whereas the JPQL `@Modifying` delete above is clearly bulk. **Never guess audit semantics from repository method names alone; know the execution path.**

## 9. Actors Outside Hibernate Have No Envers Listeners

Suppose a DBA runs:

~~~sql
update products
set price = 170.00
where id = 42;
~~~

Or an ETL process runs:

~~~sql
delete from products
where status = 'ARCHIVED';
~~~

Envers inside the application JVM never receives these per-entity change events. Change sources to watch:

- Database administration scripts.
- Stored procedures.
- Triggers modifying other tables.
- Import jobs using JDBC or native drivers.
- Flyway/Liquibase data migrations.
- Legacy applications sharing the DB connection.
- Microservices sharing a database.
- Custom batch loaders.

Envers does not know the actor, reason, or old/new values of these commands. If the system must audit all writers, consider database observation mechanisms like triggers/CDC, or force every writer through a single audited API/boundary.

## 10. Timeline Example: Gap Between Two Revisions

Suppose Product ID 42 goes through three steps:

| Time | Operation | Actual DB Price After Commit | Envers Record |
| --- | --- | ---: | --- |
| T1 | `em.persist(product)` | 100 | REV 10, ADD, price 100 |
| T2 | Bulk HQL UPDATE | 130 | **No MOD revision** |
| T3 | Managed entity UPDATE | 140 | REV 12, MOD, price 140 |

REV 10 and REV 12 are hypothetical illustrative numbers, not necessarily consecutive.

### 10.1. What History Envers Sees

~~~text
REV 10: Product 42, price=100
REV 12: Product 42, price=140
~~~

The price 130 existed in the database after T2 yet **is absent from the audit timeline**. If a UI feature shows "price changed from 100 to 140", that conclusion misses the intermediate change to 130.

### 10.2. Bulk DELETE Case

~~~text
T1: Managed INSERT Product 42 -> Envers ADD
T2: Bulk DELETE Product 42 -> database no longer has row
T3: No Envers DEL event for bulk DELETE
~~~

A later `AuditReader` lookup at a subsequent revision may still rely on the audited state before deletion, because no DEL revision closed the entity's history in Envers's model. This is especially dangerous when the application needs to prove "who deleted the record".

### 10.3. Subsequent Edits Do Not Recover Lost History

If direct SQL changed price 100 → 130 → 110, and later a managed update set it to 140, Envers cannot deduce that 130 and 110 ever existed. The new revision reflects only the event observed at the new point in time.

**A transition unrecorded when it occurred generally cannot be faithfully reconstructed from the final state.**

## 11. Reading Audits with AuditReader

Envers provides `AuditReader`:

~~~java
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

AuditReader reader =
        AuditReaderFactory.get(entityManager);

List<Number> revisions =
        reader.getRevisions(Product.class, 42L);

for (Number revision : revisions) {
    Product snapshot =
            reader.find(Product.class, 42L, revision);

    System.out.println(
            "REV=" + revision +
            ", price=" + snapshot.getPrice()
    );
}
~~~

If Product went through the scenario above, the revision list contains only audited changes Envers received. No revision magically appears for the bulk UPDATE.

### 11.1. `AuditReader` As-Of Is Not a Live Database State Query

~~~java
Product current =
        entityManager.find(Product.class, 42L);

Product historical =
        reader.find(Product.class, 42L, revisionNumber);
~~~

`current` is the entity state from the current persistence context/database; `historical` is reconstructed from audit rows per revision semantics. When unaudited direct SQL occurs, the two results can legitimately differ by mechanism while **failing the application's promise of complete history**.

`reader.find(...)` at a revision where Product had no change typically uses the nearest matching audit record at or before that revision (plus deletion markers if present). It does not ask the live database "was there an unaudited SQL update between two revisions?".

## 12. Bulk DML Makes Managed Entities in L1 Stale

Another bug can appear right inside the same transaction:

~~~java
@Transactional
public void mixedOperation(Long id) {
    Product product = em.find(Product.class, id);

    BigDecimal before = product.getPrice();

    em.createQuery(
            "update Product p set p.price = :price where p.id = :id"
        )
        .setParameter("price", new BigDecimal("150.00"))
        .setParameter("id", id)
        .executeUpdate();

    BigDecimal after = product.getPrice();

    // after may still equal before:
    // bulk SQL does not automatically update managed objects.
}
~~~

The L1 Persistence Context holds the Product instance and loaded snapshot from before the bulk query. SQL updated the database without updating the managed Java object.

If code continues modifying Product in the same context, Hibernate may emit an UPDATE from stale state, leading to lost updates or optimistic locking conflicts depending on mapping/versioning.

### 12.1. Flush Before, Clear After When Bulk Is Truly Needed

~~~java
@Transactional
public int runBulkAndClear(BigDecimal newPrice) {
    em.flush();

    int changed = em.createQuery(
            "update Product p set p.price = :price " +
            "where p.status = :status"
        )
        .setParameter("price", newPrice)
        .setParameter("status", ProductStatus.ACTIVE)
        .executeUpdate();

    em.clear();

    return changed;
}
~~~

- `flush()` synchronizes pending managed changes before the bulk statement.
- The bulk mutation updates the database.
- `clear()` detaches managed entities so subsequent loads do not use stale L1 state.

However, **none of those steps create Envers audit rows for the bulk mutation**. Flushing may audit earlier managed updates, without turning bulk SQL into per-entity events.

### 12.2. Refresh Does Not Restore Revisions

~~~java
em.refresh(product);
~~~

`refresh` reloads the managed object's state per persistence semantics. It does not record transitions that occurred outside Envers. Moreover, refresh can overwrite local unflushed changes, so never call it blindly.

## 13. `@Version` and Bulk Updates Are a Separate Concern

Entity:

~~~java
@Version
private long version;
~~~

Managed entity updates typically use optimistic locking to check the prior version before writing. Standard bulk JPQL/HQL UPDATEs **do not execute optimistic version checks like per-managed-entity updates**.

~~~java
em.createQuery(
        "update Product p set p.price = :price " +
        "where p.status = :status"
    )
    .setParameter("price", newPrice)
    .setParameter("status", ProductStatus.ACTIVE)
    .executeUpdate();
~~~

This statement does not automatically carry per-Product version predicates/checks. It can make stale L1 state and the version column inconsistent with application expectations.

### 13.1. Hibernate HQL `update versioned`

Hibernate has an HQL extension:

~~~java
em.createQuery(
        """
        update versioned Product p
        set p.price = :price
        where p.status = :status
        """
    )
    .setParameter("price", newPrice)
    .setParameter("status", ProductStatus.ACTIVE)
    .executeUpdate();
~~~

This mechanism increments the version on bulk UPDATE where supported by Hibernate/version mapping; it is not standard JPQL. Even with version increments, it **does not emit Envers MOD entity events** for each affected row.

### 13.2. Native SQL with Expected Version

~~~sql
update products
set price = :newPrice,
    version = version + 1
where id = :id
  and version = :expectedVersion;
~~~

Checking affected row count = 1 confirms the version has not changed. This is an optimistic concurrency technique for direct SQL, **not an audit history mechanism**.

In short:

- **Optimistic versioning** guards against certain concurrent write conflicts.
- **Envers auditing** records entity change history.
- A bulk mutation can perform versioning while still producing zero Envers revisions.

## 14. Other ORM Features Also Bypassed by Bulk DML

| Mechanism | Managed Entity Path | Bulk/Native DML |
| --- | --- | --- |
| Dirty checking | Yes | Not per-row |
| `@PreUpdate`/`@PostUpdate` | Per lifecycle | Not per-row |
| `@PreRemove`/`@PostRemove` | Per lifecycle | Not per-row |
| Envers listeners | Yes for audited events | Not per-row |
| Jakarta Bean Validation lifecycle | Per configured events | Does not validate each entity |
| `CascadeType.REMOVE`/`orphanRemoval` | Per mapped removal | Does not run like managed removal |
| `@Version` optimistic checks | Per ORM managed updates | Must handle manually/via extension |
| L1 managed state | Tracks changes | Can become stale |
| Database FK/UNIQUE/CHECK | Enforced | **Still enforced** |
| DB transaction rollback | Works | **Works** if same transaction |
| Query/L2 cache invalidation | Per ORM machinery | May occur per mutation/synchronization |
| Per-row Envers revisions | When matching event audited | **Not automatic** |

Do not confuse database constraints and transactions continuing to work with callbacks/Envers also being invoked. These features operate at different layers.

### 14.1. Database Constraints Do Not Create Revisions

A `CHECK(price >= 0)` can block a bulk update writing a negative price. Yet if a bulk update validly changes 100 to 130, the database has no reason to write an Envers revision merely because the constraint passed.

## 15. Cache Invalidation Does Not Turn Bulk SQL into Audited Events

Hibernate can automatically synchronize or invalidate certain L2/query cache regions around HQL bulk mutations. Native SQL may need query space/synchronization hints in some APIs.

Even when cache state stays consistent, Envers can still lack revisions.

- Cache invalidation answers: "is cached data still valid?"
- Audit events answer: "what changed on which entity, at which revision?"
- SQL execution answers: "which statement did the database run?"

Do not use cache hit/miss metrics or SQL logs as direct evidence of audit completeness.

## 16. `StatelessSession` and Throughput-Optimized Write Paths

In Hibernate 6.x, `StatelessSession` provides a way to operate on data without a persistence context/dirty checking like a normal stateful `Session`. It does not share the same entity event model for every operation.

If the application uses `StatelessSession` for high-throughput imports or bulk updates, **do not assume Envers will record revisions identically to managed entity updates**. Verify your specific version/framework integration or design independent auditing.

Broader rule: any API skipping entity lifecycle for throughput must be re-evaluated if business rules rely on Envers listeners.

## 17. Option 1 — Modify Managed Entities Individually to Preserve Envers History

If business rules require Product history via Envers `AuditReader`, the clearest approach is updating via managed entities.

~~~java
@Transactional
public int increasePricesWithEnvers(BigDecimal factor) {
    List<Product> products = em.createQuery(
            "select p from Product p where p.status = :status",
            Product.class
        )
        .setParameter("status", ProductStatus.ACTIVE)
        .getResultList();

    int changed = 0;

    for (Product product : products) {
        BigDecimal adjusted = product.getPrice()
                .multiply(factor)
                .setScale(2, RoundingMode.HALF_UP);

        product.changePrice(adjusted);
        changed++;
    }

    return changed;
}
~~~

This uses `java.math.RoundingMode`. Currency rounding rules must match real domain rules rather than arbitrarily picking `HALF_UP` everywhere.

With managed updates:

- Hibernate knows entity identities and states.
- Dirty checking, `@Version`, and callbacks get to run.
- Envers can create MOD history for every entity actually updated.
- Entity DML and audit DML coordinate inside the transaction.

### 17.1. Costs You Must Accept

Compared to one bulk UPDATE, this approach can:

- Load many entity rows into Java.
- Consume RAM and persistence context tracking.
- Emit many UPDATE statements.
- Emit extra audit INSERT statements.
- Increase transaction duration and lock contention.
- Hit N+1 issues if accessing associations.

This is the practical trade-off between bulk SQL speed and per-entity history requirements.

### 17.2. JDBC Batching Helps Partially

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_updates=true
hibernate.order_inserts=true
~~~

Batching can reduce JDBC round trips for compatible statements, yet does not turn managed entity updates into one HQL bulk statement. Envers still performs event-based auditing.

Effectiveness depends on identifier generation, driver, Dialect, ordering, and cache/flush strategy. Measure in practice instead of promising batching eliminates all auditing cost.

### 17.3. Chunking to Prevent Session Bloat

For many Products, you can:

1. Select IDs via keyset/cursor.
2. Load a bounded batch of entities.
3. Update managed state.
4. Flush/clear after an appropriate batch size.
5. Continue to the next batch.

One giant transaction holds too many objects and locks; many small transactions make the overall operation no longer all-or-nothing. Choose chunk boundaries based on business requirements. Do not commit batch-by-batch if the contract requires the entire change to be atomic.

### 17.4. Flush Is Not Commit

After:

~~~java
em.flush();
em.clear();
~~~

flushed audit INSERTs can still roll back if the transaction fails. Never treat seeing audit SQL in logs as proof the revision committed.

## 18. Option 2 — Keep Bulk DML Yet Write Explicit History

With millions of rows, updating each entity can be too costly. Another solution is using bulk SQL and designing a **dedicated business audit table** written atomically in the same database transaction.

Example:

~~~sql
create table product_price_change_log (
    id bigint generated by default as identity primary key,
    operation_id varchar(100) not null,
    product_id bigint not null,
    old_price numeric(12,2) not null,
    new_price numeric(12,2) not null,
    changed_by varchar(120) not null,
    changed_at timestamp not null
);
~~~

This table **is not Envers `products_AUD`**. It has its own contract for actor, before/after values, and operation ID.

### 18.1. One Transaction Committing Data and Audit Together

~~~text
BEGIN TRANSACTION
  1. Determine the exact set of rows to modify.
  2. Lock/control concurrency per DBMS.
  3. Capture old values and IDs of that set.
  4. UPDATE strictly those identified IDs.
  5. Write audit rows with old/new, actor, operation ID.
  6. Verify row counts and audit data consistency.
COMMIT

On error:
  ROLLBACK both database DML and audit DML.
~~~

For transactions with complex predicates, use a stable affected-set (staging/temporary table or equivalent) to avoid the snapshot SELECT and the UPDATE evaluating predicates over two different row sets.

### 18.2. Single-Row Example with Optimistic Version

Illustrative SQL on a DBMS supporting `FOR UPDATE`:

~~~sql
begin;

select price, version
from products
where id = :id
for update;

-- Application captures old_price and expected_version from locked row.

update products
set price = :new_price,
    version = version + 1
where id = :id
  and version = :expected_version;

-- Proceed only if affected row count equals 1.

insert into product_price_change_log (
    operation_id, product_id, old_price,
    new_price, changed_by, changed_at
) values (
    :operation_id, :id, :old_price,
    :new_price, :actor, current_timestamp
);

commit;
~~~

`old_price`/`version` values must come from the trusted snapshot inside **the same transaction**, not arbitrarily from HTTP requests. This illustrates a custom audit table, not a mechanism for generating Envers revisions.

### 18.3. Why Copying the Same WHERE Clause May Be Unsafe

Suppose:

~~~sql
insert into product_price_change_log (...)
select ...
from products
where status = 'ACTIVE';

update products
set price = price * :factor
where status = 'ACTIVE';
~~~

Under `READ COMMITTED` with concurrent writers, the set of ACTIVE Products can shift between the two SQL statements. A newly inserted or status-changed Product could be UPDATED without appearing in the audit snapshot, or vice versa.

A sound solution stably captures affected IDs, uses appropriate locking/isolation, and UPDATEs **the exact same set** snapshotted. DBMS-specific SQL like CTEs, temp tables, or mutation statements returning affected rows/values can be used after verifying syntax, concurrency semantics, and rollback on the production DBMS.

### 18.4. Two History Systems Do Not Merge Automatically

If managed updates go into `products_AUD` while bulk updates go into `product_price_change_log`, the application has two history sources. Any UI needing a unified timeline needs a clear merging, ordering, correlation ID, and compatibility strategy. Do not call events in a custom log "Envers revisions".

## 19. Why Should You Not `INSERT` Directly into `products_AUD`?

A deceptively simple idea:

~~~sql
-- DO NOT use as an unverified production audit solution.
insert into products_AUD (id, REV, REVTYPE, price, ...)
values (...);
~~~

This is risky because Envers manages much more than a history row:

- Revision metadata and sequence/identifier allocation.
- `ADD`/`MOD`/`DEL` revision types.
- Audit fields and relationship mappings.
- Custom revision entities/listeners holding actor.
- Modified flags if enabled.
- Audit primary keys and foreign keys.
- Default/Validity audit strategy invariants.
- Audit row validity across revisions.
- Multiple audited entities changed in one transaction.

### 19.1. `DefaultAuditStrategy`

Envers typically queries state at a revision using the latest matching audit row. Inserting a row with the wrong revision or missing fields can cause "as-of revision" queries to return wrong state or fail entity mapping.

### 19.2. `ValidityAuditStrategy`

With `ValidityAuditStrategy`, Envers manages revision start and end validity, e.g., via a `REVEND` column depending on config. Creating a new revision requires updating the previous revision's validity end.

Simply INSERTing a new audit row without closing the prior row's end revision causes overlapping or broken validity intervals. Envers queries will no longer interpret the timeline accurately.

### 19.3. Custom Revision Metadata

Example:

~~~java
@RevisionEntity(MyRevisionListener.class)
public class MyRevisionEntity {
    // Revision fields and metadata.
}
~~~

A custom listener can store the actor from the application's security context. An SQL script outside the JVM lacks that listener context and cannot automatically know the business actor.

**If direct SQL must integrate with an Envers schema, it must be a specifically engineered and tested integration for that exact implementation/version**, not a quick-fix INSERT. Usually a separate audit table, trigger, or CDC with a clean contract is easier to operate safely.

## 20. Option 3 — Database Triggers to Observe All DML

When multiple writers modify the same table, database triggers can write audits whether commands come from Hibernate or JDBC:

~~~mermaid
flowchart TD
    W1["Hibernate managed/bulk"] --> DB[("products")]
    W2["JDBC or legacy app"] --> DB
    W3["DBA scripts"] --> DB
    DB --> TR["Database trigger"]
    TR --> H[("DB-managed history table")]
~~~

If the trigger writes inside the same database transaction, when the transaction rolls back, the history write rolls back per DB semantics.

**Advantages:** covers more write paths than Envers; can capture OLD/NEW row values at the DB layer.

**Limitations:**

- Syntax and behavior depend on the DBMS.
- Every row update can add write latency.
- Application actor is not automatically present in the DB session.
- Connection pools can leak session context if not reset.
- Triggers must be version-controlled and tested.
- Can introduce recursion, locking, or maintenance complexity.
- Does not automatically generate Envers-compatible revision history.

If both Envers and triggers maintain two history systems, one managed update may appear in both. Define deduplication and source-of-truth rules if the business expects unified output.

### 20.1. Actor and Correlation ID

To know who edited, a shared database user for the entire app is usually insufficient. You can pass a trusted actor/operation ID into DB transaction context via DBMS mechanisms, provided you:

- Obtain the actor from authenticated server context.
- Never accept raw arbitrary actors from clients.
- Reset session variables before returning JDBC connections to the pool.
- Define clear policies for background jobs and DBA actions.

## 21. Option 4 — Change Data Capture (CDC)

CDC reads the database transaction log (e.g., PostgreSQL WAL or MySQL binlog) to emit change events.

~~~mermaid
flowchart LR
    A["ORM/JDBC/SQL writers"] --> DB[("Database")]
    DB --> LOG["WAL / binlog / change log"]
    LOG --> CDC["CDC connector"]
    CDC --> STREAM["Change event stream"]
    STREAM --> AUDIT["Audit processing"]
~~~

CDC can observe committed row changes even when writers do not use Hibernate Envers.

**However, CDC is not equivalent to Envers:**

- Usually asynchronous with lag.
- A raw change event does not by default carry business reason/actor.
- May require snapshots/backfills for data predating CDC enablement.
- Event delivery must handle duplicates/retries.
- Schema evolution and connector downtime require management.
- Does not automatically write `REVINFO`/`_AUD` under Envers semantics.
- If log retention is too short during an outage, events can be lost.

CDC fits when the requirement is **capturing all database changes**, not just entity events within one JVM.

## 22. Option 5 — Transactional Outbox and Domain Audit Events

For business-level auditing, events can be written in the same data transaction:

~~~text
Transaction:
    UPDATE products per use case
    INSERT outbox(event_id, actor, reason, affected_ids, payload)
    COMMIT

After commit:
    Publisher/CDC reads outbox
    Idempotent consumer stores audit event
~~~

The benefit is expressing intent: "apply discount campaign", "approve inventory adjustment", "data backfill".

Still, an event recording only:

~~~json
{
  "operation": "PRICE_INCREASE",
  "factor": 1.1,
  "affectedCount": 5000
}
~~~

is not enough to reconstruct **before/after prices of each Product** if that is required. If per-row history is needed, the outbox/audit payload or a staging table must store those details.

Outbox also does not automatically capture SQL run by DBAs outside the application. It covers only write paths programmed to emit outbox events.

## 23. Choosing a Solution by Requirement

| Requirement | Suitable Strategy | Risks to Control |
| --- | --- | --- |
| Envers `AuditReader` must give full entity history | Managed entity operations | Performance, large sessions, transaction size |
| Hundreds/thousands of entities need Envers per-row revisions | Managed updates + batching/chunking | Memory and commit boundaries |
| Millions of rows, need per-row before/after | Bulk SQL + transactional audit log | Concurrency, stable IDs, atomicity |
| Any DB writer must be audited | DB triggers or CDC | Actor, schema, latency, cluster operations |
| Need reason/actor/correlation ID | Domain audit events or outbox | Event completeness and idempotency |
| Only need to know a batch ran | Batch operation log | No per-entity history |
| Want one unified timeline across mechanisms | Audit aggregation layer with clear contract | Deduplication, ordering, source of truth |
| Need DB constraints always enforced | PK/FK/UNIQUE/CHECK + transactions | Does not create Envers history automatically |

The first choice question is not "which technology is fastest?" but: **what must be proven about the data that changed?**

## 24. Detecting Gaps Between Envers History and the Database

A reconciliation step can compare current state with an entity's latest audited state.

~~~java
AuditReader reader =
        AuditReaderFactory.get(em);

List<Number> revisions =
        reader.getRevisions(Product.class, productId);

if (!revisions.isEmpty()) {
    Number latest =
            revisions.get(revisions.size() - 1);

    Product history =
            reader.find(Product.class, productId, latest);

    Product current =
            em.find(Product.class, productId);

    // Compare appropriate audited fields.
    // Account for deletion policy and concurrent writes.
}
~~~

### 24.1. Limitations of Reconciliation

- An entity may have been validly deleted with a DEL revision.
- `@NotAudited` fields must not be used to declare an audit mismatch.
- Current objects in L1 may be stale.
- Concurrent transactions cause two sources to be read at different points.
- Lazy associations/relations have their own audit rules.
- **If data went 100 → 130 → 100 via direct SQL, current state still matches latest audited state, yet two transitions were lost.**

Thus reconciliation detects certain discrepancies, **without proving full history was captured or recovering missing history**.

### 24.2. Should You Create "Compensating Revisions"?

If history is missing from an action that already happened, the application can write a reconciliation note or audit event **at detection time** with appropriate confidence metadata.

Do not forge an old Envers revision with timestamps/actors/values the system no longer knows. A new event documenting an audit gap cannot replace the lost actual sequence.

## 25. Observability and Operations

### 25.1. Hibernate SQL Logging

In dev/test:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
~~~

You can inspect SQL against `products` and audit tables. Managed updates typically emit extra audit-related DML, while bulk mutations emit no per-entity audit inserts.

However, Hibernate logs **do not see** SQL run by DBAs or other apps. For system-wide audit requirements, database-level observability is required.

### 25.2. Metrics and Other Logging

Monitor:

- Rows affected by bulk updates/deletes per operation.
- Corresponding audit rows generated by the chosen mechanism.
- Operation/correlation IDs.
- Database audit logs or trigger metrics.
- CDC connector lag and health.
- Outbox retry/dead-letter queues.
- Discrepancies between current state and audited state in reconciliation.

Do not assume audit row count equals SQL statement count. One statement can alter thousands of rows, and one revision can cover multiple audited entity changes.

### 25.3. Protecting Historical Data

Envers stores history, yet does not provide **tamper-proof** guarantees by default:

- Privileged DBAs can edit/delete history tables.
- Audit tables can contain personal/financial data.
- Appropriate retention, encryption, access controls, and backups are needed.
- If tamper-resistance is mandatory, consider immutable log storage, signing/reconciliation, or specialized infrastructure.
- If data must be erased under security/privacy policies, include audit tables and downstream copies.

Never claim a system is compliant merely because entities have `@Audited`.

## 26. Testing Audited Write Paths

A unit test on an entity class does not prove Envers listeners actually write to the DB. You need integration tests with real Hibernate Envers, datasource, and transaction boundaries.

### 26.1. Baseline: Managed INSERT and UPDATE

~~~java
// Transaction A:
em.persist(Product.create(
        42L,
        "Sample",
        new BigDecimal("100.00"),
        ProductStatus.ACTIVE
));
// Commit A.

// Transaction B:
Product product = em.find(Product.class, 42L);
product.changePrice(new BigDecimal("120.00"));
// Commit B.

// Transaction C:
AuditReader reader = AuditReaderFactory.get(em);
List<Number> revisions =
        reader.getRevisions(Product.class, 42L);
// Expect ADD and MOD revisions accordingly.
~~~

The example is pseudo-flow; the `Product.create` factory and transaction setup must be implemented in the project. Use a fresh EntityManager across steps to observe committed state.

### 26.2. Bulk UPDATE: DB Changes, Revision Count Unchanged

~~~java
// Transaction D:
int affected = em.createQuery(
        "update Product p set p.price = :price where p.id = :id"
    )
    .setParameter("price", new BigDecimal("150.00"))
    .setParameter("id", 42L)
    .executeUpdate();
// Commit D.

// Transaction E, fresh EntityManager:
Product current =
        em.find(Product.class, 42L);

List<Number> laterRevisions =
        AuditReaderFactory.get(em)
            .getRevisions(Product.class, 42L);
~~~

Without an extra audit mechanism:

- `current.getPrice()` is 150.
- The revision list has no new revision from the bulk UPDATE.
- The latest historical value remains 120.

This is a direct demonstration of the limitation, better than merely reading SQL logs.

### 26.3. Native SQL

Repeat with:

~~~java
em.createNativeQuery(
        "update products set price = :price where id = :id"
    )
    .setParameter("price", new BigDecimal("170.00"))
    .setParameter("id", 42L)
    .executeUpdate();
~~~

Verify database state changes while Envers revisions do not increase for this SQL statement.

### 26.4. Bulk DELETE

~~~java
em.createQuery(
        "delete from Product p where p.id = :id"
    )
    .setParameter("id", 42L)
    .executeUpdate();
~~~

Check:

- Row is deleted from the base table.
- No Envers DEL revision from the bulk DELETE.
- What state `AuditReader` returns as-of.
- DB FK/cascade behavior.

Never run tests on shared databases or real production data.

### 26.5. Testing Concurrency and L1

- Load Product in EntityManager A.
- Run bulk UPDATE in another transaction.
- Re-read in A to observe stale state.
- Test `@Version`, conflicts, and flush/clear behavior.
- Ensure each transaction uses an appropriate context.
- Use barriers/latches to coordinate rather than timing-sensitive `Thread.sleep`.

### 26.6. Testing Custom Bulk Audit/Triggers/CDC

If an alternative audit mechanism is built, verify:

1. Every affected row gets an audit record per contract.
2. Before/after values are genuine.
3. Actor and operation ID are reliable.
4. Rollbacks leave no fake history behind.
5. Retries do not create duplicate logical events.
6. Concurrent writers neither lose nor duplicate audit rows.
7. Bulk DELETE and DB cascades have complete history.
8. Schema evolution does not break history readers.
9. Audit retention/access control is appropriate.
10. CDC lag/outbox retries are monitored.

## 27. Common Misconceptions

| Claim | Why Is It Wrong? |
| --- | --- |
| "With `@Audited`, all SQL is audited" | Annotation applies to ORM lifecycle events, not SQL outside Envers |
| "Hibernate HQL UPDATE still calls Envers" | Bulk HQL bypasses per-entity events |
| "`CriteriaUpdate` is type-safe so `@PreUpdate` runs" | Query-building type safety does not alter event semantics |
| "`@Modifying(clearAutomatically=true)` fixes history" | Only helps prevent stale managed state |
| "Flushing before bulk audits the bulk query" | Flush audits pending managed changes, not the subsequent bulk SQL mutation |
| "Refreshing after bulk creates a revision" | Refresh reads state; it does not recreate past events |
| "`update versioned` means Envers is invoked" | Version increment is not an audit revision |
| "DB `ON DELETE CASCADE` creates DEL revisions for children" | Database cascades do not emit Hibernate entity events |
| "Cache invalidation means Envers also handles it" | Caching and auditing are two separate mechanisms |
| "One final revision is enough to deduce all edits" | Without old/new transition records, edits cannot be reconstructed |
| "Just INSERTing a row into `_AUD` manually is enough" | Revision strategy, metadata, and relationships are complex |
| "Latest audited state equals live state means nothing is missing" | Multiple transitions could have occurred and reverted to the old price |
| "CDC always has business actors" | Raw DB changes do not automatically know authenticated app users |
| "An audit log inside the DB is immutable" | High-privilege accounts can edit/delete without dedicated protections |

## 28. Safe Process for Choosing a Write Path

1. **Identify entities/tables whose history must be preserved.**
2. **Clarify granularity:** per-entity revision, per-DB-row change, or per-business-operation.
3. **Inspect mutation API:** managed entity vs. bulk/native SQL.
4. **If full `AuditReader` history is mandatory, prefer managed updates.**
5. **If high-throughput bulk is needed, design a transactional audit table or DB-level capture.**
6. **Ensure before/after state and affected IDs are captured stably under concurrency.**
7. **Do not manually INSERT into `_AUD` without deeply tested integration.**
8. **Distinguish cache invalidation, optimistic versioning, and auditing.**
9. **Handle stale Persistence Contexts after bulk DML.**
10. **Add DB constraints for invariants that cannot rely on ORM listeners alone.**
11. **Source actor/reason/operation ID from trusted authorities.**
12. **Govern write paths from DBAs, ETL, migrations, and external services.**
13. **Write integration tests proving both database changes and history records.**
14. **Monitor gaps, CDC lag, audit storage, and access control.**
15. **Evaluate retention, privacy, and tamper resistance of history.**

## 29. Practice Exercises

### Exercise 1 — Comparing Two Ways to Change Price

~~~java
Product p = em.find(Product.class, 42L);
p.changePrice(new BigDecimal("150.00"));
~~~

and:

~~~java
em.createQuery(
        "update Product p set p.price = :price where p.id = :id"
    )
    .setParameter("price", new BigDecimal("150.00"))
    .setParameter("id", 42L)
    .executeUpdate();
~~~

Which path can create an Envers MOD revision and why?

### Exercise 2 — History Gap

Product had price 100 at REV 10. A bulk UPDATE sets price to 130. Later a managed UPDATE sets price to 140 at REV 12. Which prices can `AuditReader` display? Why is 130 missing?

### Exercise 3 — Bulk DELETE

A Spring Data repository uses `@Modifying @Query("delete from Product ...")`. What must be checked if the business requires knowing who deleted each Product?

### Exercise 4 — Stale State

An EntityManager loads Product priced at 100, a bulk UPDATE sets DB price to 120, then Java reads `product.getPrice()`. Why might it still return 100? What does `clear()` solve, and does it solve auditing?

### Exercise 5 — Optimistic Locking

An HQL `update versioned Product ...` can change version. Does that imply Envers gets a MOD revision? Why or why not?

### Exercise 6 — Triggers

Three applications edit the `products` table, only one using Hibernate. If every UPDATE must be logged, compare Envers with database triggers and discuss actor/trust issues.

### Exercise 7 — CDC

CDC reads the transaction log from the DB. Can it detect DBA SQL changes? Why might a raw CDC event fail to record business reasons?

### Exercise 8 — Dedicated Audit Table

Design a bulk price update with table `product_price_change_log`. How do you ensure the set of UPDATED IDs matches the exact set whose old values were captured inside a transaction with concurrent writers?

### Exercise 9 — Writing `products_AUD` Manually

Why should you not manually INSERT a `products_AUD` row with only `REV` and price? When `ValidityAuditStrategy` is enabled, what extra validity details matter?

### Exercise 10 — Reconciliation

Latest audited price equals current price. Is that enough to prove no revision is missing? Give an example where price changed and returned to the original price via direct SQL.

### Exercise 11 — Audit Completeness Test

Describe an integration test creating a Product via ORM, bulk UPDATing via HQL, and checking both the base table and `AuditReader.getRevisions`. What are expected results?

### Exercise 12 — Performance Trade-Off

A job must update prices of millions of Products. If per-entity Envers history is mandatory, what mechanisms optimize managed updates? If switching to bulk SQL, which new audit requirements must be explicitly implemented?

**Hints:** (1) managed event path; (2) 100 and 140, no 130; (3) DEL revision or alternative audit; (4) stale L1, clear does not retroactively audit; (5) distinct mechanisms; (6) triggers see all DB writes, actor needs enrichment; (7) yes, yet lacks business reason automatically; (8) stable staging/locking/isolation; (9) revision metadata/validity ranges; (10) 100 → 130 → 100; (11) live state changed, Envers revision count unchanged; (12) batching/chunking or explicit transactional audit.

## 30. References

- [Hibernate ORM 6.6 User Guide — Envers](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#envers): audited entities, revision metadata, audit strategies, and queries.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): bulk DML, persistence context, entity lifecycle, flushing, and versioning.
- [Hibernate ORM 6.6 HQL Reference](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/Hibernate_Query_Language.html): UPDATE/DELETE mutation queries and `update versioned` extension.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): JPQL bulk operations, CriteriaUpdate/Delete, lifecycle callbacks, and optimistic locking.
- [Spring Data JPA Reference — Modifying Queries](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html): `@Modifying`, `flushAutomatically`, and `clearAutomatically`.
- [Debezium Documentation](https://debezium.io/documentation/): CDC from transaction logs and event-stream processing.

**Conclusion:** Envers records history through **audited entity lifecycle events**, without automatically capturing every change in the database. Bulk HQL/JPQL/Criteria DML, native SQL, JDBC, and external writers can update or delete rows without creating ADD/MOD/DEL revisions; they can also skip callbacks, validation, and optimistic checks while leaving Persistence Contexts stale. If per-entity Envers history is needed, use managed entity updates and tune batching/chunking. If large-scale bulk DML is required, design transactional auditing or DB triggers/CDC/outbox with clear contracts, verifying actor, affected rows, and concurrency. Do not patch gaps by writing incomplete rows into `_AUD`. Transitions unrecorded when they occurred generally cannot be faithfully reconstructed from the final state alone.
