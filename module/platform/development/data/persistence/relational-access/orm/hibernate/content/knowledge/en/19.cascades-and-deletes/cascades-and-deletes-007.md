# ORM Cascade Differs from Database ON DELETE CASCADE

When deleting an order with multiple order lines in Hibernate, two commonly confused mechanisms are **ORM cascade** and the **database foreign key action ON DELETE CASCADE**. Both can make the order lines disappear when the order is deleted, yet they operate at two different layers.

- ORM cascade (`CascadeType.REMOVE`, `CascadeType.ALL`) propagates a lifecycle operation from a parent entity to related entities. Hibernate/JPA manages the child entities, may load them, runs callbacks, and emits SQL.
- Database `ON DELETE CASCADE` is a foreign key rule. When the DB executes a DELETE on a parent row, the DB automatically deletes child rows referencing that parent.

~~~text
ORM cascade:
  entityManager.remove(order)
       |
       +--> Hibernate cascades REMOVE to OrderLine entities
       +--> manages lifecycle/state of child objects
       +--> emits DELETE for child rows
       +--> emits DELETE for parent row

Database ON DELETE CASCADE:
  DELETE FROM purchase_order WHERE id = 42
       |
       +--> FK action is triggered
       +--> database automatically deletes order_line rows with order_id = 42
~~~

Distinguishing them properly avoids foreign key errors, avoids accidentally deleting shared entities, explains why SQL statement counts differ, and keeps persistence contexts/caches consistent.

> **Scope:** This lesson uses Jakarta Persistence (`jakarta.persistence`) and Hibernate ORM 6.x. Hibernate 5 commonly uses `javax.persistence`. `@OnDelete`/`OnDeleteAction` are Hibernate-specific APIs (`org.hibernate.annotations`). Illustrative SQL follows PostgreSQL; DDL, SQL ordering, cache integration, and provider details may vary by Hibernate version, dialect, and DBMS.

## 1. Two Different Cascade Layers

| Criterion | ORM cascade | Database ON DELETE CASCADE |
|---|---|---|
| Where does it live? | Entity association mappings and persistence provider. | Foreign key constraint in the DB schema. |
| Who executes it? | Hibernate/JPA when processing lifecycle operations. | Database engine when parent row is DELETED. |
| Triggered by | PERSIST, MERGE, REMOVE, REFRESH, DETACH per cascade types. | Parent row physically deleted and FK has ON DELETE CASCADE. |
| Cascades persist/merge? | Yes, if PERSIST/MERGE declared. | No. FK action only reacts to parent DELETE. |
| Invokes child @PreRemove? | Yes, if children go through ORM remove lifecycle. | No. Database does not invoke Java callbacks. |
| Aware of managed entities? | Yes; provider manages state and identity. | Unaware of Java objects in Hibernate Session. |
| Effective when deleting via direct SQL? | ORM cascade does not run. | Yes, if actual FK is configured. |
| Requires FK ON DELETE CASCADE? | Not mandatory. | Mandatory. |

**ORM cascade propagates operations between entity objects; database cascade is a referential rule between rows.** The end result can look similar, yet the semantics are not the same.

## 2. PurchaseOrder and OrderLine Domain Example

An order has many lines:

~~~mermaid
classDiagram
    class PurchaseOrder {
        Long id
        String orderNumber
    }
    class OrderLine {
        Long id
        String sku
        int quantity
    }
    PurchaseOrder "1" --> "0..*" OrderLine : contains
~~~

Initial schema:

~~~sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id) REFERENCES purchase_order(id)
);
~~~

Parent entity:

~~~java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(String orderNumber) {
        this.orderNumber = orderNumber;
    }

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
~~~

Child entity:

~~~java
@Entity
@Table(name = "order_line")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    void attachTo(PurchaseOrder order) {
        this.order = order;
    }
}
~~~

`OrderLine.order` is the **owning side** because it maps the `order_id` FK; `PurchaseOrder.lines` is the inverse side due to `mappedBy = "order"`. Domain methods update both sides so the object graph and FK mapping stay consistent.

## 3. What Is ORM Cascade?

JPA cascade specifies whether a lifecycle operation executed on an entity propagates to related entities. Cascade is declared on the association:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = {
        CascadeType.PERSIST,
        CascadeType.MERGE,
        CascadeType.REMOVE
    }
)
private List<OrderLine> lines = new ArrayList<>();
~~~

When calling `entityManager.persist(order)`, the provider can cascade PERSIST to transient children. When calling `entityManager.remove(order)`, the provider cascades REMOVE to child entities per the mapping.

### JPA cascade types

| Cascade type | When does the operation propagate? | Meaning |
|---|---|---|
| PERSIST | Parent is persisted. | Save transient children belonging to the same aggregate. |
| MERGE | Parent is merged. | Merge state of associated entities per cascade. |
| REMOVE | Parent is removed. | Delete associated entities per ORM lifecycle. |
| REFRESH | Parent is refreshed. | Refresh state of associated entities. |
| DETACH | Parent is detached. | Detach associated entities. |
| ALL | All JPA-defined cascade operations. | Shorthand for the operations above. |

`CascadeType.ALL` **does not mean database-cascade everything**. It does not create FK ON DELETE CASCADE, does not add triggers, and does not set up constraints.

### Cascade persist

~~~java
PurchaseOrder order = new PurchaseOrder("PO-1001");
order.addLine(new OrderLine("BOOK-01", 2));
order.addLine(new OrderLine("PEN-02", 5));

entityManager.persist(order);
~~~

If the association has PERSIST cascade, Hibernate can persist the parent and transient children within the same unit of work. Without cascade, the application must persist children separately or use another explicit saving workflow. DB ON DELETE CASCADE does not help save children when creating a parent.

## 4. Cascade REMOVE: Deleting via ORM Lifecycle

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
private List<OrderLine> lines = new ArrayList<>();
~~~

~~~java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);
entityManager.remove(order);
~~~

Hibernate applies remove cascade to child entities. With an FK disallowing deleting the parent before children, the provider must order operations so constraints are not violated, typically deleting child rows before deleting the parent row.

Illustrative SQL:

~~~sql
DELETE FROM order_line WHERE id = ?;
DELETE FROM order_line WHERE id = ?;
DELETE FROM purchase_order WHERE id = ?;
~~~

Real SQL can be batched and varies by child count, collection fetch state, mapping, and Hibernate version. The provider may need to load the collection to execute cascade lifecycles; do not assume `remove(parent)` is always a single SQL statement.

### Lifecycle callback

~~~java
@Entity
public class OrderLine {
    @PreRemove
    void beforeDelete() {
        // Example: record internal business log.
    }
}
~~~

When a child is removed through the JPA/Hibernate lifecycle, the child's `@PreRemove` callback can be invoked. Callbacks are useful for entity-level behavior, yet should not contain external side effects that are hard to roll back, such as sending emails or calling payment services.

## 5. What Is Database ON DELETE CASCADE?

Add an action to the foreign key:

~~~sql
CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_order(id)
        ON DELETE CASCADE
);
~~~

When running `DELETE FROM purchase_order WHERE id = 42`, the database automatically deletes `order_line` rows with `order_id = 42` per the FK action. The application does not need to send individual DELETEs for each child.

### DB cascade is not persist cascade

- INSERT purchase_order: does not auto-insert order_line.
- UPDATE purchase_order: does not auto-merge child Java state.
- DELETE purchase_order: database deletes child rows referencing the parent if the FK has ON DELETE CASCADE.

It knows nothing about `CascadeType.PERSIST`, `MERGE`, `REFRESH`, or `DETACH`.

### Common FK actions

| FK action | On parent delete | Meaning |
|---|---|---|
| NO ACTION | Checks FK; may reject if children remain. | Common default behavior. |
| RESTRICT | Rejects delete while referencing children exist (timing depends on DB). | Protects parent. |
| CASCADE | Automatically deletes referencing child rows. | Physical deletion along FK chain. |
| SET NULL | Sets child's FK to NULL. | Only suitable if column is nullable and domain allows it. |
| SET DEFAULT | Sets FK to default value if DB supports it. | Default value must satisfy FK. |

Do not use SET NULL with `order_id NOT NULL`; do not use CASCADE if children must be retained as independent records.

## 6. Comparing SQL Flows

### ORM cascade REMOVE

~~~text
entityManager.remove(order)
       |
       v
Hibernate traverses associations with REMOVE cascade
       |
       v
Child entities processed as lifecycle removals
       |
       v
DELETE child rows (possibly batched)
       |
       v
DELETE parent row
       |
       v
COMMIT
~~~

### Database ON DELETE CASCADE

~~~text
DELETE parent row
       |
       v
Database checks FK action
       |
       v
Database automatically DELETES related child rows
       |
       v
COMMIT
~~~

| Question | ORM cascade REMOVE | DB ON DELETE CASCADE |
|---|---|---|
| Are child rows deleted? | Yes, via ORM operation. | Yes, via FK action. |
| Does Hibernate know each child lifecycle? | Yes, if children are remove-cascaded via ORM. | Does not automatically know if DB deletes directly outside ORM. |
| Child @PreRemove? | Can run. | Does not run. |
| Needs FK ON DELETE CASCADE? | No. | Yes. |
| Deleting parent via SQL outside Hibernate? | ORM cascade does not run. | DB cascade still works if FK is configured. |
| SQL emitted by ORM? | Possibly multiple child DELETEs and parent DELETE. | Possibly just one parent DELETE from client. |

## 7. @OnDelete: Hibernate Annotation Related to DB Cascade

Hibernate provides:

~~~java
import org.hibernate.annotations.OnDelete;
import org.hibernate.annotations.OnDeleteAction;
~~~

Declared on the association:

~~~java
@OneToMany(mappedBy = "order")
@OnDelete(action = OnDeleteAction.CASCADE)
private List<OrderLine> lines = new ArrayList<>();
~~~

`@OnDelete(action = CASCADE)` expresses that **the database foreign key should have an ON DELETE CASCADE action**. When Hibernate generates the schema via DDL generation, the annotation can be used to generate the FK with that action. This is a Hibernate feature, not a portable JPA annotation.

### Annotation does not replace schema migrations

In production, schemas are usually managed by Flyway, Liquibase, or dedicated SQL migrations. If you only add `@OnDelete` to Java while the existing database FK is still:

~~~sql
FOREIGN KEY (order_id) REFERENCES purchase_order(id)
~~~

then the DB **does not automatically infer** that it should cascade. An actual migration is required to alter the constraint:

~~~sql
ALTER TABLE order_line
DROP CONSTRAINT fk_order_line_order;

ALTER TABLE order_line
ADD CONSTRAINT fk_order_line_order
FOREIGN KEY (order_id)
REFERENCES purchase_order(id)
ON DELETE CASCADE;
~~~

Constraint names depend on the real schema. Check existing data and ensure the migration can be applied.

### @OnDelete is not synonymous with CascadeType.REMOVE

`cascade = CascadeType.REMOVE` is ORM lifecycle cascade. `@OnDelete(action = OnDeleteAction.CASCADE)` requests that the DB handle FK cascading when a parent row is deleted, with Hibernate-specific mapping/schema support.

If both JPA lifecycle cascade and DB cascade for external SQL are needed, the two mechanisms can be combined, provided you understand how your Hibernate version handles fetching/eviction/caching and inspect actual SQL.

## 8. Combining @OnDelete and CascadeType.REMOVE

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
@OnDelete(action = OnDeleteAction.CASCADE)
private List<OrderLine> lines = new ArrayList<>();
~~~

Intent:

- `CascadeType.REMOVE`: expresses JPA remove lifecycle for child entities.
- `@OnDelete(CASCADE)`: DB FK automatically deletes child rows when the parent row is physically deleted.

In Hibernate, when `@OnDelete` is used alongside remove cascade, the provider may need to **load child entities and process them in the persistence context to synchronize state/caches**, while the database handles deleting rows via the FK action rather than Hibernate emitting individual child DELETEs. Exact execution and cache behavior depend on Hibernate version, mapping, and cache configuration; verify with integration tests.

The database only deletes rows. Hibernate may still need to know which child entities are affected to perform lifecycle bookkeeping per mapping/provider, mark or evict child entities from second-level cache when supported, and keep the persistence context more consistent.

Do not assume all managed child objects across all contexts synchronize automatically. Other contexts or other applications may still hold stale child state; the DB does not broadcast notifications to all Hibernate sessions.

| Need | Mapping commonly considered |
|---|---|
| Want ORM to execute child lifecycle/callbacks | `CascadeType.REMOVE`, normal FK. |
| Want DB to delete child rows efficiently; no ORM child callbacks needed | FK `ON DELETE CASCADE`, optionally `@OnDelete`. |
| Want DB cascade and Hibernate coordinating lifecycle/cache | `@OnDelete(CASCADE)` combined with `CascadeType.REMOVE`, verified per Hibernate version. |
| Want to keep children independent when parent is deleted | No remove cascade; use FK `RESTRICT`/`NO ACTION` or handle per domain. |

## 9. ORM Cascade Does Not Automatically Create ON DELETE CASCADE in the DB

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
private List<OrderLine> lines;
~~~

`CascadeType.ALL` is not equivalent to DDL:

~~~sql
FOREIGN KEY (order_id)
REFERENCES purchase_order(id)
ON DELETE CASCADE
~~~

ORM cascade is not an FK action. Hibernate can delete child rows with SQL before the parent, while the database FK may still be NO ACTION.

If deleting the parent via direct SQL:

~~~sql
DELETE FROM purchase_order WHERE id = 42;
~~~

JPA `CascadeType.REMOVE` does not run. If the FK lacks `ON DELETE CASCADE`, the DB may reject the delete because referencing `order_line` rows remain.

Likewise, an FK with `ON DELETE CASCADE` does not help `entityManager.persist(order)` persist transient children. To save the graph, configure `CascadeType.PERSIST`/`ALL` or persist children separately.

## 10. Cascade and Relationship Direction: Owning Side Differs from Cascade Direction

~~~java
@OneToMany(mappedBy = "order", cascade = CascadeType.REMOVE)
private List<OrderLine> lines;

@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
~~~

The owning side determines the mapping writing the FK. The cascade side determines which lifecycle operations propagate along the declared association direction. They are not required to be on the same side in every mapping.

With a bidirectional association, adding a child to the inverse collection without setting the owning side can leave the FK wrong, even when cascade is declared.

~~~java
public void addLine(OrderLine line) {
    lines.add(line);
    line.attachTo(this);
}

public void removeLine(OrderLine line) {
    if (lines.remove(line)) {
        line.attachTo(null);
    }
}
~~~

If FK `order_id` is NOT NULL, `attachTo(null)` is only appropriate when schema/domain permit it. For a child that must belong to a parent, the proper removal approach is usually orphan removal or deleting the child, not writing a null FK.

## 11. orphanRemoval Differs from ORM REMOVE Cascade and DB ON DELETE CASCADE

`orphanRemoval = true` handles the case where **a child is removed from the parent's association**, even though the parent still exists.

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
~~~

~~~java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 42L);
OrderLine line = order.getLines().get(0);

order.removeLine(line);
// On flush, Hibernate can DELETE the orphaned OrderLine.
// PurchaseOrder still exists.
~~~

| Mechanism | Trigger condition | Result |
|---|---|---|
| `CascadeType.REMOVE` | Parent is `remove()`d. | Propagates remove to children. |
| `orphanRemoval = true` | Child removed from supported mapped relationship. | Child is treated as orphan and deleted per ORM lifecycle at flush. |
| FK `ON DELETE CASCADE` | Parent row physically deleted in DB. | DB deletes referencing child rows. |

`ON DELETE CASCADE` **does not** delete a child simply because the application removed it from a Java collection while the parent still exists. The DB sees no parent DELETE, so FK cascade does not run.

`orphanRemoval` is also not `ON DELETE SET NULL`. If the child should survive without a parent, an optional relationship and updating FK to null are needed when schema/domain allow.

Do not use `orphanRemoval` for entities shared by multiple parents; it can delete data other parents still need.

## 12. CascadeType.ALL Can Be Dangerous

~~~java
@ManyToOne(cascade = CascadeType.ALL)
private Customer customer;
~~~

If deleting `PurchaseOrder`, remove cascade can propagate to the referenced `Customer`. Yet a customer may have many orders or be shared across multiple aggregates. Deleting an order should not delete the customer.

| Relationship | Cascade commonly considered | Reason |
|---|---|---|
| Order → OrderLine owned exclusively by order | PERSIST, MERGE, sometimes REMOVE, orphanRemoval | Child has lifecycle dependent on parent. |
| Order → Customer (ManyToOne) | Usually no REMOVE cascade. | Customer is shared. |
| Order → Product reference | Usually no REMOVE cascade. | Product is a catalog entity. |
| User → exclusive one-to-one Profile | May cascade per ownership. | Profile may depend on user. |
| Entity → lookup/reference | Usually no REMOVE cascade. | Lookup should not be deleted with referencing entity. |

Per JPA portability rules, portable applications should use REMOVE cascade for OneToOne/OneToMany; do not cascade REMOVE across ManyToOne/ManyToMany to potentially shared entities.

## 13. Many-to-Many: DB Cascade on Join Table Differs from Deleting Target Entities

~~~java
@ManyToMany
@JoinTable(
    name = "student_course",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses = new HashSet<>();
~~~

Schema:

~~~sql
CREATE TABLE student_course (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES student(id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES course(id) ON DELETE CASCADE
);
~~~

When deleting a Student, DB cascade from student can delete **association rows in `student_course`**. It does not mean deleting `Course` rows. `Course` is a target entity that can be shared by many students.

Do not mechanically cascade REMOVE to the target of a ManyToMany:

~~~java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Course> courses;
~~~

Deleting one student could ask Hibernate to delete shared course entities, violating FKs from other students or deleting an active catalog.

Normally, deleting a parent in a many-to-many only needs to delete related join rows; target entities remain. DB `ON DELETE CASCADE` on join table FKs can help automatically clean up association rows when either side is physically deleted.

## 14. One-to-Many Using a Join Table and DB Cascade Scope

A unidirectional OneToMany can be mapped via a join table:

~~~java
@OneToMany
@JoinTable(
    name = "order_line_link",
    joinColumns = @JoinColumn(name = "order_id"),
    inverseJoinColumns = @JoinColumn(name = "line_id")
)
private List<OrderLine> lines;
~~~

If FK `order_id` references `purchase_order(id)` with `ON DELETE CASCADE`, deleting an order can automatically delete **rows in `order_line_link`**. It does not automatically delete `order_line` if the FK from the link table to `order_line` has no `ON DELETE CASCADE` and there is no ORM remove cascade.

Distinguish parent entity rows, child entity rows, and join/association rows. FK cascade only affects **the table containing the FK referencing the deleted row**; it does not infer from a Java object graph to delete every related table.

## 15. DB Cascade Works Even When Deleting Outside Hibernate

~~~sql
DELETE FROM purchase_order WHERE id = 42;
~~~

The statement may come from Hibernate/JPA, direct JDBC, another service in another language, an admin script, or a stored procedure. As long as the operation actually deletes the parent row in the database and the FK constraint is properly configured, the DB will execute the cascade.

ORM `CascadeType.REMOVE` does not run on those direct SQL paths.

If the database automatically deletes `OrderLine`, it does not call Java `@PreRemove` or entity listeners. DB triggers may run if the schema has triggers, yet that is a separate DB mechanism, not a JPA lifecycle callback.

If auditing every physical deletion regardless of caller is required, database triggers/audit tables/CDC may be better suited. If domain events are needed, design an outbox or publish events after commit; do not send external messages directly in `@PreRemove` because transactions can roll back.

## 16. Persistence Context Can Go Stale When the DB Deletes Children Outside ORM

Suppose Hibernate is managing:

~~~java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 42L);
OrderLine line = order.getLines().get(0);
~~~

Native SQL or another service deletes the parent, and DB cascade deletes child rows:

~~~sql
DELETE FROM purchase_order WHERE id = 42;
~~~

Yet Java objects `order` and `line` in the current persistence context do not vanish from memory automatically. They can become **stale managed state**:

- `line` is still a Java object with an ID.
- `order.getLines()` may still hold references.
- Getters may return old state.
- A subsequent update/flush may try to write a row that no longer exists, leading to a stale-state exception or SQL-dependent outcomes.

The database does not know which EntityManagers are open and does not broadcast events to update all persistence contexts.

After native/bulk/external deletes, actively synchronize context per scope: `refresh(entity)` if the entity still exists and needs fresh DB state; `detach(entity)` or `clear()` when discarding managed state is acceptable; or close the transaction/context and start a new unit of work.

`clear()` affects the entire context and can discard unflushed pending changes; do not call it out of habit. If only one aggregate is affected, consider a narrower scope or ending the unit of work.

## 17. Second-Level Cache: DB Cascade Does Not Auto-Evict Every Child Entry

If Hibernate second-level cache is enabled, child entities may already be cached:

~~~text
Session A -> load OrderLine#100
             |
             +--> L2 cache stores OrderLine#100

Session B -> DELETE purchase_order#42
             |
             +--> DB ON DELETE CASCADE deletes order_line#100

L2 cache may still contain stale OrderLine#100
~~~

The database is unaware of Hibernate cache regions and does not automatically invalidate entity/collection cache entries. If deletion goes through SQL outside the ORM or bulk operations, caches may need eviction/invalidation via provider-supported mechanisms.

### @OnDelete and cache behavior in Hibernate

`@OnDelete(action = CASCADE)` informs Hibernate that the mapping relies on the database FK action. Hibernate can coordinate handling when the parent is deleted through the ORM. However, how child entities are fetched/marked and how cache entries are evicted depend on whether the association has REMOVE cascade and on Hibernate version/configuration.

In Hibernate versions supporting these semantics, combining `@OnDelete(CASCADE)` with ORM REMOVE can allow the provider to handle child entity state/caches while letting the DB perform row deletion. When relying solely on FK cascade without Hibernate knowing child lifecycles, do not assume every L2 cache entry is evicted automatically.

Consult documentation for your exact Hibernate version and write integration tests with caching enabled. Do not treat the annotation as a global broadcast to all running SessionFactories/processes. Collection and query cache regions must also be accounted for.

## 18. Bulk JPQL DELETE Does Not Run ORM Cascade Like Per-Entity Remove

Entity lifecycle remove:

~~~java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 42L);
entityManager.remove(order);
~~~

Bulk JPQL DELETE:

~~~java
int deleted = entityManager.createQuery(
    "delete from PurchaseOrder o where o.id = :id"
).setParameter("id", 42L)
 .executeUpdate();
~~~

Bulk JPQL DELETE executes query-level DML directly; it does not load each entity in turn and call `EntityManager.remove()` per row. Therefore:

- JPA `CascadeType.REMOVE` is not executed as entity lifecycle cascade.
- Entity callbacks such as `@PreRemove` are not invoked per bulk-deleted entity.
- The persistence context may hold stale entities after bulk DML.
- Database FK `ON DELETE CASCADE` can still run when the parent DELETE executes in the DB.

If the schema has FK `ON DELETE CASCADE`, a bulk query deleting the parent can cause the DB to delete child rows. If the schema lacks FK cascade, bulk delete can fail due to remaining child rows, even if the Java mapping has REMOVE cascade.

This difference frequently causes bugs when applications switch from `entityManager.remove(order)` to bulk queries purely for performance.

## 19. Native SQL DELETE and Database Cascade

~~~java
entityManager.createNativeQuery(
    "delete from purchase_order where id = :id"
).setParameter("id", 42L)
 .executeUpdate();
~~~

This statement does not pass through the JPA `remove(parent)` lifecycle, so it does not perform ORM remove cascade. Yet if the real FK in the database has `ON DELETE CASCADE`, the database still deletes child rows.

After native DML, handle the persistence context/cache if related entities are managed or cached. Using `EntityManager` for native SQL does not turn the SQL statement into an entity lifecycle operation.

## 20. When Can DB Cascade Perform Better?

Suppose an order has 10,000 lines. ORM remove cascade may load/traverse the collection and child entities per the mapping, maintain entity entries/lifecycle state, check cascade graphs and callbacks, emit delete statements for children (possibly batched), and then delete the parent.

DB cascade can allow:

~~~sql
DELETE FROM purchase_order WHERE id = 42;
~~~

The database automatically deletes child rows via the FK. The DB engine can optimize internal operations without transferring 10,000 IDs to the application.

However, DB cascade is not always faster overall:

- The DB must still locate and delete child rows; indexes on FKs can be critical.
- Triggers, FK checks, and multi-level cascades still have cost.
- If the application needs callbacks/audits/events per child, DB cascade may require extra design.
- If Hibernate must load children to evict L2 caches/track lifecycles per mapping, part of the load-avoidance benefit diminishes.
- One massive delete can hold locks, generate WAL/undo, and create long transactions.

Measure on a real database and real data. Do not choose DB cascade merely because fewer SQL lines appear in Hibernate logs.

## 21. Indexes on Foreign Keys and Cascade Cost

When the DB deletes a parent with `ON DELETE CASCADE`, it must find child rows referencing the parent. An index on the FK helps:

~~~sql
CREATE INDEX ix_order_line_order_id
ON order_line(order_id);
~~~

Some DBMSs do not automatically create indexes on child-side FKs; PostgreSQL, for example, does not automatically create an index just because an FK exists. Inspect execution plans and workloads to decide on indexes. On very large child tables, missing indexes can make parent deletion expensive when searching for related rows.

With multi-level cascades:

~~~text
purchase_order
   |
   +-- order_line
          |
          +-- line_discount
~~~

where each FK has `ON DELETE CASCADE`, deleting an order can pull in line and discount rows in a chain. This helps when all children genuinely belong to the parent's lifecycle, yet also makes a single DELETE statement have far broader impact than visible in a SQL client.

## 22. FK Actions, Dependency Cycles, and Self-References

The database must resolve foreign key dependencies. A schema with circular cascading FKs may be rejected by the DB on constraint creation or produce hard-to-control behavior. DBMSs differ in rules for cascading paths, cycles, trigger recursion, and constraint timing.

~~~text
Department -> Employee
Employee -> DepartmentManager (Employee)
~~~

Do not put `ON DELETE CASCADE` on every FK just to avoid constraint errors. Deleting a Department could delete an Employee, while that Employee is a manager of a Department or referenced elsewhere. Determine ownership and deletion behavior per the domain.

A tree table can also use a self-referencing FK:

~~~sql
CREATE TABLE category (
    id BIGINT PRIMARY KEY,
    parent_id BIGINT,
    name VARCHAR(100) NOT NULL,
    FOREIGN KEY (parent_id)
        REFERENCES category(id)
        ON DELETE CASCADE
);
~~~

Deleting a category can cascade down to descendants. If the tree is large, one DELETE can delete many rows and hold locks long. ORM cascade can also traverse a large graph and consume memory.

## 23. Soft Delete: ON DELETE CASCADE Does Not Run When Only Updating Status

~~~sql
UPDATE purchase_order
SET deleted = TRUE
WHERE id = 42;
~~~

FK `ON DELETE CASCADE` **does not run**, because no parent row was DELETED. Child rows remain and FKs still point to the parent.

Similarly, Hibernate `@SQLDelete` or a soft-delete mechanism can replace DELETE with UPDATE. Then the DB FK `ON DELETE CASCADE` action is not triggered.

If the domain wants to soft-delete the entire aggregate, the ORM can update deleted flags on children via an entity/domain workflow or intentional bulk update; the DB can use triggers if design permits; or child rows remain and are filtered by parent status.

Do not expect `CascadeType.REMOVE`/`ON DELETE CASCADE` to automatically carry soft-delete semantics. Determine exactly whether the provider emits DELETE or UPDATE and which DB actions trigger.

## 24. Mapping ORM Cascade REMOVE Without DB Cascade

~~~java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = {
            CascadeType.PERSIST,
            CascadeType.MERGE,
            CascadeType.REMOVE
        },
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();
}
~~~

The schema has a standard FK:

~~~sql
FOREIGN KEY (order_id)
REFERENCES purchase_order(id)
~~~

When removing the parent through the ORM, Hibernate remove-cascades children and orders SQL to satisfy the FK. When deleting the parent with direct SQL, ORM cascade does not run; the FK may reject it if children remain.

Choose this approach when children need `@PreRemove`/entity listeners, the application needs to process child state per lifecycle, child counts are moderate, and all deletion paths are controlled inside application services.

## 25. Mapping DB Cascade via Hibernate @OnDelete

~~~java
import org.hibernate.annotations.OnDelete;
import org.hibernate.annotations.OnDeleteAction;

@OneToMany(mappedBy = "order")
@OnDelete(action = OnDeleteAction.CASCADE)
private List<OrderLine> lines = new ArrayList<>();
~~~

Desired DDL:

~~~sql
ALTER TABLE order_line
ADD CONSTRAINT fk_order_line_order
FOREIGN KEY (order_id)
REFERENCES purchase_order(id)
ON DELETE CASCADE;
~~~

In this example, `@OnDelete` is Hibernate-specific metadata. If the application uses migration-managed schemas, ensure DDL migrations actually create the corresponding FK action. Simply adding the annotation and deploying Java code does not alter an existing FK.

If only DB physical cascade is needed and ORM remove lifecycles for children are not required, mappings can rely on `@OnDelete` without `CascadeType.REMOVE`; verify cache/persistence-context behavior for your Hibernate version. If Hibernate must coordinate child lifecycle/caches, consider adding `CascadeType.REMOVE` alongside `@OnDelete` and inspect child fetching/eviction and emitted SQL.

If the application strictly requires child callbacks to run for every child, do not assume DB cascade replaces ORM remove callbacks.

## 26. Spring Data JPA: Entity Delete Differs from Bulk Delete

In Spring Data JPA, delete methods can also carry different semantics:

- `repository.delete(entity)` normally goes through `EntityManager.remove()` on eligible entities, so JPA remove cascade can run.
- `repository.deleteById(id)` in many implementations finds the entity and removes it, though exact repository implementation and transaction behavior must be checked per version.
- A `@Modifying @Query("delete from PurchaseOrder ...")` method is bulk DML, bypassing entity lifecycle cascades.
- Native delete queries bypass ORM lifecycles, though DB FK cascades can still run.

~~~java
@Modifying
@Query("delete from PurchaseOrder o where o.id = :id")
int deleteDirectly(@Param("id") Long id);
~~~

Do not rely on method names starting with `delete...` to infer lifecycle behavior. Check implementation/query type. If a method is bulk DML, a separate FK and persistence context strategy is needed.

## 27. Does Database Cascade Bypass Business Validation?

It can. DB FKs only enforce referential actions, not domain rules living in Java methods:

~~~java
public void cancel() {
    if (status == OrderStatus.SHIPPED) {
        throw new IllegalStateException("Shipped order cannot be deleted");
    }
    status = OrderStatus.CANCELLED;
}
~~~

If a DBA or another service runs `DELETE FROM purchase_order WHERE id = 42`, Java's `cancel()` and domain validations do not run. The DB can cascade-delete rows if the FK is configured. If business rules demand "never delete shipped orders," enforce protection in the database (permissions, triggers, appropriate procedures/constraints) or control all writers in the application; relying solely on Java validation does not protect direct SQL paths.

Orders, invoices, transactions, and audit records usually need to be retained. Physically deleting a parent along with batches of children can violate retention requirements. Cascade is a technical tool, not a retention policy decision.

## 28. Transactions and Rollback Apply to Both Mechanisms

~~~text
BEGIN
  DELETE child rows (ORM cascade)
  DELETE parent row
ROLLBACK
~~~

or:

~~~text
BEGIN
  DELETE parent row
  DB FK cascade DELETE child rows
ROLLBACK
~~~

With a DB transaction supporting atomicity across related tables, rollback cancels both parent and child deletions. This does not mean external side effects outside the database roll back automatically: emails, HTTP requests, directly sent messages, or filesystem operations are not automatically undone.

If parent/child reside in different DBs or the application lacks configured distributed transactions, FKs cannot cascade across databases like a JPA object graph relationship. ORM cascade also does not create a safe distributed atomic transaction on its own. Design sagas/outboxes or consistent workflows for distributed systems.

## 29. Testing ORM Cascade with Integration Tests

~~~java
@Test
void removingOrderCascadesToLines() {
    EntityTransaction tx = entityManager.getTransaction();
    tx.begin();

    PurchaseOrder order = new PurchaseOrder("PO-TEST-1");
    order.addLine(new OrderLine("SKU-A", 1));
    order.addLine(new OrderLine("SKU-B", 2));
    entityManager.persist(order);
    tx.commit();

    Long id = order.getId();

    tx.begin();
    PurchaseOrder managed = entityManager.find(
        PurchaseOrder.class, id
    );
    entityManager.remove(managed);
    tx.commit();

    entityManager.clear();
    Long remaining = entityManager.createQuery(
        "select count(l) from OrderLine l where l.order.id = :id",
        Long.class
    ).setParameter("id", id)
     .getSingleResult();

    assertEquals(0L, remaining);
}
~~~

The example assumes the association has REMOVE cascade and the test uses an application-managed `RESOURCE_LOCAL` EntityManager/JUnit. In Spring/JTA tests, transaction setup differs. If callbacks must be verified, add a safely designed counter/test listener.

Enable SQL logging to verify whether Hibernate loads the child collection, emits child DELETE statements, when parent DELETE runs, and whether batching occurs. This tests the ORM lifecycle path; it does not prove the database FK has `ON DELETE CASCADE`.

## 30. Testing DB ON DELETE CASCADE with Direct SQL

To prove the DB FK genuinely cascades, tests should delete the parent via JDBC/native SQL or a DB client inside a transaction:

~~~sql
BEGIN;

DELETE FROM purchase_order WHERE id = 42;

SELECT COUNT(*)
FROM order_line
WHERE order_id = 42;
-- Expected 0 if FK ON DELETE CASCADE is configured.

ROLLBACK;
~~~

If you only test with `entityManager.remove(order)` under `CascadeType.REMOVE`, child rows can still vanish **even if the FK lacks ON DELETE CASCADE**. Therefore, that test does not prove DB cascade.

On PostgreSQL, you can inspect the FK definition:

~~~sql
SELECT
    conname,
    pg_get_constraintdef(oid)
FROM pg_constraint
WHERE conrelid = 'order_line'::regclass
  AND contype = 'f';
~~~

Verify the result contains `ON DELETE CASCADE`. This catalog query is PostgreSQL-specific; use the equivalent statement/tool for MySQL, Oracle, or SQL Server.

If production uses PostgreSQL, do not rely solely on in-memory H2 to verify FK cascades, triggers, deferred constraints, or cache behavior. H2 has its own semantics and dialect; use Testcontainers or a test DB of the same engine/version close to production when correctness depends on DB behavior.

## 31. Bulk DELETE and Stale Persistence Context

A separate test:

1. Load parent and child entities in the same EntityManager.
2. Execute a bulk JPQL DELETE on parent.
3. Confirm DB rows are deleted per FK action if present.
4. Check that loaded Java objects can still hold old state.
5. Clear/close context and reload in a new context to verify DB state.

~~~java
PurchaseOrder order = entityManager.find(PurchaseOrder.class, 42L);
OrderLine line = order.getLines().get(0);

entityManager.createQuery(
    "delete from PurchaseOrder o where o.id = :id"
).setParameter("id", 42L)
 .executeUpdate();

// order/line do not automatically become null or disappear from the heap.
// DB state and managed Java state may no longer be synchronized.
entityManager.clear();
~~~

Do not dereference an uninitialized proxy/collection after clear and conclude DB cascade failed; that could be a `LazyInitializationException` because the object is now detached. Reload using a new persistence context to verify data.

## 32. Schema Migration and FK Ownership

When migrating from ORM cascade to DB cascade, migrations must:

1. Identify all FKs across parent/child/join tables.
2. Check for orphan/invalid references before changing constraints.
3. Confirm the DB supports cascade actions on those FKs.
4. Drop/recreate constraints with exact names and columns.
5. Verify indexes on child FKs.
6. Deploy matching application mappings (`@OnDelete` if using Hibernate).
7. Test ORM remove, bulk/native SQL delete, and cache invalidation.
8. Have a migration rollback plan if schema changes affect data.

Do not let Hibernate `hbm2ddl.auto=update` be the sole mechanism changing FK cascades in production when schemas are managed via migrations. Provider-generated DDL may not reflect all operational, data, and compatibility requirements of the system.

A clear architecture should pick an owner:

- Application/ORM lifecycle is the owner: all deletes pass through services/EntityManager, child lifecycles are handled explicitly.
- Database referential action is the owner: FK constraints are the source of truth for physical row deletion, all clients obey them.
- Hybrid: ORM declares `@OnDelete`/REMOVE so the provider coordinates, DB FK executes physical cascade; cache/audit rules are explicitly defined.

## 33. Choosing a Mechanism by Goal

| Goal | ORM cascade REMOVE | DB ON DELETE CASCADE |
|---|---|---|
| Children have Java lifecycles/callbacks that must run | Better suited. | Does not run Java callbacks. |
| Deleting very large numbers of child rows | Can be costly to load entities/SQL; batching helps somewhat. | Often reduces round-trips from application. |
| Deleting parent from multiple apps/languages | Does not cover SQL paths outside ORM. | Effective in DB for all parent DELETEs. |
| Keeping ORM caches synchronized | Hibernate knows lifecycle entities, though other contexts still need attention. | DB does not auto-evict caches; requires provider integration/invalidation. |
| Auditing physical deletes regardless of caller | Requires all callers to go through ORM or separate audit. | Can use DB triggers/audit/CDC. |
| Schema must be JPA-portable | JPA cascade is more portable. | FK action is DB DDL; syntax/capabilities depend on DBMS. |
| Child is a private component of parent | Usually fits. | Also fits if DB-level deletion is the policy. |
| Child is shared across multiple parents | REMOVE cascade can be dangerous. | FK direction can delete association rows, if configured on the right table. |

Before choosing, ask: do children have lifecycles dependent on the parent; are Java callbacks required; are there delete paths outside Hibernate; how large are child counts; is L2 cache enabled; are there audit/soft-delete/retention rules; are FKs in the real schema configured accurately?

## 34. Common Mistakes

| Symptom | Cause | Resolution |
|---|---|---|
| Have `CascadeType.REMOVE`, yet direct SQL parent delete fails with FK error | ORM cascade does not run for direct SQL. | Use ORM remove, delete children in SQL, or add DB FK cascade. |
| Have `ON DELETE CASCADE`, yet persisting parent does not save children | DB cascade only runs when parent is deleted. | Configure `CascadeType.PERSIST` or persist children separately. |
| `CascadeType.ALL` deletes Customer when deleting Order | REMOVE cascade traversed ManyToOne to shared entity. | Remove REMOVE cascade on that association. |
| DB deleted children, yet Java getters still see children | Persistence context/L2 cache holds old state. | Refresh/detach/clear or end unit of work appropriately. |
| `@PreRemove` does not run when DB cascade deletes children | DB bypasses JPA lifecycle. | Use ORM cascade if callbacks are required; or DB trigger/audit/CDC. |
| `orphanRemoval` does not run when parent is bulk-deleted | Bulk DML bypasses entity lifecycle. | Use ORM remove or FK `ON DELETE CASCADE`. |
| Added `@OnDelete`, yet DB does not delete children | Production FK not migrated to `ON DELETE CASCADE`. | Check real FK and migration. |
| Only join rows deleted, child entities remain | FK cascade only affects tables holding FKs referencing parent. | Distinguish association rows from entity rows. |
| Cascade deletes historical data | Cascade placed on relationship with independent lifecycle. | Restrict delete, soft delete, or archive. |
| Cache remains stale after DB cascade | Caches outside ORM not invalidated. | Identify cache regions and eviction policies. |

## 35. Checklist Before Choosing Cascade

**Domain**

- Are children shared by multiple parents?
- Do children have independent lifecycles or exist only as components of the parent?
- Is physically deleting children allowed when deleting the parent?
- Must history, audit, soft delete, or retention be preserved?

**ORM**

- Which associations declare cascade and in what direction?
- Is REMOVE truly needed, or only PERSIST/MERGE?
- Is `orphanRemoval` needed when a child is removed from a collection?
- Are owning side/FKs synchronized in domain methods?
- Must child callbacks/listeners run?
- How will managed entities/proxies and second-level caches be synchronized?

**Database and testing**

- Does the real FK have `ON DELETE CASCADE` or not?
- Have migration-managed DDL scripts been updated?
- Does the FK action apply to a join table or child entity table?
- Are FK indexes appropriate?
- Are there cycles, multiple cascade paths, triggers, or soft-delete behaviors?
- Do tests distinguish ORM cascade from DB cascade?
- Do bulk JPQL/native/JDBC deletes have separate paths?
- Can first-level/second-level/collection/query caches go stale?

## 36. Summary Mental Model

~~~mermaid
flowchart TD
    A["Want to delete a parent entity"] --> B{"Delete via EntityManager.remove()?"}
    B -- "Yes" --> C["Hibernate runs entity lifecycle"]
    C --> D{"Association has CascadeType.REMOVE?"}
    D -- "Yes" --> E["Cascade remove child entities in ORM"]
    D -- "No" --> F["Child lifecycle does not auto-cascade"]
    E --> G["Hibernate emits appropriate SQL"]
    F --> H["DB FK checks parent DELETE"]
    G --> H
    B -- "No: bulk/native/JDBC" --> H
    H --> I{"FK has ON DELETE CASCADE?"}
    I -- "Yes" --> J["Database auto-deletes child rows"]
    I -- "No" --> K["May hit FK violation if children remain"]
    J --> L["Check persistence context / L2 cache"]
    K --> M["Roll back or handle relationship per domain"]
    L --> N["Commit transaction"]
    M --> N
~~~

**ORM cascade** propagates lifecycle operations between entity objects in a persistence context. **Database ON DELETE CASCADE** is a foreign key action when a parent row is physically deleted. `CascadeType.REMOVE` can invoke child lifecycle callbacks and cause Hibernate to emit SQL child deletes; FK cascade lets the database delete rows without the ORM managing each child. `orphanRemoval` is a rule deleting children when detached from a relationship, while `@OnDelete` is a Hibernate-specific mapping expressing a DB FK action.

Choose the mechanism according to **domain lifecycle, child counts, non-ORM delete paths, callbacks, caches, and the actual schema**. Do not treat `CascadeType.ALL` as `ON DELETE CASCADE`, do not expect FK cascade to save or merge children, and do not forget that bulk/native SQL bypasses ORM lifecycles. When both layers are designed clearly and tested independently, deletion operations maintain referential integrity without accidentally deleting shared entities or leaving stale data in persistence contexts/caches.
