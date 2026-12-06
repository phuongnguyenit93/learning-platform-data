# Database Constraints Make SQL Order Matter

## 1. Why isn't Java method call order necessarily SQL order?

In Hibernate ORM, developers usually operate on **managed objects** rather than issuing SQL immediately:

```java
session.remove(oldProduct);
session.persist(newProduct);
```

Looking at the Java order, one gets the impression that the old record will be deleted first, and then the new record will be inserted. Yet in Hibernate's **write-behind** model, many operations are recorded in the **Persistence Context** and **`ActionQueue`**; at **flush** time, Hibernate organizes and executes SQL in action groups aligned with mappings and dependencies.

SQL order therefore **does not match the call order of `persist()`, `remove()`, and setters**. If two records share a value protected by `UNIQUE`, an `INSERT` sent before `DELETE` can cause the database to reject it, even though after all changes complete the intended state has no duplicates.

Example of a table with a unique constraint on `sku`:

```text
Initial state:
  Product#10  sku = "BOOK-001"

Application intent:
  remove(Product#10)
  persist(Product#20, sku = "BOOK-001")

SQL order that can happen at flush:
  INSERT Product#20, sku = "BOOK-001"   <-- UNIQUE error
  DELETE Product#10                     <-- has not run yet
```

This is why studying **Dirty Checking and Flush** must examine database constraints. Each SQL statement is checked by the database under the corresponding transaction and constraint rules, not just against a snapshot of "the final state the developer wanted to reach".

### After this lesson, you will understand

- How Hibernate accumulates changes before `flush()` and why `ActionQueue` needs its own action order.
- How foreign keys, `NOT NULL`, `UNIQUE`, primary keys, and `CHECK` affect the SQL execution schedule.
- Why **insert-before-delete**, swapping unique values, and updating list positions fail easily.
- How cascades, `orphanRemoval`, collections, and bidirectional relationships relate to SQL order.
- When **explicit flush**, redesigning the domain model, or **deferrable constraints** are appropriate choices.
- The risks of treating `hibernate.order_inserts`, `hibernate.order_updates`, or JDBC batching as universal "ordering fixes".

> Examples target modern Hibernate ORM with the `jakarta.persistence.*` namespace, primarily Hibernate ORM 6.x. Internal `ActionQueue` details can vary across versions, yet the principle "Java operation order is not a SQL ordering contract" is always worth remembering.

## 2. Three layers deciding whether a change succeeds

Before diving into examples, distinguish:

| Layer | Responsibility | What not to assume |
|---|---|---|
| **Java/domain model** | Validates business rules, mutates object state | Setter succeeding means the DB will accept it |
| **Hibernate Persistence Context and ActionQueue** | Dirty checking, cascades, organizing INSERT/UPDATE/DELETE at flush | Executes SQL in Java statement order |
| **Database** | Executes statements and constraints on real data | Only validates the final state of the entire transaction |

A change can be completely valid in memory yet be rejected by the database due to an **intermediate state** when each statement executes.

```mermaid
flowchart LR
    A["Java operations<br/>persist / setter / remove"] --> B["Persistence Context<br/>records changes"]
    B --> C["Hibernate flush<br/>ActionQueue"]
    C --> D["JDBC SQL statements<br/>execution order"]
    D --> E{"DB constraints"}
    E -->|"Valid"| F["Continue transaction"]
    E -->|"Violated"| G["SQL error / rollback"]
    F --> H["COMMIT or ROLLBACK"]
```

### Distinguishing flush and commit

```java
session.persist(entity); // Transitions new entity to managed state.
session.flush();          // Synchronizes pending changes to JDBC.
tx.commit();              // Confirms transaction if everything succeeds.
```

`flush()` **is not commit**. It can cause the database to detect a constraint violation before commit; the transaction is still unconfirmed. Some constraints may be deferred until commit on databases supporting deferrable constraints, though not all constraints behave that way.

## 3. Hibernate ActionQueue is not simply a chronological queue

Hibernate uses **transactional write-behind**. When you call `persist()`, modify a managed entity, or call `remove()`, the ORM may register one or more actions to execute later.

Example:

```java
Product a = session.find(Product.class, 10L);
session.remove(a);

Product b = new Product("BOOK-001", "New book");
session.persist(b);

// SQL has not necessarily been emitted at each call above.
session.flush();
```

An overview of action groups Hibernate processes:

1. Handle orphan removal where mapped.
2. Execute pending entity INSERTs.
3. Execute entity UPDATEs detected by dirty checking.
4. Process collection operations such as remove/update/recreate.
5. Execute entity DELETEs.

In Hibernate 6.x documentation, the detailed order of executable actions can be expressed through groups such as `OrphanRemovalAction`, `EntityInsertAction`, `EntityUpdateAction`, `CollectionRemoveAction`, `CollectionUpdateAction`, `CollectionRecreateAction`, and `EntityDeleteAction`. Other groups also exist depending on mutation type and version.

**Do not turn this group list into an immutable API or contract across all versions.** It explains why Hibernate must order SQL to support cascades, relationships, and batching, rather than running every statement in Java setter order.

### Why doesn't the ORM just run each statement immediately?

- Hibernate needs to **coalesce changes** to synchronize by unit of work.
- Entities have **parent–child** relationships, requiring parent INSERT before child and child DELETE before parent.
- JDBC batching is useful when multiple mutations share the same structure.
- Hibernate must coordinate collection tables, foreign keys, identifier generation, and dirty checking.
- A transaction can modify the same entity multiple times before flush; the ORM may emit SQL containing only the final state to save.

Optimizing ordering and dependencies does not mean Hibernate can deduce every **special business constraint** such as "before inserting a row with code X, delete any old row using code X".

## 4. Case 1: UNIQUE constraint and INSERT before DELETE

Suppose table `catalog_items`:

```sql
CREATE TABLE catalog_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    CONSTRAINT uk_catalog_item_sku UNIQUE (sku)
);
```

The `UNIQUE (sku)` constraint ensures that at the database's check time, no two distinct rows share the same SKU.

### 4.1. Entity

```java
package com.example.catalog;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "catalog_items")
public class CatalogItem {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "sku", nullable = false,
            unique = true, length = 64)
    private String sku;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    protected CatalogItem() {}

    public CatalogItem(String sku, String displayName) {
        this.sku = sku;
        this.displayName = displayName;
    }
}
```

The `SEQUENCE` mapping and IDENTITY DDL above **are only used to illustrate independent aspects**; in a real runnable project, configure the generator consistently with the schema (either change the ID DDL to sequence mapping or change the entity to `IDENTITY`). The UNIQUE analysis below does not depend on the ID generation type.

### 4.2. Delete then add in the same flush

```java
CatalogItem oldItem =
    session.find(CatalogItem.class, oldItemId);

session.remove(oldItem);

CatalogItem replacement =
    new CatalogItem("BOOK-001", "Phiên bản mới");
session.persist(replacement);

// At this point, two requests have been registered.
session.flush();
```

If `oldItem` has SKU `BOOK-001`, the database may receive the INSERT for `replacement` **before** receiving the DELETE for `oldItem`. When the constraint is checked immediately, the INSERT is rejected because the duplicate SKU still exists.

The application may think "at the end only one BOOK-001 row remains", yet the database cannot accept a statement violating a unique constraint just because Hibernate plans to delete the old row afterward.

### 4.3. One workaround: split into two flush phases in the same transaction

If business rules genuinely mandate **deleting the old row and then creating a new row**:

```java
Transaction tx = session.beginTransaction();
try {
    CatalogItem oldItem =
        session.find(CatalogItem.class, oldItemId);

    session.remove(oldItem);
    session.flush(); // Push the old DELETE to the DB first.

    CatalogItem replacement =
        new CatalogItem("BOOK-001", "Phiên bản mới");
    session.persist(replacement);

    tx.commit(); // Flush again if needed, then commit.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

The first `flush()` **does not commit**; both phases remain in the same transaction. If the subsequent INSERT fails and the transaction rolls back, the earlier DELETE is also rolled back per database semantics.

**Condition:** no other foreign key blocks deleting `oldItem`. If the old row is referenced by other tables, handle their relationships and constraints by design rather than using flush as an "FK bypass".

### 4.4. Often a better approach: update the existing entity

If the SKU identifies the same product across versions, you may not need to delete and insert. Instead:

```java
CatalogItem item = session.find(CatalogItem.class, itemId);
item.rename("Phiên bản mới"); // Assuming the entity has this method.
```

Hibernate dirty checking updates the existing row. Primary key, foreign keys pointing to the product, and reference history remain intact.

**Design question:** Is "replacing the row" truly creating a different business entity, or merely editing attributes of the same entity? Clarifying identity can eliminate the DELETE/INSERT conflict completely.

## 5. Case 2: foreign keys require parent to exist before child

Suppose order and order-line tables:

```sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_code VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_line_order
        FOREIGN KEY (order_id) REFERENCES orders(id)
);
```

`order_lines.order_id` has both **`NOT NULL`** and **FOREIGN KEY**:

- Cannot be `NULL`.
- When non-`NULL`, must reference a valid `orders.id`.

### 5.1. Bidirectional relationship mapping

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected Order() {}

    public Order(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public void addLine(String productCode, int quantity) {
        lines.add(new OrderLine(this, productCode, quantity));
    }
}
```

Child entity:

```java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private Order order;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(Order order, String productCode, int quantity) {
        this.order = Objects.requireNonNull(order);
        this.productCode = productCode;
        this.quantity = quantity;
    }
}
```

These snippets focus on mapping; real classes require the corresponding imports (`jakarta.persistence.*`, `java.util.List`, `java.util.ArrayList`, `java.util.Objects`).

### 5.2. Persisting the aggregate

```java
Order order = new Order("ORD-2026-001");
order.addLine("SKU-A", 2);
order.addLine("SKU-B", 1);

session.persist(order);
```

Because `Order.lines` has cascade persist and each `OrderLine` points to its owner, Hibernate has sufficient information to plan saving the new entities. With IDENTITY, the parent INSERT may run early to get the ID; otherwise, ActionQueue can order INSERTs by dependency.

Logically valid SQL order is:

```sql
INSERT INTO orders (...) VALUES (...);
INSERT INTO order_lines (order_id, ...) VALUES (...);
INSERT INTO order_lines (order_id, ...) VALUES (...);
```

**Do not try to force Hibernate to INSERT child before parent** when the FK lacks a target row, nor assume cascade can repair flawed mappings.

### 5.3. Adding child only to the inverse collection is insufficient

In a bidirectional relationship, `OrderLine.order` is the **FK owning side**. If you do:

```java
order.getLines().add(new OrderLine(null, "SKU-A", 2));
```

without assigning `child.order`, Hibernate may lack an `order_id` value when inserting the child. `nullable = false` will cause an error either before or at the database.

A helper such as `order.addLine(...)` should maintain both the parent's collection and the child's `order` reference.

### 5.4. Circular dependency: both sides NOT NULL

If table A has FK `a.b_id NOT NULL` and table B has FK `b.a_id NOT NULL`, both needing creation simultaneously, the database can deadlock into an impossible order:

```text
INSERT A requires B to exist.
INSERT B requires A to exist.
```

No simple INSERT order satisfies both immediate FKs. Remedies can include:

- Adjusting the **relationship model**, removing redundant FKs or identifying a true owning side.
- Making one FK nullable and updating it in a later phase if the domain permits.
- Using shared primary key `@MapsId` for identity-dependent one-to-one relationships when appropriate.
- Using deferrable FKs on databases that support them, along with compatible mapping and transaction handling.

This is a **schema design issue**, unsolvable merely by reordering `persist()` calls.

## 6. Case 3: deleting parent before child violates FOREIGN KEY

With the same schema, if `Order#10` still has two `OrderLine`s, direct SQL:

```sql
DELETE FROM orders WHERE id = 10;
```

will be rejected by the database if FKs from `order_lines` still reference it and the constraint lacks `ON DELETE CASCADE`.

To delete safely, children must be handled first:

```sql
DELETE FROM order_lines WHERE order_id = 10;
DELETE FROM orders WHERE id = 10;
```

### Cascade REMOVE and orphanRemoval

For child entities **truly belonging to the owner's lifecycle**, you can declare:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.REMOVE},
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

When calling:

```java
Order order = session.find(Order.class, orderId);
session.remove(order);
```

Hibernate can register deletions for children and parent, executing them in the order needed to satisfy FKs. Keep in mind:

- `cascade = REMOVE` should only be used when the child belongs to the owner conceptually.
- `orphanRemoval = true` applies primarily when a child is detached from the association and must not exist independently.
- `@ManyToOne` pointing to shared entities like `Customer` or `Product` normally **should NOT cascade REMOVE**.
- If using bulk HQL/native DELETE or SQL outside Hibernate, do not assume JPA cascades execute per entity.

### Database `ON DELETE CASCADE`

An FK can be declared:

```sql
CONSTRAINT fk_line_order
    FOREIGN KEY (order_id)
    REFERENCES orders(id)
    ON DELETE CASCADE
```

Then the database itself can delete child rows when the parent is deleted directly. This is a **schema policy**, distinct from ORM cascade. Some Hibernate mappings offer specialized annotations related to database-level cascade, yet DDL and actual behavior must be verified; do not assume all SQL DELETEs flow through Hibernate identically.

## 7. Case 4: UNIQUE on list position and swap operations

An application manages a to-do list with drag-and-drop user ordering. The database has columns:

```sql
CREATE TABLE board_tasks (
    id BIGINT PRIMARY KEY,
    board_id BIGINT NOT NULL,
    position INTEGER NOT NULL,
    title VARCHAR(200) NOT NULL,
    CONSTRAINT uq_board_position UNIQUE (board_id, position),
    CONSTRAINT ck_board_position CHECK (position >= 0)
);
```

Initially:

```text
id     board_id     position     title
10     1            0            A
11     1            1            B
```

The application wants to swap A and B:

```java
taskA.setPosition(1);
taskB.setPosition(0);
```

At the end, each position still holds only one task. Yet if Hibernate emits:

```sql
UPDATE board_tasks SET position = 1 WHERE id = 10;
UPDATE board_tasks SET position = 0 WHERE id = 11;
```

the first statement already collides with B holding `position=1`. Reversing the UPDATE order does not help either: when changing B from 1 to 0, A is holding 0.

### 7.1. Using a vacant temporary position

If the business model manages position via a regular field, a **three-phase** update can run within the same transaction:

```sql
-- Assuming position=2 is currently unused on board 1.
UPDATE board_tasks SET position = 2 WHERE id = 10;
UPDATE board_tasks SET position = 0 WHERE id = 11;
UPDATE board_tasks SET position = 1 WHERE id = 10;
```

Each statement keeps the unique constraint satisfied. If the application uses managed entities and needs phased execution, it can set the temporary position, call `flush()`, and then update subsequent positions in a clearly controlled flow.

**Do not choose `-1` as a temporary position** when the table has `CHECK(position >= 0)`. If using `MAX(position)+1`, account for concurrency and the possibility of another transaction picking the same temporary position; use appropriate transactions/locking.

### 7.2. `@OrderColumn` can run into the same problem

With:

```java
@OneToMany(mappedBy = "board")
@OrderColumn(name = "position")
private List<BoardTask> tasks = new ArrayList<>();
```

Hibernate manages the position column per list semantics. When swapping/inserting/removing elements, it may need to update multiple positions. If the schema enforces an immediate unique constraint on `(board_id, position)`, the **intermediate sequence of UPDATEs** can violate the constraint even though the final list is valid.

In practice, `@OrderColumn` positions may live on the child table or a join table depending on mapping. With `mappedBy` and an owning FK, check exactly how Hibernate 6.x handles list indexes for that mapping rather than adding the annotation and assuming all position updates behave alike.

### 7.3. Strategies for reordering

| Approach | Idea | Trade-off |
|---|---|---|
| Temporary position and phased flush | Avoids duplicates at each statement | Extra SQL/flushes; requires concurrency coordination |
| Deferrable unique constraint | Allows intermediate changes; checks later | DB-specific; needs migration and transaction setup |
| Gapped sort keys | Moves items by changing keys on fewer rows | Must handle gap exhaustion/renumbering/concurrency |
| Delete and re-insert link rows | Rebuilds order on join table | Can cost SQL; avoid breaking FKs/identities |
| Change relationship model | Make ordering explicit domain data | Changes domain/schema/API |

A solution that works well for a 10-item list may not scale when a board has 100,000 tasks reordered constantly.

## 8. Deferrable constraints: the database can defer checks, but not by default

Normally, many constraints such as UNIQUE and FOREIGN KEY are checked at statement execution time per database rules. Some DBMSs support **deferrable constraints**: constraint checking is postponed to a later point, such as transaction end.

PostgreSQL example with a unique constraint:

```sql
CREATE TABLE board_tasks (
    id BIGINT PRIMARY KEY,
    board_id BIGINT NOT NULL,
    position INTEGER NOT NULL,
    CONSTRAINT uq_board_position
        UNIQUE (board_id, position)
        DEFERRABLE INITIALLY IMMEDIATE
);
```

Inside a transaction:

```sql
BEGIN;
SET CONSTRAINTS uq_board_position DEFERRED;

UPDATE board_tasks SET position = 1 WHERE id = 10;
UPDATE board_tasks SET position = 0 WHERE id = 11;

COMMIT;
```

If at the final check time each `(board_id, position)` is unique, the database can accept intermediate states that immediate constraints would reject.

**Things not to confuse:**

- `DEFERRABLE` is a **capability of the database constraint**, not a built-in feature of every JPA annotation.
- Not every constraint or every database supports deferral. On PostgreSQL, `NOT NULL` and `CHECK` are not deferred like a deferrable UNIQUE/FK constraint.
- Creating deferrable constraints usually requires **explicit SQL migrations**; `@Column(unique = true)` or `@UniqueConstraint` does not guarantee generating that syntax.
- If the transaction ends with violating data, **commit still fails**.
- Deferred constraints can affect locking, contention, and eligibility as targets for other database features; consult DB documentation.

### Is deferrable needed in every application?

No. In ordinary CRUD models, structuring operations in valid phases, using standard parent–child mappings, and designing keys properly are usually enough. Deferrable constraints should be an **intentional schema decision** for cases requiring intermediate violating states, tested on the production database.

## 9. NOT NULL and CHECK: UPDATE order can also cause errors

### 9.1. Reassigning a mandatory relationship to another entity

Suppose `invoice.customer_id NOT NULL`. The application should not "clear old customer first, then assign new customer" across two flushes:

```java
invoice.setCustomer(null);
session.flush(); // Can fail NOT NULL.
invoice.setCustomer(newCustomer);
```

If the intended result is simply **changing the reference**, assign the valid target entity directly:

```java
invoice.setCustomer(newCustomer);
// Flush afterward while invoice.customer is non-null.
```

If setting `null` and reassigning **before a flush**, Hibernate may write only the final state. Yet if a query triggers auto-flush in between or the application flushes explicitly, the intermediate state will be rejected by the database.

### 9.2. CHECK constraints and multi-step operations

Suppose a wallet table:

```sql
balance NUMERIC(14,2) NOT NULL
    CHECK (balance >= 0)
```

A transaction plans to credit and debit across multiple operations. If an intermediate UPDATE makes `balance` negative, the database will reject it immediately at the immediate constraint, even though the app expected a later step to replenish it.

Likewise, if `CHECK (end_time > start_time)`, updating `start_time` and `end_time` across separate flushes can produce a transient violation. It is better to update related values to a **valid state before flush**, or use a single appropriate atomic SQL statement when needed.

**Do not treat Hibernate as a tool that defers every constraint until the final state.** The ORM does not replace designing update steps that remain valid at the database.

## 10. Impact of cascade, orphanRemoval, and collection operations

A single Java call can generate **multiple SQL actions** in `ActionQueue`:

```java
Order order = session.find(Order.class, orderId);
order.removeLine(line);
order.addLine(newLine);
```

Depending on mapping, Hibernate may need to:

- Delete orphaned child entities.
- INSERT new child entities.
- UPDATE foreign keys.
- DELETE/INSERT collection-table or join-table rows.
- Adjust `@OrderColumn` if the list is indexed.

### Orphan removal differs from manual entity deletion

With:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

removing a child from the collection can register an **orphan removal** operation, which has a distinct scheduling slot in `ActionQueue`. It does not necessarily follow the same SQL schedule as:

```java
session.remove(line);
```

When replacing a child carrying an owner-scoped unique value, "removing to orphan" vs. "manually removing the entity" can lead to different SQL schedules. Do not rely on this unguaranteed difference as a substitute for proper constraint design.

### `@ManyToMany` and join tables

Suppose `students` and `courses` use table `student_courses`. Deleting a `Student` while link rows still exist requires handling join-table records before the database permits deleting the student, unless the FK specifies database-level cascade.

Operations:

```java
student.getCourses().clear();
session.remove(student);
```

can generate collection DELETE and entity DELETE. However, if using a **native SQL DELETE student** outside the ORM, do not assume Hibernate automatically deletes join rows. Clarify ownership/cascade/schema accordingly.

### Bag collections and multi-row DELETE/INSERT

A collection without a stable per-row key can cause Hibernate to delete and rebuild the entire set when modifying a single element. When that table has unique constraints or complex foreign keys, the SQL count and DELETE/INSERT order can heavily affect both validity and performance.

If an element needs independent updates and has a business identity, consider a **child entity with its own ID** instead of forcing all changes into a value collection/bag.

## 11. Does Hibernate guarantee SQL respects FK dependency order?

With standard entity mappings and accurate cascades, Hibernate has rich metadata to order actions by dependency. For instance:

- Parent entities are INSERTed before children requiring a foreign key to the parent.
- When deleting a properly cascaded aggregate, referencing rows can be deleted before deleting the parent.
- Collection tables/join tables are handled per mapping.

However, do not interpret this as **"Hibernate can automatically find a valid order for every constraint in the schema"**:

1. The ORM only fully understands **mapped** relationships; triggers, special constraints, or external SQL may not be modeled.
2. **UNIQUE** on a natural key does not tell Hibernate "DELETE old row before INSERTing new row using that key".
3. **Mandatory FK cycles** may have no valid statement order at all.
4. **Native SQL** and **bulk mutations** do not share per-managed-entity lifecycle/cascades.
5. **Constraints managed outside Hibernate** may differ from annotation metadata.
6. Statement order is also influenced by `IDENTITY` generation, batching, and flush mode.

When hitting a constraint error, do not just swap Java statement positions hoping `ActionQueue` swaps the SQL accordingly. Find **which statement is violating which constraint given the database state at that exact moment**.

## 12. order_inserts, order_updates, and JDBC batching are not business scheduling tools

Hibernate supports settings to optimize SQL ordering for batching:

```properties
hibernate.jdbc.batch_size=30
hibernate.order_inserts=true
hibernate.order_updates=true
```

### Typical effects

- `hibernate.jdbc.batch_size`: lets Hibernate group compatible statements into JDBC batches.
- `hibernate.order_inserts`: orders eligible INSERTs to maximize batching opportunities.
- `hibernate.order_updates`: orders UPDATEs by entity type/primary key to improve batching and in some workloads reduce deadlock risk.

However:

- These settings **do not guarantee `DELETE` runs before `INSERT`** on the same natural key.
- They **do not invent FK values**, nor alter nullability or unique constraints.
- Batching does not let the database bypass constraints for individual statements/transactions.
- Not all operations are batchable; `IDENTITY` often has restrictions because IDs must come from INSERT.
- Actual batch ordering and sizes depend on mapping, driver, and Hibernate version.

### Example: performance tuning does not fix correctness

The application executes:

```java
session.remove(existingProduct);
session.persist(replacementWithSameSku);
```

If flush plans INSERT before DELETE, enabling `order_inserts=true` can reorder among INSERTs, yet **is not a mechanism guaranteeing DELETE of the old natural key happens first**. This is a business/constraint problem, not merely a batch optimization problem.

## 13. Auto-flush can expose intermediate states

Applications do not flush only when calling `session.flush()`. With `FlushMode.AUTO`, Hibernate can auto-flush before queries that need pending synchronized data.

Example:

```java
Invoice invoice = session.find(Invoice.class, invoiceId);
invoice.setCustomer(null); // Temporarily violates NOT NULL.

// A related query may cause Hibernate to auto-flush:
long count = session.createQuery(
    "select count(i) from Invoice i",
    Long.class
).getSingleResult();

invoice.setCustomer(newCustomer);
```

If the query triggers a flush before code assigns `newCustomer`, Hibernate may send an UPDATE with `customer_id = NULL` and the database will reject it.

### Better design practices

- Keep entities **valid at points where flush may occur**.
- Change from old reference to new reference via **a single valid assignment** when possible.
- Do not defer setting required attributes while interleaving queries in between.
- Understand which repository calls, JPQL, and native queries can influence flush timing within a transaction.
- When multiple steps creating intermediate states are unavoidable, use explicit transactions and SQL phases, ensuring compatible constraints.

**Do not switch the entire application to `FlushMode.MANUAL` just to avoid constraint errors.** Forgetting to flush can silently drop updates, and invalid business states remain unresolved.

## 14. Constraint errors can surface at flush or commit

Suppose:

```java
session.persist(new CatalogItem("BOOK-001", "Sản phẩm trùng"));
System.out.println("Sau persist");

tx.commit();
```

The console may print `"Sau persist"` and only then fail at commit, because the INSERT was deferred until the pre-commit flush. That does not mean `persist()` had already saved successfully.

With `IDENTITY` generation or auto-flush, errors can appear earlier right inside `persist()` or a pre-commit query. Do not design exception handling around a single fixed point.

### Example transaction error-handling pattern

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        doBusinessWork(session);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

After a JDBC/constraint error causes a transaction failure, you must usually roll back and close the Session rather than continuing to use the same Persistence Context as if queued actions, snapshots, and state were safely restored.

### Common exceptions

| Error type | Possible origin | Investigation direction |
|---|---|---|
| Hibernate SQL-layer `ConstraintViolationException` | DB rejected UNIQUE/FK/CHECK/NOT NULL | Check SQL statement, constraint name, SQLState/vendor code |
| `PropertyValueException` | Invalid null value or transient association per mapping | Check optional/nullable and owning side of relationship |
| `TransientPropertyValueException` | Association references unsaved transient entity | Check cascades, persist order, and FK |
| Spring `DataIntegrityViolationException` | Translated exception from persistence layer | Inspect root cause from Hibernate/JDBC |
| Optimistic locking exception | Version or UPDATE row count mismatch | Check `@Version` and concurrent write flows |

**Note:** `jakarta.validation.ConstraintViolationException` from Bean Validation is a different class from `org.hibernate.exception.ConstraintViolationException` caused by JDBC constraints. Do not conclude from the short name alone; check the package and root cause.

## 15. SQL order in concurrent systems and deadlock risk

Even when every individual statement is valid, **two transactions locking rows in opposite orders** can cause deadlocks.

Example:

```text
Transaction T1:
  UPDATE account A
  UPDATE account B

Transaction T2:
  UPDATE account B
  UPDATE account A

T1 holds lock A, waits for B.
T2 holds lock B, waits for A.
=> Database picks one transaction as deadlock victim.
```

Hibernate `hibernate.order_updates=true` can help **some workloads** update entities in a more consistent ID order, yet it is not a universal cure for deadlocks:

- Databases have other row/page/index locks.
- FK checks, unique indexes, and triggers can acquire non-obvious locks.
- Native SQL/stored procedures and other services may lock in a different order.
- Two transactions can concurrently insert unique values or mutate an ordered list.

### Risk mitigation strategies

1. **Design consistent resource acquisition ordering** across business flows.
2. **Keep transactions short** and minimize non-essential work while holding locks.
3. **Proper indexes** on FKs and update/delete predicates.
4. Use optimistic locking `@Version` or pessimistic locking where business requirements dictate.
5. **Retry transactions** only for idempotent operations or with duplicate-write protection; always create a fresh transaction/Session after a deadlock.
6. Monitor deadlock/lock-wait metrics on a real database; do not deduce everything from Java order.

Deadlock differs from a unique constraint violation: one is **lock contention between transactions**, the other is a **data rule violation**. Both can be influenced by SQL order, yet require different fixes.

## 16. How to observe actual SQL order

When investigating issues, inspect **the SQL Hibernate actually emits** and the error returned by the database.

### 16.1. Logging in Spring Boot applications

Example:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE

# Enable only when observing/measuring in an appropriate environment:
hibernate.show_sql=false
hibernate.format_sql=true
```

In Spring Boot, Hibernate properties are usually passed via `spring.jpa.properties.hibernate.*`; the `hibernate.*` lines above show **Hibernate setting names**, not promising a complete copy-paste Spring Boot config. The JDBC bind logging category depends on Hibernate version (Hibernate 6 commonly uses `org.hibernate.orm.jdbc.bind`).

### 16.2. Inspect statements, not only entity methods

Log example:

```text
Application: remove(old)
Application: persist(new)
Application: flush()

Hibernate SQL: insert into catalog_items (...)
Database: ERROR duplicate key value violates unique constraint
Hibernate SQL: delete from catalog_items ...  -- not yet emitted
```

Here the cause is not that `remove()` wasn't called, but that **the constraint was checked when INSERT ran before DELETE**.

### 16.3. Using schema inspection

Verify actual constraints:

- Which tables have FKs referencing the deleted table?
- Do FKs have `ON DELETE CASCADE` or `ON DELETE SET NULL`?
- Is the unique constraint on a single column or composite columns?
- Is the constraint deferrable; during the transaction is it immediate or deferred?
- Do columns have `NOT NULL`/`CHECK`?
- Do triggers cause additional mutations?
- Do primary keys/sequences match Hibernate generators?

**Annotations only express mapping.** If Flyway/Liquibase or a DBA manages the schema, the existing database structure determines which statements are accepted.

### 16.4. Logs do not replace transaction analysis

A SQL UPDATE visible in logs **does not mean it committed**. After a constraint error, Hibernate can roll back the transaction and the database retains none of the earlier SQL.

Bind parameter logs can expose sensitive data. Enable temporarily only in controlled test environments.

## 17. Troubleshooting workflow when transactions fail due to SQL order

If encountering a `UNIQUE`, `FOREIGN KEY`, or `NOT NULL` error at `flush()` or `commit()`, investigate in order:

**Step 1 — Identify the rejected statement.** Do not only look at the Java line throwing the exception; the fault may come from an earlier queued action.

**Step 2 — Read the exact constraint name.** Identify the table, column(s), and rule violated in the database.

**Step 3 — Determine database state right before the statement.** Does an old row using the unique key still exist? Does a child still point to the parent? Does a temporary value violate CHECK?

**Step 4 — List operations pending flush.** Which entity INSERTs, UPDATEs, DELETEs, or collection changes were emitted in the same batch?

**Step 5 — Separate mapping issues from ordering issues.** For example, a null child FK is an owning-side setup bug, not just an ordering bug; a natural-key unique clash during replacement is usually an ordering or identity-design issue.

**Step 6 — Pick a domain/schema-level fix.** Update the existing entity, split into two flush phases, adjust the relationship model, add sort keys, use deferrable constraints if appropriate, or restructure the transaction.

**Step 7 — Check concurrency impact.** A fix working inside one Session is not automatically safe when two transactions update the same natural key, position index, or list concurrently.

**Step 8 — Enforce rollback and retry scope.** When a constraint fails, roll back/close the Session properly; do not retry half a workflow with a broken Persistence Context.

### Proper mental model

```text
Is the Java intent valid?
        ↓
Does the mapping accurately reflect relationships and FK ownership?
        ↓
In what order might ActionQueue emit SQL?
        ↓
When each statement runs, which constraints are checked?
        ↓
Do we need to adjust flush sequence or redesign?
        ↓
Does the transaction remain consistent under concurrency?
```

## 18. Practice 1: replacing a product while keeping the same SKU

Given table `catalog_items` with `UNIQUE (sku)` and row:

```text
id=10, sku="COURSE-JAVA", display_name="Java cơ bản"
```

Requirement: replace with a new row having the same SKU:

```java
CatalogItem old = session.find(CatalogItem.class, 10L);
session.remove(old);

CatalogItem replacement =
    new CatalogItem("COURSE-JAVA", "Java nâng cao");
session.persist(replacement);
```

**Questions:**

1. Why does Java order `remove` then `persist` not guarantee `DELETE` runs before `INSERT`?
2. When can the `UNIQUE (sku)` constraint reject the operation?
3. If you genuinely want to delete and recreate in one transaction, where is a reasonable `flush()` point?
4. If an `enrollments` table references `catalog_items.id=10`, why might deleting the old record hit an additional FK error?
5. If the product is actually the same business entity, why could `UPDATE display_name` be a better choice?

**Solution direction:** decide identity clearly; if genuinely deleting and recreating, handle FKs and flush DELETE before persisting replacement; ensure rollback and concurrency safety. Do not merely swap Java statement order.

## 19. Practice 2: swapping two positions with UNIQUE

Table:

```sql
CREATE TABLE cards (
    id BIGINT PRIMARY KEY,
    board_id BIGINT NOT NULL,
    sort_position INTEGER NOT NULL CHECK (sort_position >= 0),
    CONSTRAINT uq_card_position UNIQUE (board_id, sort_position)
);
```

Data:

```text
Card 100: board=8, sort_position=0
Card 101: board=8, sort_position=1
```

Requirement: swap within one transaction. One solution using temporary value `2`:

```sql
BEGIN;
UPDATE cards SET sort_position=2 WHERE id=100;
UPDATE cards SET sort_position=0 WHERE id=101;
UPDATE cards SET sort_position=1 WHERE id=100;
COMMIT;
```

Self-analysis:

- Why must `2` not already exist on the same board?
- Is board locking or version control needed if two users reorder concurrently?
- To use `DEFERRABLE UNIQUE`, how must the constraint and transaction be modified?
- With ORM-managed `@OrderColumn`, why does manually altering the position column via SQL require re-synchronizing the Persistence Context?

### Practice 3: parent–child and NOT NULL

Given `OrderLine.order_id NOT NULL REFERENCES orders(id)`. Create a new order with two lines, then delete the order in another transaction. Determine:

1. Which entity owns the FK?
2. Are cascade PERSIST and cascade REMOVE genuinely appropriate for the business relationship?
3. Must children or parent be handled first when deleting?
4. How does `ON DELETE CASCADE` differ from `CascadeType.REMOVE`?
5. What changes if deleting via native SQL/bulk HQL instead of `session.remove(order)`?

**Practice takeaway:** constraints do not merely "check final data"; they shape valid SQL steps throughout the transaction.

## 20. Common misconceptions

### "Calling remove before persist means DELETE runs before INSERT"

Not guaranteed. Hibernate organizes SQL with `ActionQueue` and can execute entity INSERT before entity DELETE within the same flush.

### "Enabling JDBC batching skips transient UNIQUE checks"

No. Batching is a JDBC communication optimization; constraints are still checked by the database.

### "Just adding CascadeType.ALL fixes FK errors"

No. Cascades propagate persist/remove operations, yet FK ownership must still be right and there is no automatic cure for dependency cycles. `ALL` can also delete shared entities unintentionally.

### "`flush()` is commit so you cannot flush in multiple phases"

False. You can flush multiple times within a single transaction; all changes can still roll back. However, multiple flushes add cost and require understanding managed entity state.

### "`@Column(unique=true)` guarantees the database already has the constraint"

Only when the schema was actually generated/synced that way. If migrations manage the schema, verify the real unique constraint.

### "Hibernate knows all constraints so it will sort everything correctly"

No. Hibernate knows mapping metadata, while the database may have triggers, complex uniques, out-of-ORM constraints, or relationships written via native SQL.

### "Changing Java UPDATE order is enough to swap unique values"

Not always true. When two values are both occupied, updating A or B first either way can hit the unique constraint. A valid temporary state or appropriate deferral is needed.

### "`NOT NULL` is only checked at commit"

No. In common databases, `NOT NULL` is checked when the statement takes effect; do not rely on temporary `null` values fixed by a later statement.

### "The bug is on the `persist()` line"

The exception may appear at flush/commit because Hibernate delays SQL. Read the rejected SQL and root cause.

### "Adding flushes everywhere is the best fix"

No. Explicit flush is useful for establishing intentional SQL boundaries, yet overusing it loses batching and can expose invalid intermediate constraint states sooner.

## 21. Design principles to remember

1. **Dirty checking and write-behind decouple Java operations from SQL execution timing.** Method call order is not a statement-order contract.
2. **`ActionQueue` organizes INSERT, UPDATE, collection changes, and DELETE by its own rules** to manage dependencies and batching, not merely by setter order.
3. **The database checks constraints against the state produced by each statement** per immediate/deferred constraint rules, not only against the ideal end-of-transaction state.
4. **UNIQUE + row replacement:** INSERT before DELETE can create key collisions. Consider updating the same entity or flushing DELETE in a separate phase if replacement is truly required.
5. **FOREIGN KEY + NOT NULL:** parent–child must have proper ownership and cascades; deleting a parent while children reference it can be rejected.
6. **UNIQUE on list positions:** reordering can violate constraints mid-way. Temporary positions, deferrable uniques, or sparse sort keys must be chosen deliberately.
7. **`flush()` is not commit** and can create SQL boundaries within a transaction, yet cannot replace valid data design.
8. **Batching optimizations differ from constraint resolution.** `order_inserts` and `order_updates` are not tools to force arbitrary business orderings.
9. **Concurrency can introduce deadlocks or unique conflicts.** A SQL sequence valid in one transaction is not automatically safe under concurrent execution.
10. **Inspect actual SQL logs and real schema when debugging.** Identify the constraint, offending statement, intermediate state, and ORM/bulk/native path before changing the model or flush schedule.

When a Hibernate transaction fails even though the Java code looks logical, ask yourself: **"Which constraint is the database checking at the exact moment this statement executes, and in what order did Hibernate schedule the mutations?"** Answering those two questions distinguishes mapping bugs, identity-design bugs, flush-ordering bugs, and concurrency conflicts.

### Official references

- [Hibernate ORM User Guide — Flushing](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#flushing)
- [Hibernate ORM User Guide — Flush operation order](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#flushing-order)
- [Hibernate ORM User Guide — JDBC batching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#batch)
- [Hibernate ORM User Guide — Associations](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#associations)
- [Hibernate ORM User Guide — Cascading](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#pc-cascade)
- [Hibernate ORM Javadocs — ActionQueue](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/engine/spi/ActionQueue.html)
- [PostgreSQL Documentation — SET CONSTRAINTS](https://www.postgresql.org/docs/current/sql-set-constraints.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
