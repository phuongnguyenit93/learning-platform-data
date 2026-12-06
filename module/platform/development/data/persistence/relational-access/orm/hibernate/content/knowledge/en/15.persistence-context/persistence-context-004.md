# Loading Objects, Storing State Snapshots, and Tracking Changes in the Hibernate Persistence Context

When calling `entityManager.find(Product.class, 42L)`, Hibernate does more than execute a `SELECT` statement and convert columns into Java values. For a managed entity, Hibernate also identifies the object by its identifier key, associates it with the **persistence context**, retains necessary information about the loaded state, and tracks subsequent changes. At the appropriate time, Hibernate decides whether to generate `UPDATE`, `INSERT`, `DELETE`, or SQL for relationships/collections.

This is the foundation of the **dirty checking** mechanism: the application works with Java objects as business objects, while Hibernate performs the comparison and synchronization of changes with the database within the transaction scope.

~~~java
Product product = entityManager.find(Product.class, 42L);
product.changePrice(new BigDecimal("125.00"));

// Do not call entityManager.update(product).
// If product is managed and the transaction is committed,
// Hibernate can automatically detect that price changed and send an UPDATE.
~~~

To predict behavior accurately, you must distinguish:

1. **Object loading (loading/hydration):** fetching data or state from the DB/cache and constructing the managed entity.
2. **Loaded-state snapshot:** information Hibernate retains as a baseline for detecting changes, checking versions, and planning writes. Depending on property types and enhanced dirty tracking mechanisms, how this is stored and checked varies.
3. **Change tracking (dirty checking):** comparing current state or dirty flags against baseline state, then determining which SQL actions to issue.
4. **Flush:** synchronizing necessary actions from the persistence context down to the database, **which does not mean the transaction is committed**.

> **Scope:** Examples use Jakarta Persistence (`jakarta.persistence`), Hibernate ORM 6.x, and standard transaction mechanisms. Hibernate 5 uses `javax.persistence`. Internal class names, snapshot storage, SELECT/UPDATE timing, and exact SQL may vary by version, mapping, Hibernate bytecode enhancement, dialect, fetch plan, and database. SQL statements in this lesson illustrate operation semantics, not a contract that Hibernate always generates those exact characters.

## 1. What Is a Persistence Context?

A **persistence context** is the management environment for entity instances that an `EntityManager` or Hibernate `Session` is tracking. It performs several related functions:

- Identifying managed entities by entity type and identifier, ensuring object identity consistency within the context.
- Maintaining state/metadata needed to detect changes and schedule SQL actions.
- Tracking transient, managed, detached, and removed lifecycles.
- Managing proxies, lazy associations, and persistent collections.
- Coordinating operations as a **unit of work** via the flush mechanism.

~~~text
Java application
    |
    | find / persist / remove / setters
    v
EntityManager / Session
    |
    +-- Persistence Context
    |     |
    |     +-- identity map:   (Product, 42) -> Product object #A
    |     +-- entity state:   loaded fields / status / version / dirty metadata
    |     +-- collections:    wrappers / snapshots / queued operations
    |     +-- pending work:   inserts, updates, deletes, collection changes
    |
    +-- Flush / SQL generation / JDBC
              |
              v
           Database
~~~

Do not picture the persistence context as merely a simple `Map<ID, Object>`. The identity map is an important part, yet Hibernate also maintains metadata on entity state, properties, collections, proxies, cascades, and actions pending synchronization.

### `Session` and `EntityManager`

In Hibernate, `Session` is the native API that also fulfills the role of persistence context. In Jakarta Persistence, `EntityManager` is the standard API abstracting capabilities such as `find()`, `persist()`, `remove()`, `merge()`, `flush()`, `clear()`, and `detach()`.

~~~java
// JPA:
Product product = entityManager.find(Product.class, 42L);

// Hibernate native:
try (Session session = sessionFactory.openSession()) {
    Product other = session.find(Product.class, 42L);
}
~~~

These two examples use two different persistence contexts, so do not assume `product == other` even with the same ID. If the application uses Spring/JTA, the container or transaction manager may manage `EntityManager`/`Session`; do not manually close a context owned by the framework.

## 2. State Model: Transient, Managed, Detached, Removed

Dirty checking for regular fields is best understood by distinguishing entity states:

| State | Managed by Context? | Does Hibernate Auto-Track Setters to Update the Row? | Common Situations |
|---|---|---|---|
| **Transient/new** | Not yet | No; requires `persist()` or appropriate cascade to become managed. | `new Product(...)`. |
| **Managed/persistent** | Yes | Yes, according to mapping and entity management mode. | `find()`, query returning entities, successful `persist()`. |
| **Detached** | Not in current context | Does not auto-sync changes on the detached instance itself. | Context closed, `clear()`, or `detach()`. |
| **Removed** | Still tracked by context in removed state | Scheduled to delete the row at flush/commit, not update like a normal entity. | `remove(managedEntity)`. |

~~~mermaid
stateDiagram-v2
    [*] --> Transient: new Product()
    Transient --> Managed: persist()
    Managed --> Detached: detach() / clear() / close()
    Detached --> Managed: merge() creates or selects managed copy
    Managed --> Removed: remove()
    Removed --> [*]: DELETE on flush, commit
~~~

The diagram simplifies `merge()` semantics: **the original detached instance does not turn into managed**; the method returns a managed instance containing the copied state. Remove, persist, and rollback operations have specific exceptions/conditions under JPA. The goal is to see that **dirty checking is tied to managed state in a persistence context**, not permanently attached to a Java object merely because it has `@Entity`.

### Managed Differs from "Committed"

A new entity after `persist()` can already be managed and have an ID while the database row has not been `INSERT`ed yet, or has been inserted while the transaction has not committed. Similarly, an entity loaded from the DB can be modified in Java before sending an `UPDATE`. **Managed** describes the relationship between an object and a persistence context, not the commit status of a row.

## 3. Running Example: Product and Database

An entity with a sequence-generated ID, price, name, and version column:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "product")
@SequenceGenerator(
    name = "product_id_gen",
    sequenceName = "product_seq",
    allocationSize = 1
)
public class Product {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_id_gen"
    )
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 80)
    private String sku;

    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    @Column(name = "unit_price", nullable = false, precision = 15, scale = 2)
    private BigDecimal unitPrice;

    @Column(name = "active", nullable = false)
    private boolean active;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Product() {}

    public Product(String sku, String displayName, BigDecimal unitPrice) {
        this.sku = Objects.requireNonNull(sku);
        this.displayName = Objects.requireNonNull(displayName);
        setPrice(unitPrice);
        this.active = true;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getDisplayName() { return displayName; }
    public BigDecimal getUnitPrice() { return unitPrice; }

    public void rename(String newName) {
        this.displayName = Objects.requireNonNull(newName);
    }

    public void changePrice(BigDecimal newPrice) {
        setPrice(newPrice);
    }

    public void deactivate() {
        this.active = false;
    }

    private void setPrice(BigDecimal price) {
        Objects.requireNonNull(price, "price");
        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must be non-negative");
        }
        this.unitPrice = price;
    }
}
~~~

Corresponding PostgreSQL schema:

~~~sql
CREATE SEQUENCE product_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    display_name VARCHAR(200) NOT NULL,
    unit_price NUMERIC(15, 2) NOT NULL,
    active BOOLEAN NOT NULL,
    version BIGINT NOT NULL
);

INSERT INTO product (
    id, sku, display_name, unit_price, active, version
) VALUES (
    42, 'BK-042', 'Java Book', 100.00, TRUE, 0
);
~~~

Assume the sequence is managed consistently with existing IDs (e.g., adjusted not to reissue 42). In production applications, a migration tool should manage tables, indexes, and sequences; do not rely on Hibernate auto-altering DDL while data exists.

## 4. What Happens During a Single `find()`?

~~~java
Product product = entityManager.find(Product.class, 42L);
~~~

A conceptual flow when the entity is not yet in the persistence context:

1. Hibernate resolves the `Product` entity mapping and key `42`.
2. Checks whether the entity is already managed in the persistence context.
3. If not present, depending on configuration, it may check the **second-level cache** before hitting the database.
4. When the DB is needed, generates `SELECT` per mapping and fetch plan.
5. JDBC returns column data; Hibernate converts SQL values into appropriate Java types (*hydration*).
6. Hibernate creates or populates the entity instance, sets mapped field values, and establishes managed state.
7. The provider maintains the entity entry/metadata and loaded-state information needed for later change-detection steps.

~~~mermaid
flowchart TD
    A["find(Product.class, 42)"] --> B{"Managed Product/42 in context?"}
    B -- "Yes" --> C["Return existing managed instance"]
    B -- "No" --> D{"Suitable data in second-level cache?"}
    D -- "Yes" --> E["Hydrate state from cache"]
    D -- "No / Disabled" --> F["SELECT data from DB"]
    F --> G["Hydrate Java values"]
    E --> G
    G --> H["Register managed instance + loaded-state metadata"]
    H --> I["Return Product"]
~~~

This is a **conceptual** diagram. Internal sequencing also involves proxy handling, entity loaders, batch fetching, locking, and cache rules. Do not assume every `find()` runs `SELECT` or every entity uses the second-level cache.

Illustrative SQL when the DB is actually queried:

~~~sql
SELECT
    p.id,
    p.sku,
    p.display_name,
    p.unit_price,
    p.active,
    p.version
FROM product p
WHERE p.id = ?;
~~~

After receiving the row, Hibernate builds a managed object holding the corresponding state and prepares metadata to determine later which fields need writing back.

## 5. Identity Map: Why Can Loading Twice Return the Same Object?

~~~java
Product a = entityManager.find(Product.class, 42L);
Product b = entityManager.find(Product.class, 42L);

System.out.println(a == b); // typically true within the same context
~~~

Hibernate does not want two independent managed objects simultaneously representing `Product#42` in **one** persistence context. If there were two managed copies with the same ID but differing states, dirty checking and updates would be ambiguous. Hence the identity map links the entity key to the managed instance.

~~~text
Persistence Context of EntityManager A
--------------------------------------
Entity key                Managed object
(Product, 42)     ------> Product instance #A

First find  ------+
                  +----> Product instance #A
Second find ------+
~~~

Within the same context, an HQL query returning entity `Product#42` typically yields the same managed instance as well:

~~~java
Product a = entityManager.find(Product.class, 42L);

Product b = entityManager.createQuery(
    "select p from Product p where p.id = :id",
    Product.class
).setParameter("id", 42L)
 .getSingleResult();

System.out.println(a == b); // typically true
~~~

The HQL query may still generate a `SELECT`, yet when resolving results the ORM uses the identity map to recognize the already-managed object. This is the difference between **query cache/DB queries** and **entity identity in the persistence context**.

### Two Contexts, Two Instances

~~~java
Product first;
Product second;

try (Session s1 = sessionFactory.openSession();
     Session s2 = sessionFactory.openSession()) {
    first = s1.find(Product.class, 42L);
    second = s2.find(Product.class, 42L);
}

System.out.println(first == second); // typically false
~~~

The two instances can share the same persistence identity without sharing the same Java reference; their snapshots may also differ due to load timing/transaction isolation. Dirty checking in context A does not track objects managed in context B.

## 6. What Is a Loaded-State Snapshot?

To understand snapshot-based dirty checking, picture that after loading row `Product#42`, Hibernate holds:

~~~text
Managed Java object (current)           Loaded-state snapshot (baseline)
---------------------------------     ---------------------------------
id          = 42                        id/identifier = 42
sku         = "BK-042"                  sku            = "BK-042"
displayName = "Java Book"               displayName    = "Java Book"
unitPrice   = 100.00                    unitPrice      = 100.00
active      = true                      active         = true
version     = 0                         version        = 0
~~~

A snapshot is an **internal representation** of the state at load time or most recent sync that Hibernate keeps for comparison. It is not necessarily a full Java object clone, nor is it necessarily a `Map<String, Object>` structure. In Hibernate, metadata like `EntityEntry`/loaded state and mapping comparators contribute to this; with bytecode enhancement, detecting dirty fields can differ from comparing the entire snapshot.

### Snapshots Can Hold Hydrated Values

For immutable basic types like `String`, `Long`, or `BigDecimal`, retaining references or values per the type system can suffice for comparison. For mutable types like `Date`, mutable embeddables, or custom JSON mappings, Hibernate needs appropriate copy and comparison rules to know whether data changed. Those details depend on `JavaType`, `MutabilityPlan`/custom types, and bytecode enhancement.

**Do not assume Hibernate always deep-`clone()`s every object.** State management relies on each attribute's metadata, data type, and mutability plan. A custom mutable type misdeclared as immutable can prevent dirty checking from detecting in-place mutations.

### A Snapshot Is Not a Permanent Change History

A snapshot is part of an **active unit of work**, not a permanent "before price – after price" audit log. When flush succeeds, Hibernate may update the baseline state or metadata; when the context closes/clears, management metadata is released as well. For long-term change history, use audit events, audit tables, or tools like Hibernate Envers per application requirements.

## 7. Dirty Checking: What Happens When a Setter Is Called?

After loading the entity:

~~~java
Product product = entityManager.find(Product.class, 42L);
product.changePrice(new BigDecimal("125.00"));
~~~

Java state:

~~~text
Property          Loaded snapshot    Current value       Changed?
-------------     ----------------   ----------------    -------------
sku               "BK-042"           "BK-042"            No
displayName       "Java Book"        "Java Book"         No
unitPrice         100.00             125.00              Yes
active            true               true                No
version           0                  0                   Not changed in code
~~~

At flush time, Hibernate checks managed entities eligible for synchronization. In snapshot-based dirty checking, it compares current properties against baseline state using each mapping's equality mechanism. With entities using **enhanced dirty tracking**, Hibernate can know which fields were marked changed, reducing the cost of comparing every property in suitable cases.

If `unitPrice` is detected as dirty, Hibernate schedules an update according to the mapping and version. One possible SQL statement is:

~~~sql
UPDATE product
SET display_name = ?,
    unit_price = ?,
    active = ?,
    sku = ?,
    version = ?
WHERE id = ? AND version = ?;
~~~

This example illustrates that the update SQL may include multiple columns **even when only price was modified**. Hibernate typically reuses a fixed SQL shape per entity mapping to support statement caching/batching. If `@DynamicUpdate` is enabled, the provider can generate a statement containing only actually dirty columns. Details depend on mapping/generated values/optimistic locking.

### No Need to Call `update()` After Every Setter

With a managed object:

~~~java
Product product = entityManager.find(Product.class, 42L);
product.rename("Hibernate Book");
// No need for entityManager.merge(product) or session.update(product).
~~~

Hibernate performs dirty checking automatically at the appropriate flush boundary. `Session.update()` is a historical Hibernate API related to reassociating detached objects, not a call needed after every change to a managed entity.

### Not Every Setter Produces a SQL UPDATE

~~~java
Product product = entityManager.find(Product.class, 42L);
product.rename("Java Book"); // matches current value in DB/snapshot
~~~

When the final value equals the snapshot per comparison semantics and no other special condition applies, Hibernate generally does not need to update this column. Likewise, if set to 125 and then back to 100 before flush, snapshot-based dirty checking can see that the final state matches the baseline state.

With inline enhanced dirty tracking, changes via setters may already mark the field dirty even if reassigned to the old value; Hibernate has optimization/verification steps depending on implementation. Hence, do not use "a setter ran" as definitive proof of whether a SQL update will or will not happen across all configurations.

## 8. Timeline: From SELECT to UPDATE and COMMIT

~~~mermaid
sequenceDiagram
    participant App as Java Service
    participant EM as EntityManager
    participant PC as Persistence Context
    participant DB as Database

    App->>EM: begin transaction / find(Product, 42)
    EM->>PC: lookup entity key
    PC-->>EM: no managed instance yet
    EM->>DB: SELECT product WHERE id=42
    DB-->>EM: row: price=100, version=0
    EM->>PC: register entity + loaded state
    EM-->>App: managed Product
    App->>App: product.changePrice(125)
    Note over App,PC: Java state changes; SQL UPDATE may not have run yet
    App->>EM: flush() / commit()
    EM->>PC: dirty checking
    PC-->>EM: price dirty
    EM->>DB: UPDATE product ... WHERE version=0
    DB-->>EM: affected rows = 1
    EM-->>App: flush complete
    App->>EM: commit transaction
    EM->>DB: COMMIT
~~~

The sequence illustrates an entity already in the DB with flush occurring before commit. In a Hibernate/JPA environment, internal actions can interleave differently, flush can occur before a query, or updates can be generated in an order optimized by ActionQueue.

### Three Easily Confused Milestones

| Milestone | State |
|---|---|
| After `changePrice(125)` | Java object has the new price; DB may still be at 100. |
| After successful `flush()` | Change SQL has been sent within the transaction; DB has not necessarily committed. |
| After successful `commit()` | Transaction is confirmed; successful changes become committed data. |

If the transaction rolls back after flush, the 125 price can be discarded in the DB even while the Java object in memory still holds 125. After a rollback, you should not continue treating that context's managed state as a reliable source for further writes; end/clear the context per ownership and start a new unit of work.

## 9. What Is `flush()`, and How Does It Differ from `commit()`?

**Flush** synchronizes pending changes in the persistence context into necessary SQL. **Commit** confirms the database transaction.

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

Product product = entityManager.find(Product.class, 42L);
product.changePrice(new BigDecimal("125.00"));

entityManager.flush(); // SQL UPDATE may execute here
// Can still roll back.
tx.commit();            // Confirms the transaction.
~~~

Hibernate can auto-flush when a transaction commits or before certain queries; the application does not need to call `flush()` after every setter. Calling flush too frequently loses opportunities to coalesce multiple changes, increases round trips, and reduces batching.

### Flush Modes

JPA/Hibernate provides modes to control flush timing. Two key JPA modes:

- `FlushModeType.AUTO`: the provider is responsible for ensuring query results reflect pending updates that could affect the query, and typically flushes before commit. Hibernate can decide to flush before relevant queries based on query spaces.
- `FlushModeType.COMMIT`: defers flush in query scenarios per JPA semantics; the degree to which query results reflect unflushed changes is unspecified by the spec, while updates still need to be synchronized at commit.

Native Hibernate also has modes such as `ALWAYS`, `COMMIT`, and `MANUAL` depending on API/version. Do not treat `FlushModeType.COMMIT` as a way to completely disable dirty checking or guarantee no query sees pending changes in the same context.

### AUTO Flush Before a Query

~~~java
tx.begin();
Product product = entityManager.find(Product.class, 42L);
product.changePrice(new BigDecimal("125.00"));

long count = entityManager.createQuery(
    "select count(p) from Product p where p.unitPrice >= :min",
    Long.class
).setParameter("min", new BigDecimal("120.00"))
 .getSingleResult();

tx.commit();
~~~

With the appropriate flush mode, Hibernate can flush `UPDATE product` before `SELECT count` because the query reads a table containing related pending changes. However, do not conclude that every query triggers a flush; it depends on flush mode, query type, native/JPA API, transaction, and how Hibernate determines overlap.

## 10. At Flush Time, How Does Hibernate Compare State?

In standard snapshot-based checking, Hibernate may follow a logical sequence:

1. Iterate through managed entity entries requiring inspection.
2. Retrieve current mapped property values.
3. Determine property dirtiness per type/mutability metadata and loaded state.
4. Determine whether entity/table updates, version increments, and optimistic-locking fields are needed.
5. Create/update mutation actions (typically via ActionQueue).
6. Generate SQL through JDBC in an order respecting constraints/cascades/batching.

~~~text
Loaded State          Current State
--------------        --------------
name = "Book"         name = "Book"
price = 100           price = 125
active = true         active = true
      \                 /
       \---- compare --/
              |
          Dirty: price
              |
        UPDATE necessary?
              |
          SQL mutation
~~~

This is not a crude `equals()` loop over every Java field. Hibernate knows which fields are persistent, which types use converters/custom types, which associations are entity references, which fields are generated/read-only/non-updatable, and which collections have their own lifecycle. A `@Transient` property is not part of ORM dirty checking.

### Example of an Unpersisted Field

~~~java
@Transient
private String formattedPrice;
~~~

If only `formattedPrice` is modified, Hibernate has no reason to write this column because it is not mapped to the database. Similarly, local variables outside the entity are unrelated to dirty checking.

### Only Writable Properties Affect SQL

~~~java
@Column(name = "created_at", updatable = false)
private Instant createdAt;
~~~

If `createdAt` is changed in Java, Hibernate will not include it in column updates per the `updatable = false` metadata; however, the Java object can still hold the new value until refreshed/reloaded. **Changing Java state** and **changes permitted to be written to the DB** are two separate things.

## 11. Specifying `@DynamicUpdate`: Dirty Checking and SQL Column Lists

Example:

~~~java
@Entity
@org.hibernate.annotations.DynamicUpdate
@Table(name = "product")
public class ProductDynamic {
    @Id
    private Long id;

    private String displayName;
    private BigDecimal unitPrice;
    private boolean active;
}
~~~

`@DynamicUpdate` is a Hibernate-specific annotation requesting dynamic update SQL generation based on detected dirty properties, when applicable. Compare:

~~~sql
-- Without dynamic update, illustrative fixed shape:
UPDATE product
SET display_name=?, unit_price=?, active=?, version=?
WHERE id=? AND version=?;

-- With @DynamicUpdate, when only unit_price changes:
UPDATE product
SET unit_price=?, version=?
WHERE id=? AND version=?;
~~~

These SQL statements are illustrative only. Actual SQL also depends on naming, table mappings, generated fields, lock style, and versioning. `@DynamicUpdate` **is not a switch to enable dirty checking**; standard managed entities are already dirty-checked. The annotation affects building `UPDATE` for dirty properties, not whether Hibernate stops tracking other fields.

### Trade-offs

- Updating fewer columns can reduce redundant writes and benefit certain wide-table workloads.
- Each combination of dirty fields can produce a different SQL shape, reducing prepared statement reuse and JDBC batching opportunities.
- Measure on the specific database/workload; do not add `@DynamicUpdate` to every entity by default.

## 12. `@Version`: Snapshots Do Not Replace Optimistic Locking

Suppose two transactions load product at version 0:

~~~text
Session A                        Session B
Load price=100, version=0       Load price=100, version=0
Change price=120                Change price=130
Flush/commit                    Flush/commit
~~~

Without an appropriate concurrency mechanism, the later transaction can overwrite the earlier transaction's changes (**lost update**). `@Version` lets Hibernate perform optimistic locking by checking the loaded version:

~~~sql
UPDATE product
SET unit_price = 120.00, version = 1
WHERE id = 42 AND version = 0;
~~~

If transaction A already committed version 1, B's SQL with `WHERE version=0` typically affects 0 rows. Hibernate detects this and throws an optimistic locking exception (exact exception type depends on API and scenario).

### Snapshots and Versions Have Different Responsibilities

| Component | Role |
|---|---|
| **Loaded snapshot** | Identifies which fields/properties changed within the context (and supports SQL mutations per mapping). |
| **`@Version`** | Detects whether the row was updated by another transaction since the loaded version. |
| **Transaction isolation** | Governs how a transaction sees concurrent database changes. |
| **DB constraints** | Protects uniqueness, FKs, checks, and invariants that the ORM cannot replace. |

Snapshots are kept **in the persistence context**, not as a global database synchronization lock. `@Version` also does not protect business conditions in other tables unless the mapping includes them in version checking; invariants spanning multiple rows may require dedicated locking/constraints/atomic SQL.

### Version Does Not Necessarily Update on Every Change Outside the Entity

Adding a child to an inverse `@OneToMany(mappedBy = "...")` may affect the child table, while whether the parent's version updates depends on the mapping and optimistic locking semantics. Do not conclude "any change in an aggregate always increments `@Version` on the root" without designing and verifying it.

## 13. Dirty Checking for Collections Is More Complex Than Single Fields

A parent entity:

~~~java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    public void addLine(OrderLine line) {
        lines.add(line);
        line.attachTo(this);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.attachTo(null);
        }
    }
}

@Entity
public class OrderLine {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    void attachTo(PurchaseOrder order) {
        this.order = order;
    }
}
~~~

The condensed code focuses on the relationship; a complete implementation needs a no-arg constructor, imports, and appropriate domain invariants.

Hibernate typically attaches wrappers such as `PersistentBag`, `PersistentList`, or `PersistentSet` (depending on mapping/version) to track collections. It can retain a membership/order snapshot or a specific mechanism for queued operations, rather than merely comparing a Java `List` variable against a root entity snapshot.

~~~text
Order.lines loaded snapshot: [line #1, line #2]
Order.lines current:         [line #1, line #2, line #3]
                                               + new
~~~

Depending on cascade, ownership, orphanRemoval, and child state, Hibernate may:

- Persist new children.
- Insert/update FKs in the child table.
- Delete orphan children.
- Update a collection table or order column if `@OrderColumn` is used.

### The Owning Side Still Determines the FK

With `@OneToMany(mappedBy = "order")`, `OrderLine.order` is the owning side of the relationship. Adding a child to the list without setting `line.order = parent` can result in the FK not being written properly, even though Hibernate sees the Java collection changed. Therefore, domain helpers must synchronize **both sides**.

### A Collection Snapshot Is Not Each Child's Object Snapshot

A child with a modified `quantity` field can be dirty-checked by Hibernate as its own managed entity. Adding/removing a child from a collection is a relationship/collection modification. The two groups of changes can produce different SQL statements in the same flush.

## 14. Lazy Loading: If Not Loaded Yet, What Snapshot Exists?

Not every association is read when loading the root:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
~~~

When `PurchaseOrder` is loaded, Hibernate may hold an **uninitialized lazy collection wrapper**. It has enough metadata to know the owner/key/loader, yet does not necessarily hold concrete `OrderLine` objects or a full snapshot of collection elements.

~~~text
find(PurchaseOrder, 10)
    |
    +-- PurchaseOrder managed
    +-- lines = lazy collection wrapper (not initialized)

order.getLines().size()
    |
    +-- may trigger SELECT order_line WHERE order_id=10
    +-- hydrate OrderLine instances
    +-- establish appropriate tracking/snapshot
~~~

The behavior of `size()` can depend on extra-lazy collection support/mapping type, not always needing to load all elements. Do not assume "the context loaded the parent" means "the entire collection is loaded and has snapshots for every child".

### `LazyInitializationException`

~~~java
PurchaseOrder order;
try (Session session = sessionFactory.openSession()) {
    order = session.find(PurchaseOrder.class, 10L);
}

// Session is closed, lines not yet loaded:
int count = order.getLines().size();
// May throw LazyInitializationException.
~~~

To retrieve data needed for an API, design fetch plans/projections within an active transaction. Do not turn every relationship into `EAGER` merely to avoid the exception; EAGER can trigger excess SQL or N+1 queries.

## 15. Hibernate Proxies and When Entity State Is Actually Loaded

`getReference()` can create a reference/proxy without querying the database yet:

~~~java
Product ref = entityManager.getReference(Product.class, 42L);
// Hibernate may not have SELECTed product at this step.

String name = ref.getDisplayName();
// Accessing a property may initialize the proxy and SELECT.
~~~

Do not assume that when `getReference()` returns, complete entity state/snapshot already exists. The proxy may know only the entity type and identifier, while initialization occurs when data is actually needed.

Some mappings use bytecode enhancement instead of traditional proxies or have an already-managed entity, producing different behavior. `getReference()` also may not verify row existence immediately; errors can appear when the proxy is accessed.

### The Nature of Proxies Differs from the Nature of Dirty Checking

Proxies address **when to load state**. Dirty checking addresses **how to detect that a managed entity's state changed**. The two mechanisms are related but not identical. If a proxy is uninitialized and has no modified fields, Hibernate does not necessarily need to load the entire entity just to flush.

### Can Basic Fields Be LAZY?

~~~java
@Basic(fetch = FetchType.LAZY)
@Column(name = "large_description")
private String largeDescription;
~~~

`FetchType.LAZY` on a basic field is a JPA hint; Hibernate may require bytecode enhancement or specific mapping to lazily load basic attributes. Consequently, state snapshots/tracking for unloaded fields have dedicated markers/methods, and you should not assume Hibernate copied every column immediately when the root entity was queried.

## 16. Snapshot-Based Dirty Checking and Bytecode Enhancement

Hibernate commonly uses **diff-based dirty checking**: at flush time it compares current managed state with loaded state. For entities with many fields, comparing every attribute across many managed entities has CPU/memory overhead.

Hibernate also supports **bytecode enhancement** to weave direct property-change tracking into classes. When configured/supported, an enhanced entity can record field assignments and help the provider know which fields are dirty candidates:

~~~text
Without enhancement:
  flush -> get current state -> compare with loaded state -> find dirty fields

With appropriate enhancement:
  setter / field write -> dirty marker recorded
  flush -> read dirty metadata and process further per mapping
~~~

### Do Not Equate Every Change with a Setter Assignment

For mutable objects:

~~~java
product.getTags().add("new");          // collection mutation
product.getLastCheckedAt().setTime(0); // mutable Date mutation
~~~

Not every change goes through an entity setter. Enhanced dirty tracking observes only the types of operations supported by instrumentation and the provider; mutable basic types, custom types, embeddables, and collection wrappers still require proper snapshot/mutability semantics.

### Does Bytecode Enhancement Eliminate All Snapshots?

Do not claim that. Hibernate still needs substantial information for versioning, loading, optimistic locking, collections, loaded associations, callbacks, and internal state management. Enhanced dirty tracking **can reduce comparison work for certain entities/properties**, yet does not turn the persistence context into a bag of setters with no snapshots or metadata.

### How to Enable Enhancement

Hibernate provides bytecode enhancement via build-time plugins or runtime mechanisms depending on version and framework. Exact configuration syntax and supported enhanced features vary by Hibernate release, so consult documentation for the exact Hibernate ORM version in use. Do not conclude that simply running Hibernate 6 means every entity is enhanced the same way.

## 17. Mutable Basic Types and Custom Value Types

A Java field can hold a mutable object:

~~~java
@Temporal(TemporalType.TIMESTAMP)
private java.util.Date lastCheckedAt;
~~~

If code mutates it in place:

~~~java
product.getLastCheckedAt().setTime(System.currentTimeMillis());
~~~

Dirty checking only works properly when Hibernate understands this data type is mutable and uses appropriate snapshot/copy/comparison semantics. If a custom `UserType` or JSON type is mistakenly declared immutable, Hibernate may reuse the same reference or fail to detect mutations as the developer expects.

### Value Comparison Does Not Always Equal Java Reference Comparison

Some types have special equality rules. For example:

~~~java
new BigDecimal("10.0").equals(new BigDecimal("10.00")) // false
new BigDecimal("10.0").compareTo(new BigDecimal("10.00")) == 0 // true
~~~

Hibernate uses its type system and mapping to determine value equality/dirty semantics; do not infer every case solely from `==` or `Object.equals()` on a field. For currency, standardize precision/scale per domain/schema to prevent redundant writes or formatting discrepancies.

### JSON or Mutable Embeddables

~~~java
@Embeddable
public class ProductDimensions {
    private BigDecimal width;
    private BigDecimal height;
    // ...
}
~~~

When embeddable fields change, Hibernate must track embedded state into the owning entity. With JSON columns/custom converters, whether calling `product.getSettings().put(...)` is detected depends on mutability metadata and implementation. A safer approach in many cases is creating a new **immutable value object** and replacing the mapped field through a domain method, though that still requires proper mapping support.

## 18. Read-Only Entities: Loading Does Not Mean Dirty-Checking for UPDATE

Some units of work are read-only:

~~~java
@Transactional(readOnly = true)
public ProductView viewProduct(long id) {
    Product product = entityManager.find(Product.class, id);
    return new ProductView(
        product.getId(),
        product.getDisplayName(),
        product.getUnitPrice()
    );
}
~~~

In Spring, `@Transactional(readOnly = true)` is a hint to the transaction manager/provider and may adjust flush modes or read-only hints. It **is not a hard database guarantee** that every write attempt is blocked across all configurations; in particular, do not use this annotation in place of authorization/constraints.

Native Hibernate also has read-only options at the Session/entity/query level:

~~~java
try (Session session = sessionFactory.openSession()) {
    session.setDefaultReadOnly(true);
    Product product = session.find(Product.class, 42L);
    // product is loaded in the corresponding default read-only mode.
}
~~~

For Hibernate read-only entities under appropriate semantics, the provider can skip snapshots for dirty-checking simple properties or skip dirty-checking those fields, reducing overhead. However, **a read-only entity does not necessarily mean collection associations or cascades never generate SQL**, and changes in the Java object can still occur without being persisted.

### `@Immutable`

~~~java
@Entity
@org.hibernate.annotations.Immutable
@Table(name = "country_reference")
public class CountryReference {
    @Id
    private String code;

    @Column(name = "display_name")
    private String displayName;
}
~~~

`@Immutable` is a Hibernate-specific annotation expressing that the entity is not updated via normal mechanisms. Hibernate can optimize snapshots/dirty checking for immutable entities; if the application mutates Java fields, do not expect Hibernate to write an `UPDATE`. Use it when the domain truly forbids modifying the entity, not to "boost performance" while still mutating data via entity methods.

### Read-Only Differs from Detached

A read-only entity can still be **attached to the persistence context** and looked up by identity; a detached object no longer belongs to the context. Do not use `Session.setDefaultReadOnly(true)` as a way to "detach" all objects.

## 19. `detach`, `clear`, `close`: Where Do Snapshots and Dirty Checking Go?

~~~java
Product product = entityManager.find(Product.class, 42L);
entityManager.detach(product);
product.changePrice(new BigDecimal("140.00"));
~~~

After `detach(product)`, the current context no longer tracks dirty changes on this instance. If the transaction commits afterward without an appropriate reattach/merge operation, the price of 140 on the detached instance will not be automatically written to the DB.

Operations:

| Operation | Scope | Main Consequence |
|---|---|---|
| `detach(entity)` | One entity (and cascade DETACH if declared) | Object is no longer managed in the current context. |
| `clear()` | Entire persistence context | All managed entities are detached; unflushed pending changes may not be written. |
| `close()` | Application-managed EntityManager/Session | Releases context/resources; instances become detached. |
| `flush()` | Synchronizes pending changes | Sends SQL, while keeping entities managed; does not detach. |
| `refresh(entity)` | Specified managed entity | Reloads state from DB and replaces state in context per refresh semantics. |

### Caution with `clear()` Before Flush

~~~java
tx.begin();
Product product = entityManager.find(Product.class, 42L);
product.changePrice(new BigDecimal("150.00"));

entityManager.clear();
tx.commit();
~~~

Without flushing before clearing, pending changes can be dropped from the unit of work. After `clear()`, `product` is detached; Hibernate no longer tracks its setters or current state in the context.

### Does Flush Then Clear Equal Commit?

No:

~~~java
product.changePrice(new BigDecimal("150.00"));
entityManager.flush();  // SQL UPDATE has been sent in the transaction
entityManager.clear();  // detaches everything
tx.rollback();          // DB rolls back the update
~~~

Clear only affects managed state in Java, not committing the transaction. After a rollback, do not continue trusting the old snapshot or assume the application heap automatically reverts to the committed price.

## 20. `merge`: Which Snapshot Is Used After a Detached Object Returns?

A detached entity can be passed across multiple layers:

~~~java
Product detached = loadProductFromPreviousSession(42L);
detached.changePrice(new BigDecimal("160.00"));

EntityTransaction tx = entityManager.getTransaction();
tx.begin();

Product managed = entityManager.merge(detached);
tx.commit();
~~~

`merge()` returns a **managed instance**. Hibernate copies state from the detached object into the corresponding managed instance (possibly loading the current row or reusing an already-managed instance). Context dirty checking afterward relies on the state/metadata of the **managed instance**, rather than continuing to track setters on the original detached object.

~~~java
System.out.println(detached == managed); // typically false
System.out.println(
    detached.getId().equals(managed.getId())
); // same persistence identity if the row exists
~~~

After merge:

~~~java
managed.changePrice(new BigDecimal("170.00"));  // managed, tracked
detached.changePrice(new BigDecimal("180.00")); // detached, not auto-tracked
~~~

For DTOs from an API, it is usually safer to **load the current managed entity and apply intentional changes** rather than merging an entire detached graph from the client. This avoids accidentally copying null/stale fields, unintended relationship cascades, and orphan deletions caused by incomplete collections.

### What If Multiple Detached Copies Have the Same ID?

If a graph contains multiple detached copies of the same entity identity with different states, merge may fail or behave according to Hibernate's entity copy observer policy. Do not attempt to resolve conflicts via "last object wins" without business rules. Use version/concurrency control and a controlled single source of changes.

## 21. `refresh`: DB Can Overwrite Unflushed Changes in Java

~~~java
tx.begin();

Product product = entityManager.find(Product.class, 42L);
product.changePrice(new BigDecimal("175.00"));

entityManager.refresh(product);

System.out.println(product.getUnitPrice());
// Price may revert to the re-read DB price.

tx.commit();
~~~

`refresh()` asks Hibernate to re-fetch state from the database for a managed entity per mapping/fetch behavior, replacing existing state. It is useful when synchronizing data updated outside the context, yet **can discard unflushed changes** on the object.

Distinction:

- `refresh`: reloads the managed entity from the DB, updating the existing object's state.
- `clear`: stops managing all entities, does not auto-reload.
- `merge`: copies state from a detached object into a managed instance.
- `flush`: pushes changes from the context to the DB, not refreshing from the DB.

### With Transaction Isolation and Caches

`refresh()` does not guarantee "seeing the newest system-wide value" if the transaction's isolation holds its own snapshot or a concurrent transaction has not committed yet. You may need to end the transaction and open a new one to observe the newest state, depending on DB isolation and business needs.

## 22. Normal Queries Do Not Necessarily Update Existing Managed Objects

Suppose `Product#42` is managed with price 100. Another transaction commits price 120. If the current context runs:

~~~java
Product first = entityManager.find(Product.class, 42L);

List<Product> rows = entityManager.createQuery(
    "select p from Product p where p.id = :id",
    Product.class
).setParameter("id", 42L)
 .getResultList();
~~~

Hibernate may run the SQL query, yet when rows are materialized, the identity map finds the existing managed entity and generally does not arbitrarily overwrite its state with new query data. The query result can still be the `first` reference with the old snapshot in the context. **Running an HQL query is not an automatic refresh command for managed objects.**

This is one reason developers are surprised when SQL logs show a `SELECT` while getters still return the earlier price. To decide what to do, check:

- Did the persistence context already manage the entity before the query?
- Which DB version does transaction isolation allow seeing?
- Does the entity have pending changes in Java?
- Is `refresh`, detach/clear then reload, or a new transaction needed?

Do not fix this by arbitrarily calling `clear()` mid-transaction when pending writes exist; changes may be lost.

## 23. Bulk HQL/JPQL UPDATE Bypasses Per-Entity Dirty Checking

A crucial distinction:

~~~java
int count = entityManager.createQuery(
    """
    update Product p
    set p.active = false
    where p.unitPrice <= :limit
    """
).setParameter("limit", new BigDecimal("10.00"))
 .executeUpdate();
~~~

A bulk update is a query-level data command translated by Hibernate into appropriate SQL. It **does not invoke `product.deactivate()` on each managed entity one by one**, nor does it perform dirty checking/callbacks/version updates like normal per-entity edits.

If the context currently holds:

~~~java
Product managed = entityManager.find(Product.class, 42L);
// active = true in Java

entityManager.createQuery(
    "update Product p set p.active = false where p.id = :id"
).setParameter("id", 42L)
 .executeUpdate();

// managed.active may still be true because the context has not been resynced.
~~~

The SQL database may have updated the row, yet the managed object still holds the old state/snapshot. This is a **stale persistence context**.

### Managing State After Bulk DML

An intentional approach:

1. Flush pending changes you want to keep before bulk DML.
2. Execute bulk `UPDATE`/`DELETE` in an appropriate transaction.
3. `clear()` or `refresh()` affected entities before relying on their state, when business rules allow.
4. Consider cache invalidation and versioning of affected entities.

~~~java
entityManager.flush();

int affected = entityManager.createQuery(
    "update Product p set p.active = false where p.id = :id"
).setParameter("id", 42L)
 .executeUpdate();

entityManager.clear();
Product reloaded = entityManager.find(Product.class, 42L);
~~~

**There is no universal "always clear after every bulk DML" rule** for all systems: clear can discard unflushed managed changes and detach objects that downstream code still uses. Design transaction boundaries and updated data cleanly.

### Bulk DML and `@Version`

Standard JPA bulk updates do not automatically increment/check versions like per-entity dirty checking with `@Version`. Hibernate HQL has special syntax/capabilities such as versioned updates in appropriate cases, yet bulk DML should not be assumed equivalent to editing each managed entity. If optimistic-locking semantics are needed, design explicit predicates/version handling and inspect generated SQL.

## 24. Native SQL and Changes Outside Hibernate Can Make Snapshots Stale

Native SQL:

~~~java
entityManager.createNativeQuery(
    "update product set unit_price = 200.00 where id = 42"
).executeUpdate();
~~~

Or another application updating the DB can cause a managed entity in the current context to no longer reflect DB values. Hibernate does not automatically know about every change outside the persistence context to update state and loaded snapshots.

Example:

~~~text
Context A:
  managed Product/42: price=100, loaded snapshot=100

External SQL:
  UPDATE product SET price=200 WHERE id=42

Context A:
  object still has price=100 (if not refreshed)
~~~

If context A later edits another field and Hibernate generates a multi-column UPDATE, there is a risk of overwriting price 200 with stale state unless optimistic locking, dynamic SQL, or proper concurrency control is present. With `@Version`, external writers must also follow the version protocol if the ORM is expected to detect conflicts; SQL updates bypassing version can break optimistic locking assumptions.

### Second-Level Cache Can Also Be Stale

If the second-level cache is enabled, bulk/native/external updates need an appropriate cache invalidation policy. Hibernate can manage some invalidation for known query spaces, yet cannot auto-detect every SQL command from external tools. Do not use caching as a replacement for transaction isolation/versioning.

## 25. First-Level Cache, Second-Level Cache, and Query Cache Differ

| Mechanism | Scope | Impact on Loading and Dirty Checking |
|---|---|---|
| **Persistence context / first-level cache** | One `Session`/`EntityManager` | Holds managed instances, entity identity, and state metadata; dirty checking operates here. |
| **Second-level cache** | Can be shared across sessions via SessionFactory/provider | Stores entity/collection state per config to reduce DB reads; each context still creates/manages separate instances. |
| **Query cache** | Query results per Hibernate caching mechanism | Can store identifiers/scalars/query result metadata; does not replace first-level managed objects and dirty checking. |

A `Product` object in Session A and a `Product` object in Session B can be hydrated from the same cached state yet remain **two different Java instances**. Each context's state snapshot relates to data loaded into that context at its own time.

### A Cache Hit Does Not Mean "Immutable" Data

If the application requires strong freshness, coordinate cache concurrency strategy, DB transaction isolation, and cache invalidation. Dirty checking still relies on the state the context manages, rather than re-reading the database on every flush just to verify no field changed.

## 26. `StatelessSession`: When Normal State Management Is Absent

Hibernate provides `StatelessSession` for certain data-manipulation scenarios without a persistence context like a standard `Session`. This mechanism has no automatic dirty checking of managed entities, no stateful-session-style first-level entity cache, and significantly different cascade/collection handling rules.

~~~java
try (StatelessSession session = sessionFactory.openStatelessSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Product product = session.get(Product.class, 42L);
        product.changePrice(new BigDecimal("210.00"));
        session.update(product); // write operation must be requested explicitly
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
~~~

This example illustrates native Hibernate syntax per an appropriate version API. `StatelessSession` is a different tool from `EntityManager`/stateful `Session`; do not assume cascades, lazy collections, events, write-behind, and batching work identically.

**Key comparison:** in a stateful session, `product.changePrice(...)` on a managed object suffices for dirty checking at flush. In a stateless session, you must call the appropriate explicit operation to write changes.

### When to Consider `StatelessSession`?

Batch/ETL tasks or simple data processing with minimal requirements for entity graphs, cascades, and persistence context may consider it. However, you must explicitly design insert/update/delete operations, transactions, caches, versions, and data synchronization. Do not use stateless merely to "turn off dirty checking for speed" while still expecting full managed-entity semantics.

## 27. Memory Limits When Loading Very Many Entities

The identity map and snapshots have a memory cost. If you load 100,000 products into a single persistence context:

~~~java
List<Product> products = entityManager.createQuery(
    "select p from Product p",
    Product.class
).getResultList();
~~~

the application can hold many Java entity instances, loaded states, association wrappers, and metadata until the context is cleared/closed. Dirty checking at flush must also inspect a larger number of managed entities.

### Batch Processing

A pattern for batch updates:

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

for (int i = 0; i < productIds.size(); i++) {
    Product product = entityManager.find(
        Product.class, productIds.get(i)
    );
    product.deactivate();

    if ((i + 1) % 50 == 0) {
        entityManager.flush();
        entityManager.clear();
    }
}

entityManager.flush();
tx.commit();
~~~

Meaning:

- `flush()` writes pending changes within the transaction.
- `clear()` releases context managed references/metadata, curbing memory growth.
- Old entities after clear become detached; do not continue modifying them expecting automatic dirty checking.

When processing huge datasets, a single long transaction can cause large locking/undo logs; design batch transactions/chunk commits suited to business atomicity. Also check query paging/streaming, connection pools, and JDBC batch settings.

### Do Not Clear Before Flushing

~~~java
product.deactivate();
entityManager.clear(); // pending change may be discarded!
~~~

This is an easy mistake when trying to optimize memory. With complex cascade/collection graphs, mid-loop flush/clear must consider ownership and objects that still need to stay managed in later steps.

## 28. Detecting Changes Does Not Mean Saving Each Setter Immediately

A code path:

~~~java
Product product = entityManager.find(Product.class, 42L);

product.rename("New title");
product.changePrice(new BigDecimal("225.00"));
product.deactivate();
~~~

Hibernate is not required to send three separate `UPDATE`s right after the three setters. During dirty checking at flush, the provider usually generates **one entity UPDATE** matching the final state and mapping:

~~~sql
UPDATE product
SET display_name=?, unit_price=?, active=?, version=?
WHERE id=? AND version=?;
~~~

This is part of **transactional write-behind** and the unit of work. Hibernate can coalesce updates into a SQL action and execute in an appropriate order/batch.

### Can an UPDATE Happen Mid-Code?

Circumstances can trigger SQL earlier than commit, such as explicit `flush()`, queries requiring AUTO flush, locks/ID generation/callbacks, or specific APIs. Do not rely on "SQL only happens at commit" as an absolute rule.

### Changing and Changing Back

~~~java
product.changePrice(new BigDecimal("225.00"));
product.changePrice(new BigDecimal("100.00"));
~~~

If the initial snapshot was 100 and no other property is dirty, snapshot-based dirty checking generally sees the final state is unchanged and may skip updating the product. Enhanced dirty flags, versions, callbacks, and custom types can introduce variations. The principle is that **the ORM cares about state needing synchronization**, not logging every setter invocation sequentially like event sourcing.

## 29. Transaction Boundaries and Flush Failures

A unit of work should handle exceptions and rollbacks explicitly:

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();
try {
    Product product = entityManager.find(Product.class, 42L);
    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }

    product.changePrice(new BigDecimal("250.00"));
    entityManager.flush();
    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }
    throw failure;
}
~~~

This example uses an application-managed `RESOURCE_LOCAL` EntityManager. With Spring `@Transactional` or JTA/container-managed transactions, the framework owns the transaction; do not call `getTransaction()`/`commit()`/`rollback()` manually as above.

If `flush()` hits a constraint violation/optimistic-locking error, the transaction usually must roll back and the persistence context may no longer be safe to continue working with. Do not try fixing a few fields and committing again on the same Session that just hit a SQL exception; create a new unit of work after rollback per the framework.

### Commit Errors Can Differ from Flush Errors

The database can check deferred constraints at commit time, or the network can fail leaving the client uncertain whether commit succeeded. Hence, a successful `flush()` **does not guarantee** transaction commit will succeed. Sensitive operations need idempotency/recovery or outcome verification per transaction semantics.

## 30. Monitoring with SQL Logging and Statistics

In a test environment with Spring Boot + Hibernate 6:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

The bind-parameter logger name in Hibernate 5 differs from Hibernate 6; do not leave bind value TRACE enabled in production if sensitive data is present.

You can enable:

~~~properties
hibernate.generate_statistics=true
~~~

to gather Hibernate-supported metrics such as entity loads, fetches, updates, flushes, and statements (exact counters vary by version). These can be viewed via `SessionFactory.getStatistics()` in native Hibernate or framework monitoring tools.

### Observation Exercise

1. Enable SQL logging in a learning environment.
2. Within a transaction, call `find(Product.class, id)` and inspect the `SELECT`.
3. Call `find` again with the same ID and observe that typically no additional `SELECT` is issued due to the first-level cache.
4. Change a managed field without flushing yet; observe there is not necessarily an `UPDATE` yet.
5. Call `flush()`, observe the SQL update/affected rows and version.
6. Call `clear()` and `find` again; a new SELECT/second-level cache load may occur.
7. Execute `refresh()`, `merge()`, and bulk updates to see the difference between managed state tracking and direct SQL changes.

Do not infer exact JDBC round-trip counts solely from SQL log line counts: drivers can batch statements, and statement logging vs. actual network activity are two different layers.

## 31. Debugging Why Hibernate Did Not UPDATE

Common causes:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Field edited, no UPDATE | Entity is detached, context cleared/closed, or transaction did not flush/commit | Check `entityManager.contains(entity)`, transaction, and flush mode. |
| Field edited, DB value unchanged | Field is `@Transient`, `updatable=false`, entity is read-only/`@Immutable` | Check mapping and read-only flags. |
| No UPDATE when setting same value | Current snapshot equals final state | Inspect loaded/current values and SQL at flush. |
| UPDATE ran, yet change vanished later | Transaction rolled back/commit failed | Check transaction logs and exceptions. |
| Mutable JSON/Date changed, undetected | Inappropriate custom mutability metadata/dirty tracking | Check type mapping, snapshot copying, and enhanced tracking. |
| Child collection changed, FK unchanged | Modified only inverse `@OneToMany(mappedBy)`, missed owning `@ManyToOne` | Synchronize both sides via domain helpers. |
| After HQL bulk update, getter returns old price | Stale managed context | Clear/refresh/reload per transaction and business requirements. |
| UPDATE runs even when changing one field | SQL shape without `@DynamicUpdate`, or version/other generated fields | Read SQL and mapping; dirty checking may still detect only one field. |
| Two SELECTs, yet still same old state | Identity map returns managed instance | Use refresh/new transaction when fresh DB state is genuinely needed. |
| Flush consumes high CPU/memory | Too many managed entities and collection snapshots | Review batching strategy, projections, flush/clear, and read-only mode. |

### Do Not Debug by Checking `entity == detachedCopy`

Two objects representing the same DB row can be two different Java instances. Dirty checking only tracks the **managed instance** in the current context. Use `entityManager.contains()` and identifier/entity type to determine state, rather than relying purely on reference equality across sessions.

## 32. Misconceptions About Snapshots and Dirty Checking

### 32.1. "Hibernate Creates a Complete Clone of the Java Entity"

Not necessarily. A snapshot is a representation of persistent state per property metadata, which may be a value array/internal structure or enhanced dirty flags; do not imagine there is always an exact deep clone of the object graph.

### 32.2. "The Snapshot Is the Latest Data in the DB"

No. A snapshot typically reflects the context/data at load time or most recent sync. External updates, transaction isolation, caches, and native SQL can cause it to diverge from the current database.

### 32.3. "Only Fields with Public Setters Can Be Dirty-Checked"

No. Hibernate supports field access and can dirty-check persistent fields mutated via domain methods, reflection/enhanced access, or other methods per mapping. What matters is that the mapped field of a managed entity changes state properly.

### 32.4. "You Must Call `update()` After a Setter"

Not for managed entities. Setters mutate state; dirty checking at flush handles updates. For detached entities, setters not being tracked is why merging/loading a managed entity is needed.

### 32.5. "Once Flushed, It Is Committed"

No. Flush sends SQL inside an active transaction; rollback can still undo changes.

### 32.6. "Only `@DynamicUpdate` Lets Hibernate Detect Dirty Fields"

No. Dirty checking is a core mechanism; `@DynamicUpdate` affects the UPDATE SQL shape for dirty fields when applicable.

### 32.7. "Every Property Change Increments Version"

Version handling depends on field type, mapping, optimistic locking exclusions, dirty rules, collections, and operations outside the ORM. Do not use `@Version` to assume all DB data is locked at the business level.

### 32.8. "Bulk Update Will Update Managed Objects"

No. Bulk HQL/JPQL DML does not sync individual objects in the context like dirty checking. A clear/refresh strategy or transaction separation is needed.

### 32.9. "`Session.setDefaultReadOnly(true)` Makes Entities Detached"

No. Read-only entities can remain managed, with the identity map still active; only snapshot/dirty-checking and persistence policies differ.

### 32.10. "Simply Calling `clear()` Saves Memory Without Losing Data"

No. Clear can discard unflushed pending changes and detach all entities from the context; batch boundaries must be designed explicitly.

## 33. Lab Exercise A: One Entity, One Snapshot, One UPDATE

Goal: observe loaded state and current state:

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

Product p = entityManager.find(Product.class, 42L);
BigDecimal before = p.getUnitPrice();

p.changePrice(before.add(new BigDecimal("5.00")));

// Print state in Java:
System.out.println("before = " + before);
System.out.println("current = " + p.getUnitPrice());

entityManager.flush();
tx.commit();
~~~

Observe `SELECT` and `UPDATE` in the logs and watch version increment on successful update. After commit, create a new EntityManager (or clear the context per appropriate ownership), reload Product#42, and check the new price.

Try a variation: set the price back to the exact initial price before flushing. Observe whether SQL still has an UPDATE in your current Hibernate configuration.

## 34. Lab Exercise B: Same Context, Different Context, and Refresh

In context A:

~~~java
Product a1 = emA.find(Product.class, 42L);
Product a2 = emA.find(Product.class, 42L);
System.out.println(a1 == a2); // typically true
~~~

In context B:

~~~java
Product b1 = emB.find(Product.class, 42L);
System.out.println(a1 == b1); // typically false
~~~

If transaction B commits a change, observe context A before/after `refresh(a1)` under transaction isolation. Note clearly:

- Do `a1`/`a2` share the same Java reference?
- Does `b1` have the same ID?
- Does A see B's change immediately?
- What state did `refresh` load?

The goal is not to predict identical isolation behavior everywhere, but to distinguish **per-context identity maps** from **DB data at transaction read time**.

## 35. Lab Exercise C: Detached Objects Are Not Dirty-Checked

~~~java
tx.begin();

Product p = entityManager.find(Product.class, 42L);
entityManager.detach(p);
System.out.println(entityManager.contains(p)); // false

p.changePrice(new BigDecimal("300.00"));
tx.commit();
~~~

Reload the row in a new context to see that modifying a detached object does not by itself generate a SQL update. Then practice:

~~~java
tx.begin();
Product managed = entityManager.merge(p);
entityManager.flush();
tx.commit();
~~~

Observe the instance returned from `merge`, the SQL update, and the transaction. On a schema with `@Version`, if the row was modified concurrently, merge/flush may throw an optimistic-lock exception; that behavior must be handled rather than ignored.

## 36. Lab Exercise D: Flush, Clear, and Rollback

~~~java
tx.begin();

Product p = entityManager.find(Product.class, 42L);
p.changePrice(new BigDecimal("350.00"));

entityManager.flush();
entityManager.clear();
tx.rollback();
~~~

Although `flush()` may have sent `UPDATE`, the DB row was not committed and rollback discards the change. Object `p` in Java can still hold price 350 and is detached. In a new transaction, query the DB to confirm the committed price remains at its prior state.

Retry with `clear()` **before** `flush()` and no other changes: observe why the pending update is not written.

## 37. Lab Exercise E: Bulk DML Creates a Stale Context

~~~java
tx.begin();

Product p = entityManager.find(Product.class, 42L);
System.out.println("old = " + p.getUnitPrice());

entityManager.createQuery(
    "update Product p set p.unitPrice = :price where p.id = :id"
).setParameter("price", new BigDecimal("400.00"))
 .setParameter("id", 42L)
 .executeUpdate();

System.out.println("managed = " + p.getUnitPrice());

entityManager.refresh(p);
System.out.println("refreshed = " + p.getUnitPrice());

tx.commit();
~~~

Observe SQL from the bulk update and refresh, checking the difference between current managed state and database state. With `@Version`, note that bulk updates may not auto-increment version; run on test data and reset state before repeating with optimistic locking.

## 38. Lab Exercise F: Collections and the Owning Side

Create an order with two lines, commit, then in a new transaction:

1. Load `PurchaseOrder`; observe whether `lines` is lazy or already initialized.
2. Access `order.getLines()` and note the collection-loading SQL.
3. Use the helper to add a new `OrderLine` (updating both the collection and `line.order`).
4. Flush, observe INSERT/UPDATE FK and collection snapshot/dirty tracking.
5. Use the helper to remove a line when the mapping has `orphanRemoval = true`; flush and observe DELETE.
6. Repeat modifying only the inverse list without updating the owning side in a test environment to see that the FK is not driven properly.

Do not replace the entire collection field with `new ArrayList<>()` while the entity is managed without understanding dirty tracking; with cascade/orphanRemoval, replacing the collection wrapper can cause ownership errors or make the ORM interpret it as replacing the entire collection.

## 39. Quick Decision Table

| Need | Appropriate API/Mechanism | Notes |
|---|---|---|
| Read managed entity by ID | `find()` | Prefers first-level identity map; SQL may not run. |
| Obtain reference before state is truly needed | `getReference()` | Lazy proxy may stay uninitialized; row existence check timing varies. |
| Modify a field on a managed entity | Domain setter/method | Dirty checked at flush, no manual update call needed. |
| Send pending changes to DB | `flush()` | Does not commit; rollback can still undo. |
| Confirm entire transaction | Transaction `commit()` | Flush usually participates, though commit can still fail. |
| Stop managing one entity | `detach()` | Edits after detach are not auto-written. |
| Clear management metadata of entire context | `clear()` | Avoid losing pending changes; flush first if needed. |
| Sync managed entity from DB | `refresh()` | Can overwrite unflushed edits. |
| Copy detached state into context | `merge()` | Use the returned managed instance. |
| Read many entities without update tracking | Read-only mode/projection/DTO | Depends on API and mapping; does not make entity detached. |
| Load huge datasets | Batch flush/clear, streaming/projection, or `StatelessSession` when fitting | Consider transaction boundaries/cascades/locking. |
| Direct mass updates | Bulk HQL/JPQL/native SQL | Does not auto-sync managed snapshots; needs clear/refresh/transaction strategy. |
| Optimize UPDATE columns | `@DynamicUpdate` when workload fits | Dirty checking already exists; dynamic SQL has batching trade-offs. |

## 40. Mental Model

~~~text
       LOAD
         |
         v
    SELECT / CACHE STATE
         |
         v
   HYDRATE MANAGED ENTITY
         |
         +--> identity map: EntityKey -> Java instance
         |
         +--> loaded-state metadata / snapshot / dirty tracking
         |
         v
   APPLICATION MUTATES FIELDS
         |
         v
    FLUSH BOUNDARY
         |
         +--> dirty checking: current vs loaded/enhanced state
         |
         +--> INSERT / UPDATE / DELETE / collection actions
         |
         v
      JDBC SQL
         |
         v
   COMMIT or ROLLBACK
~~~

**Object loading** turns stored data into a Java entity and registers managed identity. **Storing state snapshots** is how Hibernate retains baseline info to manage changes, not an independent history system. **Dirty checking** compares current state against known state or uses enhanced dirty-tracking metadata to decide which SQL to write. **Flush** pushes those actions down to the database, while **commit** confirms the transaction.

When an entity remains managed, a domain method like `product.changePrice(...)` is usually enough for Hibernate to track the update. When an entity is detached/read-only, when data is modified via bulk/native SQL, or when lazy collections are unloaded, the mechanics have very different boundaries. Understanding **identity maps, snapshots, lifecycles, and transaction boundaries** helps you write accurate Hibernate code, diagnose cases like "edited but didn't save" or "SQL ran yet getter is still stale", and pick proper optimizations rather than calling `flush()`, `merge()`, or `clear()` out of habit.
