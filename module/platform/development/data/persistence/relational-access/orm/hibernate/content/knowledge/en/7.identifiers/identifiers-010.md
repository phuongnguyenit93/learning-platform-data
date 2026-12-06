# Identifier Assignment Timing and Its Impact on Batching and `equals` in Hibernate ORM

In Hibernate ORM, an entity's identifier is typically declared with `@Id` and can be assigned manually or generated automatically via `@GeneratedValue`. However, **not every ID generation strategy populates an entity's ID at the same point in time**. This difference affects when Hibernate must execute SQL, whether `INSERT` statements can be grouped into JDBC batches, and how `equals()`/`hashCode()` should be written for the entity.

Consider this scenario:

```java
PurchaseOrder order = new PurchaseOrder("PO-2026-001");

System.out.println(order.getId()); // May currently be null.
entityManager.persist(order);
System.out.println(order.getId()); // When does the ID become available?
```

The answer depends on the **generator type**, **Hibernate configuration**, **transaction state**, and sometimes **flush timing**. Even after Hibernate populates `order.id`, that does not mean the data has been committed.

This lesson analyzes those differences and presents safe design patterns for Java applications using Hibernate.

## 1. Three Milestones That Must Be Distinguished

When creating an entity with an auto-generated ID, there are at least three separate events:

1. **The entity receives its ID value in Java memory.**
2. **The `INSERT` statement is sent to the database.**
3. **The transaction containing that `INSERT` commits successfully.**

Simple conceptual lifecycle:

```text
new Entity()
    |
    | id may be null
    v
persist(entity)
    |
    | Hibernate may allocate the ID here
    | (depending on strategy)
    v
flush()
    |
    | SQL INSERT executes if not executed earlier
    v
commit()
    |
    | Database confirms transaction succeeded
    v
Row is committed
```

The diagram above is a **conceptual flow**, not a promise that every ID is assigned at `persist()` or every `INSERT` waits until `flush()`. With `IDENTITY`, Hibernate usually must insert early to obtain the ID. With `SEQUENCE`, Hibernate typically knows the ID **before** inserting.

| Event | Could the ID Already Exist? | Row Inserted? | Committed? |
|---|---|---|---|
| Right after `new` | Manual assignment: yes; auto-generated: usually not yet | No | No |
| After `persist` | Depends on generator and execution timing | Possibly not yet, or already inserted early | No, if transaction is still open |
| After successful `flush` | Normally yes | Pending inserts have been sent to the DB | No, if transaction has not committed |
| After successful `commit` | Yes, if write succeeded | Executed | Yes |

**Core point:** `id != null` does not prove the row exists in the database as committed data. An ID can be issued before `INSERT`, and a transaction can roll back after an ID was assigned.

## 2. Common Identifier Generation Strategies

Jakarta Persistence defines `GenerationType` values such as `AUTO`, `IDENTITY`, `SEQUENCE`, `TABLE`, and, in supporting versions, `UUID`. Hibernate also provides its own generators and allocation optimizers.

| Strategy | ID Source | Typical Time ID Is Known | Notable Impact on Insert Batching |
|---|---|---|---|
| **Manual assignment** | Application code sets it before `persist` | Before `persist` | Hibernate knows ID before insert; batching works when other conditions align |
| **`SEQUENCE`** | Database sequence, optionally paired with range-allocating optimizer | Usually at `persist`, before insert | Favorable for JDBC insert batching |
| **`IDENTITY`** | Identity/auto-increment column when database inserts row | Usually after executing insert to receive generated key | Hibernate normally does not group `IDENTITY` entity inserts into JDBC batches |
| **`TABLE`** | Table storing generator counter state | Can be obtained before entity insert | ID known early, though generator table incurs extra queries and lock contention |
| **`UUID`** | Provider-supplied UUID generator | Usually created on the application side before insert | ID known early; batching depends on configuration |
| **`AUTO`** | Hibernate/provider selects based on ID type and dialect | Depends on the actual chosen strategy | Cannot conclude until the chosen generator is known |

This table reflects **typical Hibernate behavior**, not an API guarantee that `persist()` populates the ID instantaneously in every scenario. In particular, `IDENTITY` has deferred/delayed insert cases depending on transaction environment and version.

### 2.1. Manual ID Assignment

Entity with an application-assigned ID:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class ExternalDocument {
    @Id
    private String id;

    private String title;

    protected ExternalDocument() {
    }

    public ExternalDocument(String id, String title) {
        this.id = id;
        this.title = title;
    }

    public String getId() {
        return id;
    }
}
```

Usage:

```java
ExternalDocument document =
    new ExternalDocument("DOC-01", "User Guide");

entityManager.persist(document);
// document.getId() already has a value before persist.
```

Without `@GeneratedValue`, the **application is responsible** for creating valid, unique IDs within table constraints. Hibernate does not automatically prevent two processes from generating identical values.

If the ID is a mutable business code, using it directly as primary key and basis for `equals` causes problems. Evaluate code immutability and unique constraints carefully.

### 2.2. `SEQUENCE`: Knowing the ID Before Insert

Example entity:

```java
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_seq_generator"
    )
    @SequenceGenerator(
        name = "purchase_order_seq_generator",
        sequenceName = "purchase_order_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, length = 80)
    private String referenceCode;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String referenceCode) {
        this.referenceCode = referenceCode;
    }

    public Long getId() {
        return id;
    }
}
```

Hibernate typically needs a sequence value, or an unused ID from an already allocated range, to populate `id` when the entity is passed to `persist`. Because the ID is known before the `INSERT` statement, Hibernate is free to **defer the insert until flush**.

Illustrative flow:

```text
Java                            Hibernate                  Database
 |                                  |                          |
 | persist(order)                   |                          |
 |--------------------------------->|                          |
 |                                  | nextval(sequence) [if needed]
 |                                  |------------------------->|
 |                                  |<-------------------------|
 |                                  | assign order.id          |
 |<---------------------------------|                          |
 |                                  |                          |
 | flush/commit                     |                          |
 |--------------------------------->| INSERT ... id=?          |
 |                                  |------------------------->|
 |                                  |                          |
```

If Hibernate still has IDs in its allocated pool, it does not necessarily have to call `nextval` for every entity.

This is why `SEQUENCE` usually fits bulk inserts well when the database supports sequences and Hibernate is configured properly.

### 2.3. `IDENTITY`: ID Produced by the Insert

Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

In many databases, the ID is created by an identity or auto-increment column when the row is inserted. Hibernate normally needs to execute `INSERT` to obtain the generated key:

```text
persist(order)
    |
    v
Hibernate needs ID
    |
    v
INSERT INTO purchase_orders (...) VALUES (...)
    |
    v
Database generates id = 501
    |
    v
JDBC returns generated key
    |
    v
Hibernate sets order.id = 501
```

Inside an active transaction, Hibernate usually executes early inserts for `IDENTITY` to learn the primary key. Yet there are cases where the provider defers the insert—for instance, certain calls outside an active transaction or depending on Hibernate's delayed identity insertion handling.

Therefore, never build logic strictly depending on the claim "after `persist()`, `IDENTITY` is always non-null". Rely on persistence contracts and verify runtime behavior for your version.

A common misconception is "early insert means early commit". **False.** `INSERT` can run inside an uncommitted transaction; the transaction can still roll back.

### 2.4. `TABLE`: Issuing Numbers from a Generator Table

`GenerationType.TABLE` uses a table to manage ID allocation state instead of a dedicated database sequence. Hibernate accesses the generator table, typically using concurrency-coordinated operations, before obtaining a value for the entity.

The advantage is applicability in environments lacking sequence support. The drawback is extra database operations and potential contention hotspots when multiple threads/instances request IDs concurrently. If the database supports sequences well, `SEQUENCE` is usually the natural choice for high insert throughput.

### 2.5. UUID: No Waiting for Database Number Generation

Jakarta Persistence versions supporting `GenerationType.UUID` let the provider create UUID identifiers. Example:

```java
import java.util.UUID;
import jakarta.persistence.*;

@Entity
public class EventRecord {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false)
    private String eventType;

    protected EventRecord() {
    }
}
```

When Hibernate generates UUIDs in the application, IDs are usually determined before `INSERT`. Thus, insert batching is not blocked by waiting for database identity keys like `IDENTITY`.

However, physical UUID storage (`UUID`, `BINARY`, `VARCHAR`...) depends on mapping and dialect. UUIDs are not inherently superior to sequences: evaluate index size, key distribution, searchability, security, and system requirements.

## 3. When Do `persist()`, `flush()`, and `commit()` Actually Execute SQL?

Suppose code manages transactions with `EntityManager` in a resource-local environment:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    PurchaseOrder order = new PurchaseOrder("PO-100");
    System.out.println("Before persist: " + order.getId());

    em.persist(order);
    System.out.println("After persist: " + order.getId());

    em.flush();
    System.out.println("After flush: " + order.getId());

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

With typical `SEQUENCE`, the ID value usually appears after `persist`; Hibernate may execute `INSERT` only at flush. With `IDENTITY`, Hibernate usually must `INSERT` early to fetch the ID, so `After persist` generally shows a value inside an active transaction.

In Jakarta Persistence, `persist` makes a new entity **managed**; it does not imply SQL is sent immediately. `flush` synchronizes pending persistence context changes to the database, yet still **does not commit** the transaction.

### Rollback After ID Assignment

Example:

```java
tx.begin();

PurchaseOrder order = new PurchaseOrder("PO-ROLLBACK");
em.persist(order);

Long generatedId = order.getId(); // May already have a value.

tx.rollback();
```

`generatedId` may already have been fetched from a sequence or generated key. After rollback, the row **is not committed**, yet the Java object's field value does not necessarily revert to `null`.

Therefore:

- Never use `id != null` to decide "the order was saved successfully".
- Never use `id == null` as the sole check for "the object has never touched persistence".
- After rollback, reset the state of the persistence context and objects per proper workflows; usually discard the failed unit of work and open a new one if retrying.
- If a sequence issued a value, normal rollbacks do not return that value to the sequence; ID gaps are normal.

## 4. Why Does ID Timing Affect JDBC Batching?

**JDBC batching** allows Hibernate to group multiple SQL statements of matching shape and send them through JDBC in a batch, reducing database round trips. This optimizes SQL execution without changing the number of rows inserted.

Suppose you need to save 1,000 new entities.

### 4.1. With `SEQUENCE`

Hibernate can:

1. Fetch IDs from the sequence or an already allocated ID range.
2. Put entities into the managed state and queue insert operations.
3. At flush, group compatible `INSERT` statements into JDBC batches.

Conceptually:

```text
persist(A) -> ID 101, insert queued
persist(B) -> ID 102, insert queued
persist(C) -> ID 103, insert queued
...
flush()
    -> batch INSERT A, B, C, ...
```

Example Hibernate configuration:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
```

- `hibernate.jdbc.batch_size` sets the maximum number of statements in one JDBC batch per Hibernate config.
- `hibernate.order_inserts` lets Hibernate sort inserts to increase batching opportunities, though sorting carries its own cost and should be benchmarked.

`@SequenceGenerator(allocationSize = 50)` also reduces sequence fetches, though that is **a separate optimization** from JDBC insert batching.

### 4.2. With `IDENTITY`

To learn entity A's ID, Hibernate typically must insert A and retrieve its generated key. For entity B, the same repeats.

```text
persist(A) -> INSERT A -> DB generates ID 501 -> Hibernate receives ID
persist(B) -> INSERT B -> DB generates ID 502 -> Hibernate receives ID
persist(C) -> INSERT C -> DB generates ID 503 -> Hibernate receives ID
```

Because an ID must be returned after each insert, Hibernate ORM normally **disables JDBC insert batching for entities using identity identifier generation**. Other entities in the same transaction may still be batched if mappings and SQL ordering permit.

That does not mean a database cannot support batch inserts or `INSERT ... RETURNING` via another mechanism; it is a limitation/behavior of **standard IDENTITY generation in Hibernate ORM**, not a universal law across all data-access libraries or database engines.

### 4.3. Comparing Both Timelines

```text
SEQUENCE (ID known before INSERT)
    persist A -- ID A --+
    persist B -- ID B --+--> flush --> JDBC batch INSERT
    persist C -- ID C --+

IDENTITY (ID comes from INSERT)
    persist A --> INSERT A --> ID A
    persist B --> INSERT B --> ID B
    persist C --> INSERT C --> ID C
```

Practical consequence: in a workflow inserting large volumes of entities, generator choice significantly impacts throughput. Yet **never change strategies solely to optimize batching** while overlooking DB support, existing schemas, and deployment impacts.

## 5. `allocationSize` Is Not `jdbc.batch_size`

Both parameters frequently appear together when tuning inserts, yet they address two different costs.

```java
@SequenceGenerator(
    name = "order_seq_generator",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 50
)
```

```properties
hibernate.jdbc.batch_size=50
```

| Parameter | Applies To | Effect |
|---|---|---|
| `allocationSize = 50` | Identifier generator | Allocates multiple IDs from a single source fetch per optimizer |
| `hibernate.jdbc.batch_size=50` | JDBC SQL execution | Groups up to a configured number of compatible statements per batch |
| `hibernate.order_inserts=true` | Action ordering | Increases chance of grouping inserts with identical SQL shapes |

Example with 1,000 entities:

- `allocationSize = 1` may need nearly 1,000 sequence fetches.
- `allocationSize = 50` with a pooled optimizer can drastically reduce sequence fetches.
- `jdbc.batch_size = 50` can reduce trips sending 1,000 inserts to the database when batching is actually active.

These numbers **illustrate scale**; exact execution depends on optimizer, remaining ID range, table count, associations, schema, driver, dialect, insert ordering, and flush timing.

If using a pooled/pooled-lo optimizer, the database sequence increment must be **compatible** with the range size Hibernate expects. In common pooled setups, `allocationSize = 50` usually pairs with `INCREMENT BY 50`; never confuse it with database `CACHE 50`. Mismatched configs can be rejected by validation or allocate overlapping ID ranges.

## 6. Bulk Insert Example with Session and Sequence

Suppose the table has a `BIGINT` primary key, the entity uses `SEQUENCE` as above, and batch inserts are configured.

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public final class BulkOrderWriter {
    private final SessionFactory sessionFactory;

    public BulkOrderWriter(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public void insertOrders(int count) {
        try (Session session = sessionFactory.openSession()) {
            Transaction tx = session.beginTransaction();

            try {
                for (int i = 1; i <= count; i++) {
                    PurchaseOrder order =
                        new PurchaseOrder("PO-BATCH-" + i);

                    session.persist(order);

                    if (i % 50 == 0) {
                        session.flush();
                        session.clear();
                    }
                }

                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        }
    }
}
```

In this example:

- IDs can be generated before `INSERT` thanks to `SEQUENCE`.
- `flush()` sends pending changes; `clear()` detaches managed entities from the Session to bound memory when processing many entities.
- `commit()` finishes the transaction; calling `flush()` per batch **does not create separate commits**.
- If an error occurs after several flushes, transaction rollback reverts the inserted rows executed within the transaction per database semantics.
- Because `clear()` detaches entities, subsequent code must not rely on dirty checking for older entities unless they are re-managed.

In real systems, ensure `referenceCode` does not collide, transactions do not run overly long, and sequences/optimizers are properly configured. Batching does not replace proper large-volume data design.

### When Batching Does Not Work as Expected

Besides `IDENTITY`, factors that shrink or break batches include:

- Data spanning multiple tables or insert SQL having differing shapes.
- Hibernate having to insert early due to association constraints or other events.
- Flushing too frequently at small intervals.
- Mapping and driver/dialect not supporting or limiting the batching mode used.
- Splitting transactions and Sessions too finely so too few statements accumulate per flush.
- Certain ID types, versions, or update strategies with special requirements.

Therefore, merely seeing `hibernate.jdbc.batch_size=50` in config does not prove batches of 50 inserts are actually sent. Inspect Hibernate statistics, SQL/JDBC logs, or profiling tools.

## 7. Entity Identity and Java Object Identity Are Two Separate Concepts

Hibernate must distinguish at least two kinds of "sameness":

- **Same object in memory:** `a == b`.
- **Same business/persistence record:** two entities representing the same row, typically based on primary key within the appropriate database/tenant scope.

Within one persistence context, Hibernate maintains an **identity map**: the same entity type and identifier normally resolve to the exact same managed instance.

```java
PurchaseOrder first = em.find(PurchaseOrder.class, 100L);
PurchaseOrder second = em.find(PurchaseOrder.class, 100L);

System.out.println(first == second); // Normally true in the same context.
```

Yet if loaded from two different `EntityManager` instances:

```java
PurchaseOrder a = em1.find(PurchaseOrder.class, 100L);
PurchaseOrder b = em2.find(PurchaseOrder.class, 100L);

// a and b can be two distinct Java instances,
// even though they represent the same database row.
```

Thus, default `Object.equals()` (reference comparison) may suffice in designs handling managed entities solely within one context, yet not when comparing detached entities across requests/Sessions or using collections with entity equality semantics.

On the other hand, **not every entity needs to override `equals()`/`hashCode()`**. Choose a policy based on how entities are used and domain requirements.

## 8. Major Pitfall: ID Generated After the Object Is Already Created

For entities using `@GeneratedValue`, the ID typically starts as `null`:

```java
PurchaseOrder order = new PurchaseOrder("PO-100");

System.out.println(order.getId()); // null
em.persist(order);
System.out.println(order.getId()); // May already have an ID, depending on generator.
```

If `hashCode()` is defined using the ID:

```java
@Override
public int hashCode() {
    return java.util.Objects.hashCode(id);
}
```

then the hash code can change after `persist()`. That breaks a core contract of `HashSet` and `HashMap`: while an object sits inside a hash collection, its hash code must stay constant throughout its membership as a key/element.

### Bug Example with `HashSet`

```java
PurchaseOrder order = new PurchaseOrder("PO-100");

Set<PurchaseOrder> orders = new HashSet<>();
orders.add(order);

boolean before = orders.contains(order); // true

em.persist(order); // ID transitions from null to a new value.

boolean after = orders.contains(order);
// May return false if hashCode depends on the mutated id.
```

The collection placed the object into a bucket based on its old hash. Once the ID is assigned, lookups using the new hash may probe a different bucket.

Notably, even for the exact same `order` instance, `HashSet.contains(order)` can return false due to bucket mismatch, even though `order.equals(order)` is true.

**Do not use an auto-generated ID as a mutable hash code** if entities can be added to hash collections before receiving their ID.

## 9. Why `equals()` Comparing Only `id` Can Be Wrong

A naive implementation:

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof PurchaseOrder that)) {
        return false;
    }

    return java.util.Objects.equals(id, that.id);
}
```

For two new unpersisted entities:

```java
PurchaseOrder a = new PurchaseOrder("PO-A");
PurchaseOrder b = new PurchaseOrder("PO-B");

// a.id == null and b.id == null.
```

`Objects.equals(null, null)` returns true, so `a.equals(b)` returns true even though they are **two distinct new orders**.

That can cause:

```java
Set<PurchaseOrder> orders = new HashSet<>();
orders.add(a);
orders.add(b);

// May retain only one element if equals considers a and b equal.
```

Core rule when using auto-generated keys for equality:

> Two new entities with `null` IDs **must not be considered equal merely because neither has an ID yet**.

Comparing only IDs across different entity types can also be wrong if identical numeric keys appear in multiple tables.

## 10. Implementing `equals()`/`hashCode()` Based on Auto-Generated IDs

A common pattern for **entities without a business inheritance hierarchy** is:

1. If it is the same Java reference, they are equal.
2. If not of an acceptable entity type, they are not equal.
3. If the ID has not been generated yet, two distinct instances are not equal.
4. If both already have IDs, compare IDs.
5. Use a **hash code independent of the ID** so the hash does not change when ID transitions from `null` to a value.

Example:

```java
import java.util.Objects;
import jakarta.persistence.*;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "order_generator"
    )
    @SequenceGenerator(
        name = "order_generator",
        sequenceName = "purchase_order_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, length = 80)
    private String referenceCode;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String referenceCode) {
        this.referenceCode = referenceCode;
    }

    public Long getId() {
        return id;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof PurchaseOrder that)) {
            return false;
        }

        return getId() != null
            && Objects.equals(getId(), that.getId());
    }

    @Override
    public int hashCode() {
        return 31;
    }
}
```

Here:

- Two distinct transient instances with `id == null` are not treated as equal.
- Once entities have IDs, two instances of the matching type with identical IDs are equal.
- `hashCode()` stays constant before and after `persist()`.
- Since Hibernate proxies are typically subtypes of the entity, `instanceof` and calling `getId()` work cleanly without directly reading the proxy's raw ID field.

**Pattern scope:** this example assumes `PurchaseOrder` does not have an entity hierarchy where `instanceof PurchaseOrder` would conflate two different subclasses, and that IDs share the same namespace. With inheritance, multi-tenancy, or entities sharing IDs across distinct data sources, define equality matching that exact business/persistence identity.

A constant hash code obeys the Java contract (equal objects share the same hash), at the trade-off of poorer bucket distribution in hash collections holding huge numbers of entities. If `HashSet` lookup speed is critical, evaluate whether an immutable business key fits better or whether entities even need to live directly in large hash collections.

### Getters in `equals()` and Hibernate Proxies

Hibernate can represent a lazy entity via a proxy. A proxy usually holds the identifier without necessarily loading the entity's full state immediately. Reading `that.id` directly inside `equals` can behave differently from calling the getter and may produce unexpected results on uninitialized proxies.

Hence, the example uses `getId()` instead of direct field access `that.id`. However, **whether calling `equals`/getter initializes a proxy depends on how Hibernate generates proxies, bytecode enhancement, and mappings**. Do not assume `equals` is always "query-free".

Additionally, comparing via `getClass()` can see a proxy class that differs from the base entity class. If exact entity type equality is needed, define a type-comparison policy compatible with your proxy/inheritance strategy rather than blindly swapping `instanceof` for `getClass()`.

## 11. Should You Use a Business Key in `equals()`?

An alternative is defining equality via a **stable business key**, such as an ISO country code, book ISBN, or a code issued at object creation.

Example:

```java
@Entity
@Table(
    name = "countries",
    uniqueConstraints = @UniqueConstraint(columnNames = "iso_code")
)
public class Country {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "iso_code", nullable = false, unique = true, updatable = false)
    private String isoCode;

    protected Country() {
    }

    public Country(String isoCode) {
        this.isoCode = isoCode;
    }

    public String getIsoCode() {
        return isoCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Country that)) {
            return false;
        }
        return java.util.Objects.equals(
            getIsoCode(), that.getIsoCode()
        );
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(getIsoCode());
    }
}
```

This pattern **is only suitable** when:

- The business key is set before the entity enters any hash collection.
- The business key is truly immutable across the entity's entire lifecycle, even after persist.
- It is unique across the application scope and protected by an appropriate database unique constraint.
- `null` values follow an explicit policy; here, ensure `isoCode` is never null in constructors or business initialization paths.
- Equality scope and proxy/inheritance behavior are defined consistently.

If a business code can change—such as `customer.email` or `product.displayName`—putting it into `hashCode` reintroduces the shifting-hash bug. An email ceases to be a reliable identifier once the user updates it.

In Hibernate, `@NaturalId` describes a framework-level natural identifier; it can be helpful when a fitting business key exists, yet **does not auto-generate `equals()`/`hashCode()`** and does not mean every natural-ID property is immutable in every setup.

## 12. Comparing `equals()`/`hashCode()` Policies

| Policy | When Reasonable | Main Risk |
|---|---|---|
| Keep default `Object.equals` | Entities only handled by Java reference inside one persistence context, or no cross-context comparison needed | Two detached instances for the same row are unequal |
| Compare generated ID when non-null, constant hash | Need to compare the same entity across Sessions; ID generated post-creation | Hash collisions in huge collections; must handle proxies/inheritance/tenants |
| Use immutable natural/business key | Unique, stable business key available from entity creation | If business key changes or is unset, hash/equality breaks |
| Compare all attributes | Better suited for immutable value objects | On entities, can trigger lazy loads, recursion, or shifting equality on update |
| Compare `id` even when `null` | Never appropriate for generated IDs | Two distinct transient entities compare equal |
| `hashCode = id.hashCode()` | Only when an immutable ID already exists before entering hash collections | ID generated after `persist` mutates the hash |

### Entities Are Not Value Objects

An entity has **identity across time**: an order remains the same order even if its status or total changes. By contrast, value objects like `Money(amount, currency)` compare by value and should be immutable.

Using Lombok's `@Data` or default `@EqualsAndHashCode` on an entity can accidentally include mutable fields and lazy associations in comparisons, causing redundant queries, recursion, or unstable hash codes. Write entity equality intentionally or configure generators explicitly rather than comparing all entity fields automatically.

## 13. Impact on `Set`, `Map`, and Associations in Hibernate

In Java domain models, `Set<Entity>` is very common:

```java
@OneToMany(mappedBy = "order")
private Set<OrderLine> lines = new HashSet<>();
```

When adding a new entity to a `HashSet`, `hashCode()` must stay stable while the entity remains in the collection.

Example:

```java
OrderLine line = new OrderLine("SKU-01", 2);
order.getLines().add(line);

// If hashCode() relies on an initially null id and id is generated on persist,
// the collection may fail to find or remove that element afterward.
entityManager.persist(order);
```

In the mapping above, whether `persist(order)` cascades to `OrderLine` depends on configured `cascade` settings; the snippet illustrates the shifting-hash risk. Using a `Set` also makes the `equals` contract critical because `Set` uses equality to detect duplicate elements.

### Consequences for `HashMap`

If using an entity as a map key:

```java
Map<PurchaseOrder, String> tags = new HashMap<>();

tags.put(order, "urgent");
em.persist(order);

String tag = tags.get(order);
```

If `order`'s hash changes when its ID is generated, `get(order)` may miss the key even though that exact object sits inside the map.

A clearer alternative once IDs exist is using the **ID as the map key** rather than the entity:

```java
Map<Long, String> tagsByOrderId = new HashMap<>();
tagsByOrderId.put(order.getId(), "urgent");
```

Yet this only works **after the ID actually has a value**, and must account for multi-tenant or multi-source systems. It does not help if code must insert new ID-less entities into a map beforehand.

### Do Not Use `hashCode` as a DB Identifier

Hash codes can collide; they are not primary keys. Likewise, a unique numeric ID in a table cannot replace the full Java `equals` contract without handling nulls, entity types, and ID scope.

## 14. Impact of Proxies, `getReference()`, and Detached Entities

Hibernate supports lazy references:

```java
PurchaseOrder reference =
    entityManager.getReference(PurchaseOrder.class, orderId);
```

The provider may return an uninitialized proxy. Comparing a proxy with an entity loaded in another persistence context raises two issues:

1. **Type comparison:** the proxy class can differ from the entity class when using `getClass()`.
2. **Attribute access:** `equals` calling getters beyond the identifier can initialize the proxy; if the Session is already closed, `LazyInitializationException` may be thrown.

Policies based on generated IDs usually aim to compare only the identifier:

```java
return getId() != null
    && getId().equals(that.getId());
```

Even so, never claim every proxy always returns its ID without querying. Behavior depends on mapping and concrete implementation. For complex entity hierarchies requiring strict contracts, design explicit type and proxy handling, optionally using documented Hibernate APIs for your runtime version.

### `merge()` and Identity

Once an entity is detached, `EntityManager.merge(detached)` returns the corresponding **managed instance**:

```java
PurchaseOrder managed = entityManager.merge(detached);

System.out.println(managed == detached); // May be false.
```

`merge` does not turn the passed object into a managed instance; the returned object is the one in the current persistence context.

If `equals` compares non-null identifiers of matching entity types, both objects compare equal despite differing Java references. That is another reason applications handling detached entities need an explicit equality policy.

## 15. When Is ID Generation Independent of `commit`?

A common misconception: "Entities only receive IDs after commit finishes."

In reality:

- With `SEQUENCE`, Hibernate usually fetches the ID before insert, so the ID can exist right after `persist`.
- With `UUID` created by a Java-side generator, the ID can exist before insert.
- With `IDENTITY`, the ID is usually obtained after the database insert succeeds inside the transaction, before commit.
- With manual assignment, the ID exists as soon as the constructor or setter assigns it.

Therefore, **commit is not the sole milestone** where an identifier appears. Commit is, however, the decisive milestone confirming the **transaction completed successfully**.

### Should You Call `flush()` Just to Obtain the ID?

It depends on the generator. With `SEQUENCE`, you usually do not need to flush just to get an ID. With `IDENTITY`, if a generated key is needed while inserts are deferred, flushing inside a valid transaction forces synchronization. However, avoid sprinkling `flush()` everywhere "just to be safe": flushing incurs SQL overhead and disrupts batching; it can trigger early constraint checks and alter execution order.

Ask: *does business logic genuinely need the numeric ID right now, or only a reference to the managed entity?* For entity associations, Hibernate normally manages foreign keys through object references without forcing business code to flush after every `persist`.

### Should You Rely on `id == null` to Detect New Entities?

This is a commonly used **heuristic**, especially for entities with nullable generated IDs. However, it does not fully capture persistence state:

- An entity has an ID yet its transaction rolled back.
- A detached entity has an ID yet is not managed by the current Session.
- An assigned-ID entity has an ID prior to `persist`.
- An IDENTITY entity might not receive an ID until insertion occurs in certain scenarios.

To check whether an object is currently managed in the active context, use `entityManager.contains(entity)` or an equivalent API instead of inferring from ID:

```java
boolean managedHere = entityManager.contains(order);
```

This checks **managed state inside that specific EntityManager**. It does not confirm the row is committed.

## 16. Choosing a Generator When Creating Many Entities

ID choice balances semantics, performance, and operability.

### Case A: Batch Order-Ingestion Application

A batch job needs to insert tens of thousands of orders into a sequence-capable database. Choosing `SEQUENCE` with a compatible pooled optimizer, JDBC batching, and periodic flush/clear is typically advantageous:

```text
SEQUENCE:
  fewer round trips to request IDs
  + ID known before INSERT
  + favorable for JDBC insert batching
```

Synchronize `allocationSize` with the sequence configuration and all producers sharing it.

### Case B: Legacy Table Using Auto-Increment

The schema already has an `IDENTITY` key and multiple applications rely on it. Hibernate can use `GenerationType.IDENTITY` to match the schema.

```text
IDENTITY:
  DB generates ID on INSERT
  + minimal changes to legacy schema
  - restricts JDBC insert batching for IDENTITY entities
```

If insert throughput becomes a bottleneck, benchmark before designing a migration to sequences or another mechanism; do not switch merely to chase a larger batch number.

### Case C: Multiple Services Creating Objects Before Reaching the Database

UUIDs help identify objects early without immediately hitting a DB counter. Still evaluate identifier scope, indexing, key distribution, and cross-service consistency. Never assume knowing an ID upfront means data is saved or synced across systems.

### Case D: Entities Added to Many `HashSet`s Before Persist

Whether using `SEQUENCE`, `IDENTITY`, or a UUID generator, if the ID **is only generated after object creation**, an ID-based `hashCode` can still mutate.

The fix is avoiding mutable hashes or using an immutable business key assigned **before** the entity enters any collection. Switching from `IDENTITY` to `SEQUENCE` makes the ID appear earlier than insert, yet **does not fix a broken `hashCode`** if the entity was added to a Set before `persist`.

## 17. Common Mistakes and How to Recognize Them

| Symptom | What to Check | Resolution by Cause |
|---|---|---|
| ID stays null right after `new` | Does the entity use an auto-generator? | Normal behavior before persistence |
| ID is still null where code expects it after `persist` | `GenerationType`, transaction, Hibernate version, delayed insert | Do not assume identical timing across generators; verify actual behavior |
| Many individual `INSERT`s despite enabling `batch_size` | Does the entity use `IDENTITY`? Flushing too often? Incompatible SQL? | Pick suitable key issuance/config and measure real batches |
| `HashSet.contains(entity)` returns false after persist | Does `hashCode` change with ID? | Use a stable hash or immutable business key |
| Two new entities are treated as equal | Does `equals` compare `null` IDs? | Compare generated IDs only when non-null; keep reference identity for transients |
| `LazyInitializationException` inside `equals` | Does it access lazy associations or fields? | Keep associations/lazy state out of equality |
| Detached and managed objects fail `==` | Using `merge` or multiple Sessions? | Distinguish `==` from domain/persistence identity |
| ID exists, yet another query does not see the row | Insert/commit has not happened, isolation, or another transaction | Distinguish ID issuance, flush, and commit |
| Entity still has an ID after rollback | Generator issued value prior to rollback | Never treat ID as commit proof; reset unit of work cleanly |
| Sequence produces overlapping ranges or fails startup mismatch | `allocationSize`, optimizer, and sequence increment | Align mapping, DB metadata, and shared producers |

### Pitfalls with Lombok

This pattern is commonly dangerous on entities with associations:

```java
@Data
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(mappedBy = "order")
    private Set<OrderLine> lines;
}
```

Lombok's `@Data` generates `equals`/`hashCode` from fields per its rules. On entities, this can pull changing IDs, mutable state, or lazy associations into equality, causing infinite recursion, unexpected queries, or unstable hash codes.

You can use Lombok selectively for getters/setters/constructors, while defining entity equality intentionally and never assuming all fields are identity components.

## 18. Observing ID Timing and Batching in a Test Application

A hands-on exercise can use **the same entity mapped to separate test tables/schemas** for two strategies.

**Experiment 1 — SEQUENCE**

- Create a sequence and an entity using `@GeneratedValue(strategy = SEQUENCE)`.
- Begin a transaction, instantiate an entity, and print the ID before/after `persist` and after `flush`.
- Inspect sequence query logs, `INSERT` logs, and JDBC batch statistics.
- Roll back and observe that an ID on the Java object does not prove committed data.

**Experiment 2 — IDENTITY**

- Create a test table with an identity column and an entity using `GenerationType.IDENTITY`.
- Enable the same `hibernate.jdbc.batch_size`.
- Persist multiple entities in a transaction.
- Observe Hibernate inserting to learn IDs and the batching behavior of this entity.

**Experiment 3 — Equality**

- Create two distinct transient entities, both with `id == null`.
- Add one entity to a `HashSet` prior to persisting.
- Contrast an ID-based `hashCode` implementation with a stable-hash implementation.
- Test detached instances with different references yet matching identifiers.

These experiments illustrate **timing and mechanics**; do not treat one database or Hibernate version's output as proof every environment behaves identically.

### Monitoring SQL Requires Watching Two Costs

When measuring:

- **Fetching IDs:** number of sequence or generator-table queries, or identity key waits.
- **Writing rows:** number of `INSERT`s, JDBC batches, and execution time.

One strategy can reduce ID-fetching trips while still inserting all N rows. Conversely, `jdbc.batch_size` can be set high yet have no effect on `IDENTITY` entities under normal mechanisms.

## 19. Principles to Apply When Designing Entities

1. **Knowing the ID, inserting, and committing are three distinct events.** Never use `id != null` as proof data is durably stored.
2. `SEQUENCE` usually lets Hibernate know keys **before `INSERT`**, enabling deferred inserts and JDBC batching.
3. `IDENTITY` usually requires inserting to retrieve generated keys, so standard Hibernate ORM **does not batch inserts** for these entities.
4. `TABLE` can generate IDs before insert yet increases queries and contention; application-side UUIDs also provide early IDs with their own trade-offs.
5. `allocationSize` optimizes **ID issuance**; `hibernate.jdbc.batch_size` optimizes **JDBC execution**. These two mechanisms are independent and must be tuned separately.
6. Entities with generated IDs usually start with `id == null`. When using IDs in `equals`, **never treat two null IDs as equal entities**.
7. **Never use a hash code that mutates with a generated ID** if entities can sit in `HashSet`/`HashMap` before ID assignment.
8. With an immutable, unique natural/business key, equality may rely on that key; never include mutable properties or lazy associations in equality.
9. Hibernate proxies, detached objects, inheritance, and multi-tenancy affect entity comparisons. Pick a contract suited to your domain and persistence model.
10. Measure actual SQL/batches and verify behavior on your exact Hibernate/database versions before finalizing optimizations.

**Main takeaway:** when Hibernate learns the primary key determines how freely it can reorder and batch `INSERT`s, while exposing the gap between **database identity** and **Java object equality**. Designing generators, transactions, and `equals()`/`hashCode()` cohesively keeps writes fast and prevents subtle bugs in entity collections.
