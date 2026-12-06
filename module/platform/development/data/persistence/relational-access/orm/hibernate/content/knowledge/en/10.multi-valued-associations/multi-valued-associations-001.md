# Bidirectional @OneToMany and the Role of the Foreign Key on the Many Side in Hibernate

In applications using Hibernate ORM, **one-to-many** associations appear in many places: an order has many order lines, a department has many employees, an article has many comments, or a customer has many addresses. When designing a **bidirectional** association, Java allows navigating from the parent to the children and back from a child to the parent. However, **having two navigation directions in Java does not mean there are two foreign-key relationships in the database**.

For the common `@OneToMany(mappedBy = "...")` combined with `@ManyToOne` mapping, **the foreign key (FK) resides in the many-side table**. In Hibernate/JPA, **the many side—specifically the `@ManyToOne` property—is the owning side** of the relationship: it determines which value the FK column will hold. The `@OneToMany(mappedBy = "...")` collection on the one side is the **inverse side**, used for navigating the relationship and representing the set of related elements.

Understanding this point correctly helps avoid common bugs: adding a child to the parent's collection while the FK remains `NULL`; calling `setParent()` while the parent's collection shows stale data; Hibernate issuing extra unexpected `UPDATE` statements; removing an element from the collection while the child record still exists; or cascading deletes across a batch of records that the business logic did not intend to delete.

> **Scope:** Examples use Jakarta Persistence (`jakarta.persistence`) and Hibernate ORM 6.x, following a conventional relational database model. Hibernate 5 uses `javax.persistence` and has some implementation differences. The SQL below serves as illustrative examples to explain the mechanism; exact ordering/columns/timing also depend on the ID generation strategy, flush, schema, mapping, dialect, and Hibernate version.

## 1. What is a bidirectional one-to-many association?

Suppose an order management domain has two entities:

- `PurchaseOrder` represents **an order**.
- `OrderLine` represents **a line item** in an order.

One order can contain many line items; each line item belongs to exactly one order. The code needs to access both directions:

~~~java
PurchaseOrder order = ...;
List<OrderLine> lines = order.getLines(); // parent -> many children

OrderLine line = ...;
PurchaseOrder parent = line.getOrder();  // child -> one parent
~~~

Conceptual diagram:

~~~mermaid
erDiagram
    PURCHASE_ORDER ||--o{ ORDER_LINE : "contains"
    PURCHASE_ORDER {
        bigint id PK
        varchar order_code UK
        bigint version
    }
    ORDER_LINE {
        bigint id PK
        bigint order_id FK
        varchar sku
        int quantity
    }
~~~

In the database:

~~~text
purchase_order
+------+------------+
| id   | order_code |
+------+------------+
| 101  | PO-101     |
| 102  | PO-102     |
+------+------------+

order_line
+------+----------+---------+----------+
| id   | order_id | sku     | quantity |
+------+----------+---------+----------+
| 1001 | 101      | BOOK-01 | 2        |
| 1002 | 101      | PEN-02  | 5        |
| 1003 | 102      | BAG-07  | 1        |
+------+----------+---------+----------+
~~~

Rows `1001` and `1002` belong to order `101` because **`order_line.order_id = 101`**. There is no column in the `purchase_order` table holding a list of child IDs. The relationship is stored via **a single FK column on the many side**, and Hibernate gathers the child rows into a collection when the application accesses `order.getLines()`.

### What “bidirectional” means at the Java layer

With the same two tables and one FK, you can map the relationship unidirectionally from child to parent, or add the direction from parent to children. The additional Java direction makes manipulating the object model convenient, but it does not create another FK if the `mappedBy` mapping is declared properly.

## 2. Owning side and inverse side: deciding who writes the foreign key

In JPA, every bidirectional association has an **owning** side and an **inverse** side:

| Java side | Annotation | Role | Direct impact on FK |
|---|---|---|---|
| `OrderLine.order` | `@ManyToOne` + `@JoinColumn(name = "order_id")` | **Owning side** | This property determines the value of the `order_line.order_id` column. |
| `PurchaseOrder.lines` | `@OneToMany(mappedBy = "order")` | **Inverse side** | Reflects the lines belonging to the order; mutating the collection alone without synchronizing the owning side is not enough to update the FK properly. |

`mappedBy = "order"` states: “This relationship is already mapped/owned by the Java property named `order` on the `OrderLine` entity.” It is **not** a table name, FK column name, or primary key name:

~~~java
// On the parent entity:
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

// On the child entity:
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
~~~

The pair above describes the same relationship; you should not add `@JoinColumn(name = "order_id")` onto a collection that already has `mappedBy` and expect both sides to own it simultaneously. With this bidirectional association, **`OrderLine.order` is the single place from which Hibernate reads the association value to determine the FK**.

### Do not confuse the owning side with the “more important entity”

From a business perspective, `PurchaseOrder` may be the aggregate root and control creating/deleting `OrderLine`s. However, in **relationship mapping**, `OrderLine` is still the owning side because it holds the FK column. “Aggregate ownership” in domain design and “relationship ownership” in JPA are two concepts with different purposes.

## 3. SQL schema representing the FK on the many side

PostgreSQL DDL example:

~~~sql
CREATE SEQUENCE purchase_order_seq START WITH 1 INCREMENT BY 1;
CREATE SEQUENCE order_line_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_code VARCHAR(50) NOT NULL UNIQUE,
    version BIGINT NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL,

    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_order(id),
    CONSTRAINT ck_order_line_quantity
        CHECK (quantity > 0)
);

CREATE INDEX ix_order_line_order_id ON order_line(order_id);
~~~

The `order_id` column must reference an existing ID in `purchase_order`. The `NOT NULL` constraint expresses the rule “every order line must belong to an order”. The foreign key ensures no row references a nonexistent order; an index on `order_id` can help queries fetching an order's lines and FK check operations, depending on the database and execution plan.

**Relationship constraints must not be expressed solely through Java annotations.** If a migration creates `order_id` as nullable while the entity declares `nullable = false`, there is an inconsistency between the application and the schema. Conversely, if the DB enforces `NOT NULL`, Hibernate cannot successfully insert a child row with `order = null`, regardless of whether the `order.lines` list in Java contains that object.

### If the relationship is optional

Another model might allow an employee not yet assigned to a department:

~~~sql
employee.department_id BIGINT NULL
~~~

In that case, `@ManyToOne(optional = true)` and `@JoinColumn(nullable = true)` may be appropriate. The order example in this lesson intentionally uses **required** to clarify invariants and deletion behavior.

## 4. Complete bidirectional mapping with Jakarta Persistence

Create two Java entity files in the same package. The example uses two sequences to make key retrieval timing clear; you can change the ID strategy if your project's schema requires it.

### 4.1. Parent entity: `PurchaseOrder`

~~~java
import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {
    @Id
    @SequenceGenerator(
        name = "purchase_order_gen",
        sequenceName = "purchase_order_seq",
        allocationSize = 1
    )
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_gen"
    )
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true, length = 50)
    private String orderCode;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {} // JPA requires a no-argument constructor

    public PurchaseOrder(String orderCode) {
        this.orderCode = Objects.requireNonNull(orderCode);
    }

    public Long getId() {
        return id;
    }

    public String getOrderCode() {
        return orderCode;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(OrderLine line) {
        Objects.requireNonNull(line, "line");
        if (line.getOrder() != null && line.getOrder() != this) {
            throw new IllegalArgumentException(
                "Line already belongs to another order"
            );
        }
        if (!lines.contains(line)) {
            lines.add(line);
        }
        line.attachTo(this); // synchronize the owning side
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.attachTo(null); // orphanRemoval: child removed from the relationship
        }
    }
}
~~~

### 4.2. Child entity: `OrderLine`

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.ForeignKey;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "order_line")
public class OrderLine {
    @Id
    @SequenceGenerator(
        name = "order_line_gen",
        sequenceName = "order_line_seq",
        allocationSize = 1
    )
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "order_line_gen"
    )
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "order_id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_order_line_order")
    )
    private PurchaseOrder order; // owning side of the relationship

    @Column(nullable = false, length = 100)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(String sku, int quantity) {
        this.sku = Objects.requireNonNull(sku);
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }

    // Package-private: only aggregate helpers should change the relationship.
    void attachTo(PurchaseOrder order) {
        this.order = order;
    }
}
~~~

Both classes must be in the same package if `attachTo()` remains package-private. In this example, `PurchaseOrder.addLine()/removeLine()` is the only public API for changing membership. This helps ensure that both **the collection on the one side** and **the reference on the many side** always point to each other.

### Meaning of the four key mapping choices

| Declaration | Meaning |
|---|---|
| `mappedBy = "order"` | `PurchaseOrder.lines` is the inverse side; the `OrderLine.order` field owns the FK. |
| `@ManyToOne(fetch = LAZY)` | When loading a line item, Hibernate does not necessarily load the whole order immediately; lazy behavior also depends on runtime/proxy and transaction. |
| `cascade = ALL` | Lifecycle operations from the parent can propagate to children: persist, merge, remove, refresh, detach according to JPA semantics. |
| `orphanRemoval = true` | A child removed from the parent–child relationship is scheduled for deletion upon synchronization according to the appropriate mapping. |

`CascadeType.ALL` and `orphanRemoval = true` are **business decisions** of this example: a line item belongs exclusively to one order, and once removed from the order it ceases to exist. Do not copy these two settings into relationships where children are shared among multiple parents, or relationships where children need to live independently.

## 5. Why must both sides be synchronized in Java?

Suppose a developer only mutates the collection:

~~~java
PurchaseOrder order = new PurchaseOrder("PO-001");
OrderLine line = new OrderLine("BOOK-01", 2);

order.getLines().add(line); // this example also blocks it via unmodifiableList
// line.getOrder() remains null if the collection allows direct mutation.
~~~

If another class allowed `lines.add(line)` directly without assigning `line.order`, Hibernate sees that **the owning side is still null**. With `order_line.order_id NOT NULL`, the result can be a not-null constraint violation or Hibernate rejecting nullability at flush. With a nullable FK, the child row might be saved without linking to the parent as expected.

Conversely, mutating only the owning side:

~~~java
line.attachTo(order);
// line.getOrder() == order
// But order.getLines() may not contain line yet.
~~~

The child record's FK may be written correctly according to `line.order`, but the Java object graph is **inconsistent**: another place reading `order.getLines()` within the same persistence context might not see the newly assigned child. Hibernate does not by default automatically update every inverse collection whenever you change an owning reference.

Therefore, the helper:

~~~java
order.addLine(line);
~~~

must maintain simultaneously:

~~~java
order.getLines().contains(line) == true
line.getOrder() == order
~~~

**Rule:** the owning side determines the stored FK value, but domain code should update **both directions** so the object graph is consistent immediately in memory.

### Why does the getter return an unmodifiable list?

If it returned a mutable collection directly, external code could call `order.getLines().clear()` without updating `OrderLine.order`. A read-only getter forces callers to go through `addLine()/removeLine()`. This is a domain design choice, not a mandatory JPA requirement.

Hibernate still needs access to the collection field to perform dirty checking and lazy initialization; in this example the access type is **field access** because `@Id` is placed on the field. Do not replace the collection instance with `List.of(...)` or an immutable collection after the entity is already managed if the mapping requires Hibernate to manage it.

## 6. Insert: from two Java objects to one FK on the child table

With the defined model:

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

PurchaseOrder order = new PurchaseOrder("PO-001");
OrderLine book = new OrderLine("BOOK-01", 2);
OrderLine pen = new OrderLine("PEN-02", 5);

order.addLine(book);
order.addLine(pen);

entityManager.persist(order); // cascades PERSIST to both lines
tx.commit();
~~~

Upon `persist(order)`, Hibernate manages `order` and, due to `cascade = ALL`, also manages `book` and `pen`. With `SEQUENCE`, Hibernate may obtain IDs for the entities before generating `INSERT`s. At flush/commit, the SQL may look like:

~~~sql
-- ID allocation via sequence; call count/mechanism depends on generator:
SELECT nextval('purchase_order_seq'); -- e.g. 101
SELECT nextval('order_line_seq');      -- e.g. 1001
SELECT nextval('order_line_seq');      -- e.g. 1002

INSERT INTO purchase_order (order_code, version, id)
VALUES ('PO-001', 0, 101);

INSERT INTO order_line (order_id, sku, quantity, id)
VALUES (101, 'BOOK-01', 2, 1001);

INSERT INTO order_line (order_id, sku, quantity, id)
VALUES (101, 'PEN-02', 5, 1002);
~~~

Real SQL typically uses `?` placeholders and JDBC bind parameters rather than concatenating literals directly as in the illustration. What matters is that **`order_id` is taken from the owning side `OrderLine.order`**. No join table `purchase_order_order_line` is needed for this bidirectional `mappedBy` + `@ManyToOne @JoinColumn` mapping.

### Why is the parent usually inserted first?

The DB has an FK from `order_line.order_id` to `purchase_order.id`. Without special deferred constraints, the parent row must exist in the transaction before a child row references it. Hibernate schedules operations according to the mapping and dependencies to create records compatible with constraints.

Do not infer “parent inserted first” solely from the order of `order.addLine()` calls; actual SQL ordering is decided by flush/ActionQueue/generator/database. With `GenerationType.IDENTITY`, Hibernate typically must insert the parent early to obtain the DB-generated key, then use that ID for the children.

### What if cascade PERSIST is absent?

~~~java
@OneToMany(mappedBy = "order") // no cascade
private List<OrderLine> lines = new ArrayList<>();
~~~

In that case `entityManager.persist(order)` only registers the parent; new children are not necessarily persisted. With a required `OrderLine.order`, you need to persist the children separately in the same transaction:

~~~java
entityManager.persist(order);
entityManager.persist(book);
entityManager.persist(pen);
~~~

Do not rely on Hibernate “seeing the list” and automatically persisting every transient entity if cascade is not enabled in the mapping.

## 7. Update: changing regular fields versus changing the FK

There are two kinds of changes to distinguish:

**A. Editing a child's content:** for example increasing the `quantity` of a line item.

~~~java
OrderLine line = entityManager.find(OrderLine.class, lineId);
line.changeQuantity(4); // assuming a domain method changing the quantity field
~~~

Hibernate may emit:

~~~sql
UPDATE order_line
SET quantity = ?
WHERE id = ?;
~~~

**B. Changing the parent a child references:** for example moving an employee to another department (in a model that allows reparenting).

~~~java
employee.setDepartment(newDepartment); // owning side changes
~~~

Hibernate may emit:

~~~sql
UPDATE employee
SET department_id = ?
WHERE id = ?;
~~~

In both cases, there is no mandatory reason to create an intermediate join table if the FK resides on the child table. For a bidirectional one-to-many association, changing the association is expressed via **the FK column on a row on the many side**.

> The `PurchaseOrder` example earlier had `orphanRemoval = true` and a helper that actively rejected assigning an `OrderLine` to another parent. That rule reflects the domain rule “a line item belongs exclusively to one order”. Moving a child to a new parent requires a model that permits moving, along with a bidirectional sync helper; do not apply the reparenting example verbatim to an aggregate with orphan removal enabled.

### Updating a managed entity does not require calling update()

When `OrderLine` is managed, Hibernate tracks dirty state and generates SQL at flush if needed. `session.update()` is a historical Hibernate API for a different situation; there is no need to call it after every setter. For a detached entity, merely mutating fields does not update the database automatically; the operation must run in an appropriate persistence context or use `merge()` according to JPA semantics.

## 8. Deleting a child: difference between removing from a collection and deleting a row

The effect of:

~~~java
order.removeLine(line);
~~~

depends on the mapping and schema.

### With `orphanRemoval = true`

In the example above, when an `OrderLine` is removed from the parent–child relationship, Hibernate can schedule a **`DELETE`**:

~~~sql
DELETE FROM order_line WHERE id = ?;
~~~

Calling `line.attachTo(null)` keeps the Java object graph synchronized; because of orphan removal, the business intent is to **permanently delete the line item**, rather than keeping it alive with a null FK. The `order_id NOT NULL` case aligns with the policy that a line item cannot live outside an order.

### If `orphanRemoval = false`

If you remove an element from the list **without changing the owning side**, Hibernate has no sufficient reason to change the FK. If the helper also sets `line.order = null`, Hibernate may emit:

~~~sql
UPDATE order_line SET order_id = NULL WHERE id = ?;
~~~

In an `order_id NOT NULL` schema, this statement will fail. If the business rule wants to “unlink while keeping the child”, you must allow a nullable FK (`optional = true` and a matching schema) or move the child to another parent according to explicit business logic.

### Comparing cascade REMOVE and orphanRemoval

| Mechanism | When it applies | Typical effect |
|---|---|---|
| `CascadeType.REMOVE` | When deleting the **parent entity** via `remove(parent)`. | Propagates the remove operation to children according to the mapping. |
| `orphanRemoval = true` | When a child is removed from the parent–child relationship; additionally JPA applies child-deletion semantics when the parent is removed. | Deletes child rows that no longer belong to the parent, even while the parent stays alive. |
| `ON DELETE CASCADE` in DB | When the DB receives a `DELETE` on a parent row with a cascading FK. | The database automatically deletes dependent rows; the ORM must coordinate to avoid a stale context. |

`CascadeType.REMOVE` **does not replace** `orphanRemoval` for handling `order.getLines().remove(line)`. Conversely, `orphanRemoval` does not mean a child that was just added to a collection and then removed before becoming managed/persisted must always emit a SQL delete; ORM rules and entity states still apply.

## 9. Deleting the parent: preserving foreign keys

In the model where an order owns all its line items:

~~~java
tx.begin();
PurchaseOrder order = entityManager.find(PurchaseOrder.class, orderId);
entityManager.remove(order);
tx.commit();
~~~

With `cascade = ALL` and `orphanRemoval = true`, Hibernate must handle deleting the line items before deleting the parent row, or use a mechanism compatible with constraints. An illustrative SQL sequence:

~~~sql
DELETE FROM order_line WHERE id = 1001;
DELETE FROM order_line WHERE id = 1002;
DELETE FROM purchase_order WHERE id = 101 AND version = 0;
~~~

The exact number of statements and execution order depend on Hibernate, the action queue, batching, cascade, and DB constraints. Without cascade remove enabled and with a default FK lacking `ON DELETE CASCADE`, the database typically blocks deleting a parent that still has children with a foreign-key violation.

### Do not automatically delete children if children have independent lifecycles

In a `Department` – `Employee` example, deleting a department should not necessarily delete all employees. In that case consider:

- rejecting department deletion if employees still remain;
- moving employees to another department within the transaction beforehand;
- allowing `department_id = NULL` if the domain allows unassigned employees.

Do not enable `CascadeType.REMOVE` merely for cleanup convenience if the many-side entity has independent meaning and lifecycle.

### Database cascade and Hibernate cascade are not the same thing

`@OnDelete(action = OnDeleteAction.CASCADE)` is a Hibernate extension that can support `ON DELETE CASCADE` foreign-key DDL in appropriate cases. Meanwhile `CascadeType.REMOVE` is an entity operation propagation policy at the ORM layer. Using DB cascade can reduce the number of SQL statements, but ORM caches, persistence context, and callbacks/lifecycle must be accounted for. Do not assume the two mechanisms are completely interchangeable.

## 10. Moving a child to another parent: an example requiring care

In an employee management system, an employee may be transferred from department A to B. Unlike an order line, an employee needs to continue existing when changing departments. The mapping is typically:

~~~java
@Entity
class Department {
    @Id
    Long id;

    @OneToMany(mappedBy = "department")
    List<Employee> employees = new ArrayList<>();
}

@Entity
class Employee {
    @Id
    Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    Department department;
}
~~~

Assuming both departments and the employee are managed in a transaction, the code must synchronize:

~~~java
Department oldDepartment = employee.department;
Department newDepartment = ...;

if (oldDepartment != null) {
    oldDepartment.employees.remove(employee);
}

employee.department = newDepartment;             // owning side
newDepartment.employees.add(employee);           // inverse side
~~~

The example illustrates manipulating them from within the same package or through corresponding domain methods. The SQL is typically:

~~~sql
UPDATE employee
SET department_id = :newDepartmentId
WHERE id = :employeeId;
~~~

Do not perform a two-step “set FK to null then assign new FK” if the FK is `NOT NULL` and can be updated directly. Likewise, **do not move an already-managed child between two collections that have orphanRemoval enabled** expecting the ORM to definitely interpret it merely as an FK transfer: removing from the old parent may cause the child to be treated as an orphan and scheduled for deletion. Domains that allow reparenting typically do not enable orphan removal, or they design the transfer operation explicitly to match the mapping and version.

## 11. FetchType: when does Hibernate load the collection and the parent?

JPA specifies different defaults for the two annotations:

| Relationship | JPA default | Behavior |
|---|---|---|
| `@OneToMany` | `FetchType.LAZY` | The collection on the parent is usually loaded on access, if not yet initialized. |
| `@ManyToOne` | `FetchType.EAGER` | The relationship to the parent defaults to requesting eager loading per JPA semantics; may be a join or an additional select. |

Therefore, real applications commonly declare them explicitly:

~~~java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();

@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;
~~~

`LAZY` is a loading strategy; **it does not change ownership or the location of the FK**. Even when the collection has not been loaded, the FK still lives in the child table. When calling `order.getLines().size()`, Hibernate may need to run SQL to load the collection or use an appropriate optimization mechanism.

### Lazy loading and Session lifecycle

~~~java
PurchaseOrder order;
try (Session session = sessionFactory.openSession()) {
    order = session.find(PurchaseOrder.class, orderId);
}

// Session is closed; an uninitialized collection can fail:
int count = order.getLines().size();
// org.hibernate.LazyInitializationException
~~~

To avoid this error, fetch the needed data while the persistence context is still active, or use a query projection/DTO. Do not solve the issue by turning on EAGER on every association; many EAGER relationships can cause heavy queries or N+1 issues.

### Should you open a transaction when reading?

A service should use an appropriate transaction, even for read-only operations, to ensure consistent resource boundaries and isolation. In Spring, `@Transactional(readOnly = true)` can be placed on the service. If the framework manages the transaction/session, do not manually close the EntityManager/Session it provides.

## 12. N+1 queries and strategies for loading many children

A query fetching 100 orders:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
    "select o from PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getLines().size());
}
~~~

If the collection is lazily loaded separately for each order, Hibernate may execute:

~~~sql
SELECT ... FROM purchase_order;             -- 1 query fetching 100 orders
SELECT ... FROM order_line WHERE order_id=?; -- for the first order
SELECT ... FROM order_line WHERE order_id=?; -- for the second order
-- ... potentially 98 more queries
~~~

This is the **N+1 query problem**: one initial query plus N extra queries. The FK location is not the sole cause; N+1 happens because of the fetch plan and how the collection is accessed.

### 12.1. Fetch join when the full collection is truly needed

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
    """
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    where o.orderCode like :prefix
    """,
    PurchaseOrder.class
).setParameter("prefix", "PO-%")
 .getResultList();
~~~

The SQL conceptually JOINs `purchase_order.id = order_line.order_id`, loading the child rows alongside. Because each order has multiple lines, the SQL result may repeat the order's columns; Hibernate merges the entities in the persistence context. In Hibernate 6, duplicate entity results from join fetch are handled by the version's de-duplication mechanism, while `distinct` in HQL/JPQL and SQL has its own semantics; use it when appropriate.

**Pagination note:** Combining a collection fetch join with `setFirstResult()/setMaxResults()` can lead to in-memory pagination or warnings/errors depending on Hibernate configuration. If you need to paginate orders, one design approach is to query the parent IDs for the page first, then load the needed collections for that group of IDs.

### 12.2. Batch fetching

Hibernate provides `@BatchSize` or the `hibernate.default_batch_fetch_size` property to load multiple lazy collections/entities in batches, reducing the number of queries compared to loading one collection at a time.

~~~java
@org.hibernate.annotations.BatchSize(size = 20)
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines = new ArrayList<>();
~~~

Hibernate can load uninitialized collections for multiple parent IDs using a single SQL statement with multiple `IN` values or an equivalent dialect-appropriate strategy.

### 12.3. Subselect fetching

`@Fetch(FetchMode.SUBSELECT)` is a Hibernate-specific mechanism that can load collections of multiple parent entities based on a subselect containing the original parent query. It can be useful for certain workloads, but is not suited by default for every query.

### 12.4. Projection instead of loading the full graph

If the API only needs the line count of each order, an aggregate query may be more appropriate:

~~~java
List<Object[]> counts = entityManager.createQuery(
    """
    select o.id, count(l)
    from PurchaseOrder o
    left join o.lines l
    group by o.id
    """,
    Object[].class
).getResultList();
~~~

The query does not need to initialize the entire `List<OrderLine>`. Choose the fetch plan based on the data the endpoint needs, not out of a desire to avoid every lazy exception by loading everything.

## 13. How does JPQL JOIN see the owning side?

JPQL/HQL uses **entity and property names**, not FK column names directly:

~~~java
// Find line items by order code:
List<OrderLine> lines = entityManager.createQuery(
    """
    select l
    from OrderLine l
    where l.order.orderCode = :code
    """,
    OrderLine.class
).setParameter("code", "PO-001")
 .getResultList();
~~~

Hibernate understands `l.order` is a `@ManyToOne`, from which it can join the `purchase_order` table or optimize according to the mapping. In the opposite direction:

~~~java
List<PurchaseOrder> orders = entityManager.createQuery(
    """
    select distinct o
    from PurchaseOrder o
    join o.lines l
    where l.sku = :sku
    """,
    PurchaseOrder.class
).setParameter("sku", "BOOK-01")
 .getResultList();
~~~

`join o.lines` traverses the inverse collection yet still represents the relationship defined by `order_line.order_id` in the database. `mappedBy` never forbids JOIN queries from the parent side; it only states which side writes the FK when synchronizing state.

### JOIN and JOIN FETCH are different

- `join o.lines l` serves query conditions, select/filter/order; it does not by default force Hibernate to initialize the entire collection.
- `join fetch o.lines` requests fetching the association as part of the result, reducing subsequent lazy selects at the cost of potentially multiplying SQL rows.

Both use the same relationship metadata. Do not use fetch join in every query just because you can write it.

## 14. `List`, `Set`, and the meaning of order

`@OneToMany` can use `List<OrderLine>`, `Set<OrderLine>`, or another JPA-supported collection. Choose the collection type for business semantics:

| Type | Key characteristic | Caveat |
|---|---|---|
| `List<OrderLine>` | Elements have an order in Java. | Query order after reload is not automatically guaranteed without `@OrderBy`/`@OrderColumn`. |
| `Set<OrderLine>` | Disallows duplicate elements according to `equals()/hashCode()`. | Equality/hash code of entities with generated IDs must be designed carefully. |
| `Collection<OrderLine>` | Describes a collection of elements when index-based API is not needed. | The provider still chooses the concrete collection; do not arbitrarily replace a managed collection. |

### `@OrderBy`: sorting by property on read

~~~java
@OneToMany(mappedBy = "order")
@OrderBy("sku ASC")
private List<OrderLine> lines = new ArrayList<>();
~~~

Hibernate uses ordering in SQL or an appropriate load plan, but `@OrderBy` does not create an element position column itself.

### `@OrderColumn`: storing element positions

~~~java
@OneToMany(mappedBy = "order")
@OrderColumn(name = "line_position")
private List<OrderLine> lines = new ArrayList<>();
~~~

`@OrderColumn` requires a position column in the schema and generates write operations to synchronize order. When reordering or inserting in the middle of the list, Hibernate may have to update many `line_position` values. For bidirectional associations, list position mapping must be designed to match the schema, owning/inverse semantics, and provider capabilities; **do not treat `@OrderColumn` as merely an annotation that changes sort order**.

### `Set` and auto-generated IDs

If an entity's `hashCode()` is computed solely from `id` and `id` changes from null to a number upon persist, an element inside a `HashSet` may no longer be found in the right bucket. Equality implementations must account for the transient/managed/detached lifecycle, immutable business keys, or an appropriate stable strategy. Using `List` does not mean you can skip preventing duplicate additions of the same object in helpers.

## 15. Cascades: propagating lifecycle operations, not FK ownership

`cascade = CascadeType.ALL` often leads beginners to think the parent side becomes the owning side. In reality:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
~~~

**Cascade** decides which `persist/merge/remove/refresh/detach` operations on the parent can propagate to children. **mappedBy/owning side** decides where the FK is mapped. The two mechanisms solve two different problems.

| CascadeType | General meaning | Common use case |
|---|---|---|
| `PERSIST` | Persisting parent propagates to new children. | Creating an order together with its line items. |
| `MERGE` | Merging parent propagates to child state per JPA semantics. | Deliberately synchronizing a detached aggregate. |
| `REMOVE` | Deleting parent propagates to deleting children. | Children belong wholly to the parent's lifecycle. |
| `REFRESH` | Refreshing parent propagates to children if configured. | Re-reading the graph when genuinely needed. |
| `DETACH` | Detaching parent propagates to children. | Detaching an aggregate from the persistence context. |
| `ALL` | Includes all cascades above. | Aggregates where the parent is responsible for the entire child lifecycle. |

Do not arbitrarily enable `REMOVE` or `ALL` on `@ManyToOne`:

~~~java
// Dangerous for business logic if deleting one line deletes the whole order:
@ManyToOne(cascade = CascadeType.REMOVE)
private PurchaseOrder order;
~~~

In a model where multiple children reference one parent, cascading REMOVE **from child up to parent** can delete the parent when you only wanted to delete one child, or cause FK violations with the other children. You usually want cascade from the aggregate root down to owned children, not cascading deletes from each child up to a shared parent.

## 16. Nullable FK, `optional`, and `null` values

Two annotations commonly seen on the many side:

~~~java
@ManyToOne(optional = false, fetch = FetchType.LAZY)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;
~~~

- `optional = false` expresses a required association at the JPA mapping level.
- `@JoinColumn(nullable = false)` describes FK column nullability in the schema/mapping.
- `order_line.order_id NOT NULL` is the actual database constraint.

These three layers should be consistent. An annotation alone does not completely replace a DB constraint. If the application calls a setter making `order = null`, Hibernate or the database may reject it at flush; having the parent's collection still contain the child will not save a `null` owning side.

With an optional association:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
@JoinColumn(name = "department_id", nullable = true)
private Department department;
~~~

In a schema allowing a null FK, detaching from a department can be expressed as `UPDATE employee SET department_id = NULL`. Whether the behavior means “delete employee” still depends on `orphanRemoval` and business rules.

## 17. `mappedBy` must be the field/property name on the child entity

This is a common configuration mistake:

~~~java
@OneToMany(mappedBy = "order_id") // WRONG: this is the SQL column name
private List<OrderLine> lines;
~~~

If the child entity has:

~~~java
@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder purchaseOrder;
~~~

then `mappedBy` must be `"purchaseOrder"`:

~~~java
@OneToMany(mappedBy = "purchaseOrder")
private List<OrderLine> lines;
~~~

Hibernate/JPA validates mappings at startup; a wrong `mappedBy` name or one referencing a property that does not represent the corresponding relationship usually causes a mapping exception. You do not need to create an `orderId` field in the child entity just for `mappedBy` to point to it; Hibernate can manage the FK through the `PurchaseOrder order` object association.

### What if you want to read the parent ID without initializing the association?

Normally you can access `line.getOrder().getId()` with a proxy and known identifier without loading the entire parent in many Hibernate configurations, though do not treat that as an absolute guarantee across every access type/provider/runtime. Another option is a query projection fetching the ID. If you add an `orderId` field mapped to the same `order_id` column, avoid mapping two sources writing to the same column:

~~~java
@Column(name = "order_id", insertable = false, updatable = false)
private Long orderId;
~~~

A read-only field like this can be useful when genuinely needed, but the `orderId` state within the same entity may not update immediately when `line.order` changes until Hibernate synchronizes/refreshes. Do not duplicate mappings by default without an actual need.

## 18. Flush sequence: who generates the SQL for the relationship?

~~~mermaid
sequenceDiagram
    participant App as Java Service
    participant P as PurchaseOrder
    participant L as OrderLine
    participant H as Hibernate Session
    participant DB as Database

    App->>P: addLine(line)
    P->>P: lines.add(line)
    P->>L: attachTo(this)
    Note over L: order reference is the owning side
    App->>H: persist(order)
    H->>H: cascade persist to line
    App->>H: flush() / commit()
    H->>DB: INSERT purchase_order(...)
    DB-->>H: parent row exists
    H->>DB: INSERT order_line(order_id, ...)
    DB-->>H: valid FK
    H-->>App: flush completes
~~~

The diagram illustrates the essence, not a fixed internal call sequence. Hibernate has a persistence context, ActionQueue, entity insert/update/delete actions, SQL generation, and a JDBC coordinator; ID generators may fetch sequences before the insert steps. For already-managed entities whose association changes, owning-side dirty checking lets Hibernate generate the appropriate FK `UPDATE` at flush.

### When does the SQL run?

Calling `order.addLine(line)` only updates Java references. When the session/context manages the related entities, Hibernate detects the changes to write and synchronizes at flush. Flush can occur when explicitly calling `entityManager.flush()`, before commit, or before certain queries depending on flush mode and query spaces.

**Flush is not commit.** Even after a successful flush, the transaction can still roll back; in that case both the newly inserted parent row and child rows are rolled back if they belong to the same database transaction.

## 19. Cases where the child entity already exists or is detached

Not every `OrderLine` added to a list is a brand-new entity:

| Child state | Meaning | What to watch out for |
|---|---|---|
| **Transient** | New object not yet managed; no DB row yet. | Needs explicit persist on child or cascade PERSIST from parent. |
| **Managed** | Currently managed by the persistence context. | Changing `line.order` can be dirty-checked and have its FK written at flush. |
| **Detached** | Object previously managed but detached from the context. | Changing fields does not auto-write; `persist()` may be invalid, merge has different semantics. |
| **Removed** | Entity already marked for deletion. | Do not “rescue” it by re-adding it to the collection and expecting the ORM to cancel the DELETE in all cases. |

### Why should `merge()` be used carefully?

~~~java
PurchaseOrder managed = entityManager.merge(detachedOrder);
~~~

`merge()` copies the state of the detached graph into **the returned managed instance**; it does not turn the original `detachedOrder` object into a managed one. With `cascade = MERGE`, Hibernate also traverses related associations. If the detached graph has a collection missing children because an API client sent an incomplete list, merging with `orphanRemoval` can cause unintended changes.

For order-update APIs, it is usually easier to control when you:

1. Load the current managed entity inside a transaction.
2. Check permissions and business conditions.
3. Call domain methods to add/edit/remove each line deliberately.
4. Commit the transaction.

Do not treat a request DTO containing a list of IDs as the complete relationship state and call merge mechanically, especially on aggregates with orphan removal.

## 20. Optimistic locking and conflicts when editing the list

For instance, `PurchaseOrder` already has `@Version`:

~~~java
@Version
private long version;
~~~

Version helps Hibernate detect concurrent updates according to mapping and optimistic-locking semantics. However, modifying an **inverse collection** `@OneToMany(mappedBy = "order")` should not be assumed to always guarantee incrementing the parent's version in every provider/configuration. The FK column is owned by the child side; versioning for collection/inverse-side changes depends on the optimistic locking scope and Hibernate mapping details.

For example, two users add lines to an order concurrently:

~~~text
Transaction A: read order 101, add line A
Transaction B: read order 101, add line B
Transaction A: commit
Transaction B: commit
~~~

In many DB models, both new lines can be inserted successfully if no separate constraint is violated; this is not necessarily a bug. However, if the business rule requires “at most N lines per order” or “no two lines with the same SKU”, transactions must coordinate concurrency control:

- Appropriate UNIQUE constraints, e.g., `UNIQUE(order_id, sku)` if the business truly forbids duplicate SKUs.
- Optimistic/pessimistic locking on the aggregate or relevant record.
- Atomic updates or appropriate transaction isolation when checking count conditions.

**Having `@Version` on the parent alone does not automatically protect all invariants in the child table** if FK/collection changes do not trigger a version check the way the application assumes. Design and verify a single write path suited to the business rules.

## 21. When collections are large: no need to load all children to get the count

A `PurchaseOrder` with thousands of `OrderLine`s will create a huge collection in the persistence context if you call `getLines()` to load them all. Operations like `contains()`/`size()` on a lazy collection may trigger SQL or initialization depending on Hibernate and the collection implementation.

If the UI only needs the line count:

~~~java
Long count = entityManager.createQuery(
    """
    select count(l)
    from OrderLine l
    where l.order.id = :orderId
    """,
    Long.class
).setParameter("orderId", orderId)
 .getSingleResult();
~~~

If you only want to delete a child whose ID is already known, you can load the child in the transaction, verify it belongs to the expected parent, and then delete it via the appropriate domain method/`remove()`. Do not force loading the entire collection on every endpoint when unnecessary.

### Batch processing

When inserting thousands of children, batching can be helpful:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
~~~

A `SEQUENCE` ID generator and insert statements of the same shape increase the likelihood of JDBC batching. With `IDENTITY`, entity insert batching is typically limited because the DB generates keys on insert. Batchability also depends on mapping, driver, and flush boundaries. `@OneToMany(mappedBy)` by itself does not guarantee every insert will be batched.

When processing large batches, consider periodic `flush()`/`clear()` in chunks and detaching entities from the persistence context. With parent–child graphs, clearing mid-way can detach the parent while later code still needs cascade; organize transactions and object state carefully rather than applying a flush/clear loop mechanically.

## 22. API serialization and bidirectional reference cycles

If you return an entity directly to a JSON serializer, bidirectional associations can create a recursive loop:

~~~text
Order -> lines[0] -> order -> lines[0] -> order -> ...
~~~

Beyond reference cycles, the serializer can trigger lazy loading after the session has closed. Therefore, for APIs consider converting to DTOs:

~~~java
public record OrderLineView(Long id, String sku, int quantity) {}

public record OrderView(
    Long id,
    String orderCode,
    List<OrderLineView> lines
) {}
~~~

Build the DTO while still inside the transaction:

~~~java
OrderView view = new OrderView(
    order.getId(),
    order.getOrderCode(),
    order.getLines().stream()
        .map(line -> new OrderLineView(
            line.getId(), line.getSku(), line.getQuantity()
        ))
        .toList()
);
~~~

Jackson can be configured with annotations handling back-references or identity, but those concern serialization and **do not change JPA's owning side/FK**. DTOs also help bound API payloads, avoid exposing sensitive data, and keep queries controlled in the service layer.

## 23. How to test a bidirectional association?

In an integration test using a real database or compatible test database, create one parent and two children, flush, clear, and then reload to verify **both database data and the object graph**:

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

PurchaseOrder order = new PurchaseOrder("PO-TEST");
OrderLine first = new OrderLine("A", 1);
OrderLine second = new OrderLine("B", 2);

order.addLine(first);
order.addLine(second);

entityManager.persist(order);
entityManager.flush();
Long orderId = order.getId();

entityManager.clear(); // next read does not reuse old managed objects

PurchaseOrder reloaded =
    entityManager.find(PurchaseOrder.class, orderId);

assert reloaded != null;
assert reloaded.getLines().size() == 2;
for (OrderLine line : reloaded.getLines()) {
    assert line.getOrder().getId().equals(orderId);
}

tx.commit();
~~~

If the environment disables Java assertions, use JUnit/AssertJ assertion APIs so test outcomes do not depend on the `-ea` flag. The snippet above illustrates the sequence and invariants, not a replacement for a complete test class/framework.

### Verify the FK column directly

~~~sql
SELECT l.id, l.order_id, l.sku
FROM order_line l
WHERE l.order_id = :order_id
ORDER BY l.id;
~~~

The result must show two rows with `order_id` matching the parent's key. This is clear proof that the FK is stored in **the many-side table**. Looking only at the in-memory collection can miss cases where the two Java sides were not synchronized.

### Testing remove/orphanRemoval

In a new transaction, load the order and collection, call `removeLine(first)` on a managed element, flush, clear, and re-query:

- The parent collection shrinks by one element.
- With `orphanRemoval = true`, the child row is deleted from `order_line`.
- The parent row still exists.
- No child row references an invalid FK.

### Testing constraints

Attempt to persist an `OrderLine` with `order = null` in an `order_id NOT NULL` schema. Expect Hibernate or the DB to reject it at flush. After the error, roll back and close the persistence context; do not keep using a session/transaction that has just encountered a constraint error.

## 24. Mapping mistakes and how to diagnose their causes

| Symptom | Common cause | What to check |
|---|---|---|
| Adding child to list writes `order_id = NULL` in DB | Only mutated inverse collection without setting `child.order` | Use helpers updating both sides; inspect owning side before flush. |
| Hibernate reports a `mappedBy` error | Name in `mappedBy` does not match property on child | Use the Java field name of `@ManyToOne`, not the SQL column name. |
| Unexpected join table exists | Unidirectional one-to-many mapping or configuration not properly declaring `mappedBy`/`JoinColumn` | Check mappings on both entities and schema generation. |
| Removing from list leaves row in DB | `orphanRemoval = false` or owning side unchanged | Decide whether business rule is detach or delete; mapping/schema nullability must match. |
| Deleting child causes FK error or accidentally deletes parent | Cascade REMOVE placed from child to parent or other dependencies | Check cascade direction, delete constraints, and related graph. |
| Querying 100 parents produces over 100 SQL statements | N+1 lazy collections | Use fetch join/batch fetching/projection as appropriate. |
| `LazyInitializationException` in controller | Collection unloaded after session closes | Load data/DTO inside transaction. |
| JSON serialization recurses infinitely | Bidirectional parent -> children -> parent | Use DTOs or configure serializer deliberately. |
| Moving child to new parent deletes it | `orphanRemoval` on old parent turns child into orphan | Use a model without orphan removal if reparenting is allowed, or design transfer differently. |
| `ConstraintViolationException` on child persist | Parent not yet persisted, null FK, schema constraint mismatch | Check `child.order`, flush order, and cascade persist/ID strategy. |
| Java collection differs from DB even though FK is right | Only mutated owning side without updating loaded inverse collection | Use domain helpers and refresh/reload when needed. |

### Mistake: placing `@JoinColumn` on the inverse side

~~~java
@OneToMany(mappedBy = "order")
@JoinColumn(name = "order_id") // Overlapping ownership configuration
private List<OrderLine> lines;
~~~

This is not the standard way to model a single-FK bidirectional association. `mappedBy` states the collection does not own the association; `@JoinColumn` is normally placed on the owning side. Place `@JoinColumn(name = "order_id")` on `OrderLine.order` and keep only `mappedBy = "order"` on the parent collection.

### Mistake: confusing `mappedBy` with cascade

`mappedBy` is **relationship** metadata. It does not automatically enable cascade persist/remove, does not automatically delete orphans, and does not automatically control fetch mode. These behaviors must be decided using their own annotations.

## 25. Comparing three ways to represent one-to-many

| Model | Mapping | FK/Join table | Notable points |
|---|---|---|---|
| Unidirectional from child only | `@ManyToOne @JoinColumn` on child | FK in child table | Simple if `parent.getChildren()` is not needed. |
| Bidirectional | `@OneToMany(mappedBy)` on parent + `@ManyToOne @JoinColumn` on child | FK in child table | Bidirectional navigation; owning side is child; must sync Java references. |
| Unidirectional from parent | `@OneToMany` on parent, no `mappedBy` | May use default join table or FK if `@JoinColumn` is specified | SQL/lifecycle/cost can differ; parent is the owning side per specific mapping. |

### When you only need to query from the parent, must you declare a collection?

No. You can keep the association only on the child side:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "order_id")
private PurchaseOrder order;
~~~

When you need an order's lines:

~~~java
List<OrderLine> lines = entityManager.createQuery(
    "select l from OrderLine l where l.order.id = :orderId",
    OrderLine.class
).setParameter("orderId", orderId)
 .getResultList();
~~~

This eliminates managing the inverse collection in Java. Only add `@OneToMany(mappedBy)` when the object graph genuinely needs to access or control the collection, not merely because the database has an FK.

## 26. Design workflow for a bidirectional one-to-many relationship

Before writing annotations, determine:

1. **Relationship in the domain:** How many children can one parent have? Must every child have a parent? Can a child move between parents?
2. **Schema:** FK resides in the child table; is it `NOT NULL`, and are index/unique/check constraints needed?
3. **Owning side:** `@ManyToOne` field on the child, `@JoinColumn` pointing to the exact FK column.
4. **Inverse side:** `@OneToMany(mappedBy = "parentFieldNameInChild")` on the parent.
5. **Reference synchronization:** Domain methods update both the list and `child.parent`; restrict public mutation in two different places.
6. **Lifecycle:** Do children live independently or belong wholly to the parent? Choose cascade and orphanRemoval based on business rules.
7. **Fetch plan:** Default lazy on the collection side, deliberately fetch parent or children when needed, avoiding N+1 and lazy loading outside transactions.
8. **Transactions and concurrency:** Persist/update/delete inside transactions; verify optimistic locking, FKs, unique constraints, and concurrent invariants.
9. **Verification:** Flush, clear, reload, inspect SQL/DB, and verify both Java directions after every create, reparent, and delete operation.

### Mental model

~~~text
Java one side                    Java many side
PurchaseOrder.lines              OrderLine.order
@OneToMany(mappedBy="order")     @ManyToOne
        |                         @JoinColumn(name="order_id")
        |                                  |
        +------ same association ----------+
                                           |
                                           v
                                Database: order_line.order_id
                                      FOREIGN KEY
                                           |
                                           v
                                purchase_order.id
~~~

**Bidirectional** means both parent and child have reference paths in Java. **One owning side** means Hibernate uses the `@ManyToOne` side to determine the FK value in the database. When both Java sides are synchronized, cascade/orphanRemoval are chosen according to business lifecycle, and transactions protect write operations, `@OneToMany(mappedBy)` becomes a clear, controllable, and effective mapping for one-to-many associations in Hibernate.
