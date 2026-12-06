# Action Queue and the Order of Insert, Update, and Delete

In Hibernate ORM, when calling `persist()`, modifying a managed entity, altering a collection, or calling `remove()`, **the order of Java calls is not necessarily the order of SQL statements** received by the database. Hibernate manages persistence context changes through *transactional write-behind*, detects dirty data (*dirty checking*), plans the actions to execute, and synchronizes them at **flush**.

The core component is **`ActionQueue`**: the queue/planning layer containing operations such as entity inserts, entity updates, entity deletes, orphan handling, and collection synchronization. At flush time, Hibernate executes actions according to the **execution rules of the ORM version**, not merely in the order `persist()`, setters, and `remove()` appear in code.

This has very practical consequences:

- Calling `remove(old)` first and then `persist(new)` **can still result in SQL `INSERT` before `DELETE`**.
- A transaction intended to "delete the old record to free a `UNIQUE` value, then insert a new record" can still violate a unique constraint.
- Foreign key relationships affect parent/child insert order and child/parent delete order.
- Collection changes are planned separately from entity attribute updates.
- JDBC batching can reorder operations within the same group for performance, without allowing database constraints to be bypassed.

This lesson presents **Dirty Checking and Flush → ActionQueue → DML order → FK/UNIQUE constraints → how to observe and handle them**. Examples use modern Jakarta Persistence and Hibernate; specific details on action groups and ordering are referenced against the **Hibernate ORM 7.4 User Guide**. Do not treat them as a portable contract across every JPA provider or arbitrary future Hibernate versions.

## 1. From Java operations to SQL: not a single step

A Java application typically writes:

```java
em.persist(newCustomer);

Customer existing = em.find(Customer.class, customerId);
existing.rename("Tên mới");

em.remove(oldCustomer);
```

Beginners may immediately picture three SQL statements in that exact order:

```sql
INSERT ...;
UPDATE ...;
DELETE ...;
```

Yet with a stateful entity ORM, we must separate the stages:

```text
Java application
  │
  ├─ persist(entity)            ─→ register INSERT / cascade
  ├─ modify managed attributes  ─→ change Java state
  ├─ modify Set/List/Map        ─→ collection modified
  └─ remove(entity)             ─→ transition entity to removed state
                                  │
                                  ▼
                     Persistence Context (L1)
                        managed entities
                        snapshots / dirty state
                        persistent collections
                                  │
                           flush triggered
                                  │
                                  ▼
                      Dirty checking + cascades
                        detect changes
                                  │
                                  ▼
                        Hibernate ActionQueue
                     order actions to execute
                                  │
                                  ▼
                      JDBC INSERT / UPDATE / DELETE
                                  │
                                  ▼
                         Database constraints
                              PK, FK, UNIQUE
                                  │
                                  ▼
                         Commit or rollback
```

**Not every operation waits until flush.** For instance, entities using `GenerationType.IDENTITY` usually need to execute `INSERT` early to obtain the database-generated ID. However, that is an exception tied to the key generation strategy, and does not invalidate the general principle that Hibernate plans and synchronizes DML.

### 1.1. Concepts that must not be mixed up

| Concept | Role | Not synonymous with |
| --- | --- | --- |
| `persist()` | Moves new entity into persistent/managed state and registers corresponding operation | Always `INSERT`ed immediately |
| Setter on managed entity | Changes Java object state | SQL `UPDATE` already ran |
| `remove()` | Marks entity for deletion in context | SQL `DELETE` ran immediately |
| Dirty checking | Identifies which managed state differs from loaded/synchronized state | SQL per setter |
| `ActionQueue` | Holds/plans pending DML actions | A FIFO queue mirroring Java order |
| `flush()` | Synchronizes persistence context changes with database | Transaction `commit()` |
| `commit()` | Completes transaction; usually requires prior flush | Merely calling `flush()` |
| JDBC batching | Groups eligible statements to reduce round trips | HQL bulk update/delete |

## 2. Why does Hibernate need an action queue?

If Hibernate sent SQL the instant a programmer changed a field, the application could:

- Emit an `UPDATE` per setter even when editing multiple fields of the same entity.
- Lose opportunities to batch similar `INSERT`s together.
- Struggle to order operations that must respect parent/child relationships and FKs.
- Waste many round trips when the transaction only needs to save the final state.
- Fail to efficiently manage orphan deletions or join-table updates.

Write-behind allows Hibernate to **consolidate the state of a unit of work**:

```java
Customer c = em.find(Customer.class, 10L);

c.rename("Alice A");
c.rename("Alice B");
c.rename("Alice Final");
```

Without an intermediate flush, Hibernate usually only needs to synchronize the final state:

```sql
UPDATE customers
SET display_name = 'Alice Final'
WHERE id = 10;
```

Not three UPDATEs, one per setter. **The actual number of SQL statements** also depends on mapping, dirty checking strategy, lifecycle callbacks, versioning, and whether flush occurred between edits.

### 2.1. Operations create actions at different times

- `persist()` typically registers the corresponding insert action immediately during event and cascade processing.
- `remove()` typically registers the corresponding deletion action per lifecycle.
- For an already-existing managed entity, merely calling a setter **does not necessarily create an `EntityUpdateAction` immediately**. Hibernate usually detects dirty attributes during flush, then schedules an `EntityUpdateAction` if an UPDATE is actually needed.
- Persistent collections have separate snapshots/tracking; adding/removing elements can turn into collection actions at flush.
- Orphan removal and cascades generate dependent actions, even if the application only called one method on the aggregate root.

Therefore, understanding `ActionQueue` does not mean imagining "each Java method immediately pushes a SQL statement onto a FIFO queue".

## 3. Dirty checking decides when an UPDATE is needed

Suppose the entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Customer() {
    }

    public Customer(Long id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void rename(String name) {
        this.displayName = java.util.Objects.requireNonNull(name);
    }
}
```

Inside a transaction:

```java
Customer customer = em.find(Customer.class, 10L);
customer.rename("Tên mới");

// em.merge(customer) was not called.
// customer is already managed, so Hibernate tracks its state.
em.flush();
```

At flush, Hibernate can compare current state with loaded state or use the configured dirty-tracking mechanism. If dirty is detected, the ORM schedules `EntityUpdateAction` and sends the appropriate UPDATE.

Case:

```java
customer.rename(customer.getDisplayName());
```

usually **needs no UPDATE** because the value is unchanged. Still, the outcome depends on data type, custom types, converters, and how dirty tracking is configured.

**Do not infer every setter creates an UPDATE.** Nor infer that calling `flush()` guarantees an UPDATE: if no state is dirty, there may be no SQL DML.

### 3.1. Managed vs. detached differ

```java
Customer customer = em.find(Customer.class, 10L);
em.detach(customer);

customer.rename("Đã tách khỏi context");

em.flush(); // Does not dirty-check this detached object.
```

A detached object is not synchronized simply because you edited it. `ActionQueue` is not "a queue of every Java object ever read"; it is bound to the **persistence context and lifecycle**.

To bring detached changes into a context, use `merge()` with proper semantics or load a fresh managed entity and apply the modified fields.

## 4. When does flush happen?

Common points that can trigger a flush:

1. **Calling `em.flush()`/`session.flush()` directly** in an active transaction.
2. **Before transaction commit** when flush mode allows automatic synchronization.
3. **Before a JPQL/HQL query affected by pending changes** in `AUTO` flush mode.
4. **Before a native query**, depending on bootstrap, registered synchronization spaces, and flush mode.
5. Certain other ORM operations requiring immediate SQL, especially fetching generated IDs.

Example:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Customer customer = new Customer(100L, "Alice");
    em.persist(customer);

    // INSERT may be waiting in the queue.
    em.flush(); // Requests synchronization of pending changes.

    tx.commit(); // Ends the transaction.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

The example uses an assigned ID (`100L`) to focus on flush rather than when Hibernate fetches a generated identifier.

### 4.1. Flush is not commit

```text
Transaction BEGIN
  ├─ persist()/update()/remove()
  ├─ flush()       → sends SQL DML
  ├─ other operations
  └─ ROLLBACK      → database undoes transaction DML
```

After `flush()`, data may have been written into the database transaction but **is not yet committed**. What other transactions see depends on isolation level.

### 4.2. Flush mode can change synchronization timing

| Mode | Typical meaning |
| --- | --- |
| JPA `AUTO` | Synchronizes before commit and before queries when needed to guarantee query results |
| JPA `COMMIT` | Usually waits until commit; visibility of pending changes to pre-commit queries is not guaranteed by JPA like `AUTO` |
| Hibernate `ALWAYS` | Requests flush before every query |
| Hibernate `MANUAL` | Only explicit `flush()` synchronizes under this mode |

`MANUAL` is a Hibernate extension, not a value name in JPA's `FlushModeType` enum. Do not pick `MANUAL` just to temporarily mask DML ordering bugs; unflushed data may fail to save as expected.

## 5. ActionQueue is not a FIFO in Java statement order

Consider:

```java
Customer old = em.find(Customer.class, 10L);

em.remove(old);                            // Java calls REMOVE first.
em.persist(new Customer(20L, "Bob"));      // Java calls PERSIST second.

em.flush();
```

Intuition usually suggests:

```text
DELETE Customer#10
INSERT Customer#20
```

Yet with typical Hibernate 7.4 action planning, the resulting SQL can be:

```sql
INSERT INTO customers (id, display_name)
VALUES (20, 'Bob');

DELETE FROM customers
WHERE id = 10;
```

**INSERT executes before normal entity DELETE**, even though `remove()` was called before `persist()`.

The official Hibernate ORM User Guide has an example with the same idea: removing a `Person` entity and then persisting a new `Person`, yet SQL INSERT appears before SQL DELETE.

The reason is not that Hibernate "forgot" `remove()`, but that **`ActionQueue` organizes action groups according to flush rules**, factoring in collections, FKs, and performance.

### 5.1. Do not infer order from `persist()` and `remove()` logs

```java
log.info("remove old");
em.remove(old);

log.info("persist new");
em.persist(newOne);
```

These two application logs only prove **API call order**. To know actual DML order, inspect SQL logs or a statement inspector at flush; you cannot read Java source and conclude with certainty.

## 6. ActionQueue execution order per Hibernate ORM 7.4

The Hibernate ORM 7.4 User Guide, section **Flush operation order**, describes the action order as follows:

| Order | Action type in Hibernate | Primary meaning |
| ---: | --- | --- |
| 1 | `OrphanRemovalAction` | Deletes orphaned child entities in applicable orphan-removal cases |
| 2 | `EntityInsertAction` or `EntityIdentityInsertAction` | Inserts new entities |
| 3 | `EntityUpdateAction` | Updates dirty managed entities |
| 4 | `QueuedOperationCollectionAction` | Executes operations queued on persistent collections per applicable semantics |
| 5 | `CollectionRemoveAction` | Deletes rows belonging to a collection/association being cleared |
| 6 | `CollectionUpdateAction` | Synchronizes changes inside collections |
| 7 | `CollectionRecreateAction` | Recreates or writes rows belonging to collections |
| 8 | `EntityDeleteAction` | Deletes ordinary entities |

A mnemonic:

```text
FLUSH
  │
  ├─ 1. Orphan-removal actions
  ├─ 2. Entity INSERT actions
  ├─ 3. Entity UPDATE actions
  ├─ 4. Queued collection operations
  ├─ 5. Collection REMOVE
  ├─ 6. Collection UPDATE
  ├─ 7. Collection RECREATE
  └─ 8. Ordinary entity DELETE actions
```

**Version note:** This diagram reflects the execution queue documented in **Hibernate ORM 7.4**. Hibernate 5.x had differences in its action list (for example, older versions did not list `QueuedOperationCollectionAction` the same way); newer releases or future implementations may change planning. Do not treat this list as a fixed order mandated by the Jakarta Persistence specification.

### 6.1. `OrphanRemovalAction` coming first does not mean every DELETE is early

`OrphanRemovalAction` is a distinct action type arising in cases eligible for `orphanRemoval = true`.

By contrast:

```java
em.remove(customer);
```

usually creates an **entity deletion action**, belonging to `EntityDeleteAction` near the end. Therefore "DELETE is always last" is also **not strictly accurate**: orphan removal can happen before inserts, and SQL from collection actions can use DELETE.

You must ask: **is this deleting an ordinary entity, deleting an orphan, or deleting a join/collection row?**

### 6.2. Group order does not tell row-by-row order within a group

Even knowing the INSERT group runs before UPDATE, we still cannot predict:

```text
INSERT Parent A?
INSERT Child B?
INSERT Parent C?
```

Order within a group can be affected by FK dependencies, cascades, ID generation, batching, and ordering settings. Across related tables, Hibernate must try to produce an order satisfying constraints it manages; it does not mean all SQL will match the order of `persist` calls.

### 6.3. Collection actions are not a single SQL statement

One `CollectionUpdateAction` or `CollectionRemoveAction` at the ORM level can lead to multiple SQL statements, such as deleting join-table rows, re-inserting remaining rows, or updating order indexes. Details depend on `Set`, `List`, bag, `@OrderColumn`, bidirectional relationships, and owning mapping.

Do not count each action as equivalent to exactly one SQL line.

## 7. Three key entity action types

### 7.1. `EntityInsertAction`

`persist(newEntity)` can create an entity insertion action:

```java
Customer c = new Customer(101L, "Alice");
em.persist(c);
```

When executed:

```sql
INSERT INTO customers(id, display_name) VALUES (101, 'Alice');
```

With `IDENTITY`-generated IDs, Hibernate can use `EntityIdentityInsertAction` and run INSERT earlier to get the ID. Hence, in DML ordering examples, avoid confusing **key generation timing** with **flush ordering**.

### 7.2. `EntityUpdateAction`

A modified managed entity:

```java
Customer c = em.find(Customer.class, 101L);
c.rename("Alice Updated");
```

At flush, dirty checking can create an update action:

```sql
UPDATE customers
SET display_name = 'Alice Updated'
WHERE id = 101;
```

If the entity has `@Version`, the SQL can also include a version predicate and increment. If the entity is marked Hibernate `@Immutable`, scalar changes can be ignored instead of creating an update action.

### 7.3. `EntityDeleteAction`

```java
Customer c = em.find(Customer.class, 101L);
em.remove(c);
```

Hibernate marks it removed and schedules a deletion action. Ordinary entity deletion runs **after insert/update/collection groups** in the Hibernate 7.4 diagram, barring special cases and early-SQL behavior.

Illustrative SQL:

```sql
DELETE FROM customers WHERE id = 101;
```

Do not confuse `EntityDeleteAction` with `OrphanRemovalAction`, which appears first in the Section 6 list.

## 8. The UNIQUE problem: deleting first in Java can still fail

This is one of the most important scenarios for understanding `ActionQueue`.

Suppose the table:

```sql
CREATE TABLE user_aliases (
    id BIGINT PRIMARY KEY,
    alias VARCHAR(100) NOT NULL,
    CONSTRAINT uq_user_alias UNIQUE (alias)
);
```

Initial data:

```text
id = 1, alias = "primary"
```

Entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "user_aliases")
public class UserAlias {

    @Id
    private Long id; // Assigned ID so the example does not depend on IDENTITY.

    @Column(name = "alias", nullable = false, unique = true, length = 100)
    private String alias;

    protected UserAlias() {
    }

    public UserAlias(Long id, String alias) {
        this.id = id;
        this.alias = alias;
    }

    public Long getId() {
        return id;
    }

    public String getAlias() {
        return alias;
    }

    public void changeAlias(String alias) {
        this.alias = java.util.Objects.requireNonNull(alias);
    }
}
```

The transaction tries to replace the old record with a new record having the **same alias**:

```java
UserAlias old = em.find(UserAlias.class, 1L);

em.remove(old); // Thinking UNIQUE("primary") has been freed.

UserAlias replacement = new UserAlias(2L, "primary");
em.persist(replacement);

em.flush();
```

Typical planning in Hibernate 7.4:

```text
1. EntityInsertAction UserAlias#2
2. EntityDeleteAction UserAlias#1
```

Actual SQL may be:

```sql
INSERT INTO user_aliases(id, alias)
VALUES (2, 'primary');           -- Violates UNIQUE(alias)!

DELETE FROM user_aliases WHERE id = 1;
```

The database checks the unique constraint right at INSERT, so it **does not wait for the later DELETE** to decide. A transaction with valid intent for the final state can still fail because of an **intermediate SQL state**.

### 8.1. This is not a database bug

The database constraint is doing its job: at the moment the INSERT runs, row `(1, 'primary')` still exists. Hibernate does not promise to preserve Java statement order when executing SQL.

The same issue can arise with:

- Unique `username`/`email`.
- Article `slug`.
- Order numbers, document codes.
- Composite unique key `(parent_id, position)`.
- One-to-one relationships via a `UNIQUE` FK.
- Replacing an entity having a natural key with another entity.

### 8.2. Option 1: update the existing record when business identity has not changed

If you only want to change an alias's details without **needing to change persistent identity**, do not delete+insert:

```java
UserAlias existing = em.find(UserAlias.class, 1L);
existing.changeAlias("secondary");

em.flush();
```

This is an `UPDATE` on the existing entity. Depending on the domain, this can be the cleanest solution because it preserves FKs, audits, and ID.

**Not every "replace record" business case truly needs a new entity.** Clarify why the ID needs changing first.

### 8.3. Option 2: flush after DELETE, then persist

If business rules **mandate deleting the old record and creating a new record with a different ID**, you can split into two flush phases within the **same transaction**:

```java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    UserAlias old = em.find(UserAlias.class, 1L);
    em.remove(old);

    em.flush(); // Execute DELETE before creating replacement.

    UserAlias replacement = new UserAlias(2L, "primary");
    em.persist(replacement);

    em.flush(); // Execute INSERT in the second phase.

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

Here, there is an **explicit synchronization boundary** between DELETE and INSERT. The database checks constraints after the first DELETE, and the new INSERT no longer collides with the old alias.

Conditions:

- FKs from other tables must not block deleting the old record.
- The new ID differs from the old ID; do not attempt to delete and create a new object with the **same primary key** still sitting in the persistence context.
- The transaction must roll back if either flush fails.
- No other DB trigger/rule creates a unique conflict.
- No concurrent transaction claims the alias in a conflicting manner.

**`flush()` does not commit.** If the second-phase INSERT fails and rolls back, the first-phase DELETE is also rolled back as part of the single transaction.

### 8.4. Option 3: change the model or constraint

If the business rule is truly "one alias active at a time", you may need:

- History table and `active`/`valid_from`/`valid_to` columns.
- A unique constraint applied only to active records if the DBMS supports filtered/partial indexes.
- Moving the existing unique value to a different state before reusing it.
- Using a canonical alias table instead of creating mutually replacing entities.
- Deferrable constraints if the database supports them and transaction requirements align.

These are **schema and domain decisions**, not mere Java statement reordering tricks.

## 9. What `flush()` solves and what it does NOT solve

| Scenario | Is `flush()` between operations helpful? | Notes |
| --- | --- | --- |
| Delete old record to free UNIQUE value, then insert new record | Potentially | DELETE must execute and not be blocked by FK/triggers |
| Delete parent entity still having children with mandatory FK | Insufficient by itself | Must delete/reassign children and fix constraints properly |
| Swap positions of two rows with `UNIQUE(parent_id, position)` | May need multiple steps | Two direct swapping UPDATEs can collide |
| Ensure pending SQL was sent before a native read | Potentially | Flush does not change transaction isolation |
| Want to commit half the work and keep going | No | Flush does not commit |
| Want to "evict" entities from first-level cache | No | `clear()`/`detach()` affect context; preserve pending changes |
| Every DML ordering error across all versions | No | Depends on ActionQueue, cascades, and database constraints |

If `flush()` throws a constraint error, **do not continue using the same transaction/persistence context as if nothing happened**. Usually the transaction must roll back; the exception can leave the session inconsistent for continuing that work.

## 10. Foreign keys: inserting parent before child

Tables:

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(60) NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

Java relationship:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order", cascade = CascadeType.PERSIST)
    private List<OrderLine> lines = new ArrayList<>();

    public void addLine(OrderLine line) {
        lines.add(line);
        line.assignOrder(this);
    }

    // constructor and getters...
}

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    public void assignOrder(PurchaseOrder order) {
        this.order = order;
    }

    // sku, constructor and getters...
}
```

This is a **condensed structural mapping snippet**; compiling requires Jakarta/JDK imports, no-arg constructors, and remaining fields/methods.

Transaction pattern:

```java
PurchaseOrder order = new PurchaseOrder(10L, "PO-10");
OrderLine lineA = new OrderLine(101L, "SKU-A");
OrderLine lineB = new OrderLine(102L, "SKU-B");

order.addLine(lineA);
order.addLine(lineB);

em.persist(order); // Cascade persists the lines.
em.flush();
```

The database requires parent `purchase_orders(id=10)` to exist before writing children with `order_id=10`, unless an applicable deferrable FK is used. Hibernate can order/cascade insert actions to satisfy the dependency.

Logical SQL:

```sql
INSERT INTO purchase_orders(id, order_number)
VALUES (10, 'PO-10');

INSERT INTO order_lines(id, order_id, sku)
VALUES (101, 10, 'SKU-A');

INSERT INTO order_lines(id, order_id, sku)
VALUES (102, 10, 'SKU-B');
```

Do not infer that "every INSERT before every DELETE" automatically resolves **every dependency**. Cross-table FKs, circular relationships, and other constraints can complicate the model.

### 10.1. The owning side must have the right value

In a bidirectional relationship, `OrderLine.order` is the **owning side** of the FK. Calling only:

```java
order.getLines().add(line);
```

without setting:

```java
line.assignOrder(order);
```

can prevent Hibernate from synchronizing the FK as expected. `ActionQueue` cannot repair a Java model where the two sides of a relationship contradict each other.

Therefore a helper like `addLine()` should synchronize both the collection and the owning side.

### 10.2. Parent/child insert order cannot be inferred from an iterator

`HashSet` has no business order; `List` has Java order, yet does not force Hibernate to send SQL in `list.add()` order. Batching settings can group inserts of the same entity type. For durable display ordering, use `@OrderColumn` or a separately managed sort-order field rather than relying on INSERT statement order as business data.

## 11. Deleting a parent: collections and child deletes must be handled properly

Still with the two tables:

```text
purchase_orders(id=10)
order_lines(id=101, order_id=10)
order_lines(id=102, order_id=10)
```

Running:

```sql
DELETE FROM purchase_orders WHERE id = 10;
```

before deleting or reassigning the two lines will usually be rejected by the database due to the FK.

In the ORM, cascade removal can be configured on the aggregate root:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.REMOVE},
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Then:

```java
PurchaseOrder order = em.find(PurchaseOrder.class, 10L);
em.remove(order);
```

Hibernate must handle deleting dependent rows, collection relationships, and the parent per mapping and constraints. Multiple corresponding actions can be scheduled; the parent's entity delete runs after required dependent actions to avoid FK violations.

Logically equivalent SQL may be:

```sql
DELETE FROM order_lines WHERE id = 101;
DELETE FROM order_lines WHERE id = 102;
DELETE FROM purchase_orders WHERE id = 10;
```

Do not assert **exactly three statements** will appear: batching, `@OnDelete`, database cascades, and collection semantics can alter the SQL.

### 11.1. Do not confuse ORM cascade with `ON DELETE CASCADE`

- `CascadeType.REMOVE`: Hibernate propagates the remove operation to related entities per mapping.
- `orphanRemoval = true`: deletes children removed from the owning relationship.
- `@OnDelete(action = OnDeleteAction.CASCADE)`: Hibernate-specific mapping requesting/leveraging database-level cascade under appropriate conditions.
- SQL `ON DELETE CASCADE`: the database itself deletes child rows when the parent is deleted.

They can interact, yet **are not equivalent**. If deleting the parent via native SQL or bulk JPQL, ORM cascade behavior may not run like `em.remove(parent)`; DB FKs are still checked.

## 12. Orphan removal: DELETE can appear before INSERT

Consider a one-to-one or one-to-many model with:

```java
@OneToMany(
    mappedBy = "invoice",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<InvoiceLine> lines = new ArrayList<>();
```

When removing a line from the collection:

```java
invoice.removeLine(oldLine);
```

Hibernate can create an `OrphanRemovalAction`. Per Hibernate 7.4 action ordering, this group **precedes** the entity insert group.

So distinguish:

```java
em.remove(someEntity);      // Ordinary EntityDeleteAction
invoice.removeLine(line);   // Can lead to OrphanRemovalAction
```

Both "deletions" look similar in the domain, yet follow different planning paths. They **are not interchangeable tricks** for controlling SQL order: `orphanRemoval` makes sense only when the child entity **genuinely depends on the owner's lifecycle**.

### 12.1. Do not enable orphanRemoval recklessly just to "force DELETE first"

If an entity needs to exist independently or be transferred from parent A to parent B, `orphanRemoval = true` can cause removing from A to be interpreted as deleting the entity altogether.

If the business action is **transferring** a child, design owning-side FKs and transactions properly rather than turning on orphan removal merely to work around a unique conflict.

## 13. Collection actions can emit more SQL than expected

A simple operation:

```java
project.getTags().remove("legacy");
```

if `tags` is `@ElementCollection`, can produce a SQL DELETE in the **collection table**, not an `EntityDeleteAction`.

Similarly:

```java
project.getMembers().add(user);
```

if `members` is `@ManyToMany`, can create an INSERT in the **join table** without creating an `EntityInsertAction` for the already-existing `User`.

| Java mapping | Change | SQL typically involved |
| --- | --- | --- |
| `@ElementCollection Set<String>` | Add/remove value | INSERT/DELETE in collection table |
| `@ManyToMany` | Add/remove association | INSERT/DELETE in join table |
| `@OneToMany` bidirectional | Add new child | Child entity INSERT + FK per owning side |
| `@OneToMany` unidirectional join table | Remove element | May DELETE and re-INSERT multiple link rows |
| `List` with `@OrderColumn` | Change position | UPDATE order index across multiple rows |
| `@OneToMany(orphanRemoval=true)` | Remove child entity | May DELETE child entity + collection action |

Therefore, claiming "entity DELETE runs last, so no DELETE ever runs before INSERT" is wrong. **SQL DELETEs on collection tables** and orphan actions live in other action groups.

### 13.1. Why can `List` trigger UPDATEs when only reordering?

```java
List<Chapter> chapters = book.getChapters();
Collections.swap(chapters, 0, 1);
```

If using `@OrderColumn`, Hibernate needs to synchronize the position column. If the database has a `UNIQUE(book_id, position)` constraint, swapping positions can hit a **transient unique conflict** depending on SQL UPDATE order and DBMS deferral support.

`ActionQueue` handles collection updates, yet **does not promise every swap avoids constraint violations** when each statement must be valid immediately.

## 14. Swapping two UNIQUE values: the problem is not just INSERT/DELETE

Suppose a table:

```sql
CREATE TABLE seats (
    id BIGINT PRIMARY KEY,
    seat_code VARCHAR(10) NOT NULL UNIQUE
);
```

Existing data:

```text
Seat#1 = "A1"
Seat#2 = "A2"
```

Trying to swap:

```java
seat1.setSeatCode("A2");
seat2.setSeatCode("A1");
em.flush();
```

SQL may be:

```sql
UPDATE seats SET seat_code = 'A2' WHERE id = 1;
UPDATE seats SET seat_code = 'A1' WHERE id = 2;
```

The first statement already collides with `A2`. Reversing the two UPDATEs does not resolve an immediate conflict either: whichever runs first collides.

Strategies depending on domain and DBMS:

- Have a valid unused **temporary intermediate value**: update one seat to the temporary code, flush, then update both seats to their final values in a calculated sequence.
- Database supporting **DEFERRABLE UNIQUE constraints**: can defer checking until transaction commit if the constraint is declared and activated properly; not every DBMS supports this.
- Design a slot-assignment relationship instead of directly mutating natural keys.
- Use a specialized single SQL statement with database-verified behavior.
- Coordinate with locking/optimistic concurrency to prevent another request from claiming the same code.

Do not use `hibernate.order_updates=true` as a guarantee that **all UNIQUE value swaps** will automatically become valid.

## 15. `hibernate.order_inserts` and `hibernate.order_updates`

Hibernate has settings to **order operations within groups** to increase JDBC batching opportunities:

```properties
hibernate.jdbc.batch_size=30
hibernate.order_inserts=true
hibernate.order_updates=true
```

Meaning:

| Setting | Primary effect | Key facts |
| --- | --- | --- |
| `hibernate.jdbc.batch_size` | Limits compatible statements per JDBC batch | `0`/non-positive values usually disable batching |
| `hibernate.order_inserts=true` | Groups/orders INSERTs by entity type and identifier to boost batching | Has sorting cost; still respects FKs |
| `hibernate.order_updates=true` | Orders UPDATEs by entity type and identifier; may order collection-related statements | Can reduce deadlocks in some workloads, but benchmark first |
| Per-session batch size | Override for a specific `Session` | JDBC optimization, does not alter domain state |

These settings **do not invert action-group rules** to make ordinary DELETE run before INSERT. They mainly alter ordering **within appropriate operation groups**.

### 15.1. Why can sorting increase batching?

Unsorted:

```text
INSERT Author
INSERT Book
INSERT Author
INSERT Book
INSERT Author
```

Can force Hibernate/JDBC to alternate between different SQL prepared statements.

After grouping by entity type, without violating FKs:

```text
INSERT Author
INSERT Author
INSERT Author
INSERT Book
INSERT Book
```

more identical statements can batch together efficiently. However, an FK from `Book` to `Author` requires inserting the relevant author before the book; Hibernate must honor dependencies and cannot arbitrarily sort all INSERTs.

### 15.2. `IDENTITY` is a major exception to insert batching

With:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

Hibernate usually must INSERT early to read the database-assigned ID. Hibernate documentation notes that JDBC insert batching is traditionally **disabled for identity identifier generators**.

If a job needs high-volume batch inserts and the DBMS supports sequences, consider `SEQUENCE` + an appropriate allocation size. However, changing ID strategy affects schema/migrations; do not change it solely to tidy logs.

### 15.3. Batching is not bulk JPQL DML

- **JDBC batching:** sends multiple compatible statements originating from per-entity lifecycles, preserving most ORM semantics.
- **Bulk JPQL/HQL `update/delete`:** a single query updating/deleting many rows directly, without running dirty checking per managed entity like calling setters.
- **Native bulk SQL:** handled directly by the database; Hibernate does not automatically attach results to the L1 context.

Do not call all three "batch update" without distinguishing them.

## 16. `ActionQueue` and bulk JPQL/HQL mutations

Example:

```java
int changed = em.createQuery(
    "update Customer c " +
    "set c.displayName = :name " +
    "where c.id >= :fromId"
)
.setParameter("name", "Standardized")
.setParameter("fromId", 100L)
.executeUpdate();
```

This is a **bulk mutation**. Its SQL executes along the query mutation path, not as a series of `EntityUpdateAction`s generated by Hibernate dirty-checking each object in the persistence context.

Consequences:

- Managed entities loaded before the bulk update can **retain stale state** in the L1 cache.
- Lifecycle callbacks and entity cascades are not necessarily invoked as when updating/removing individual entities.
- With joined/subclass inheritance, a single bulk HQL statement may produce multiple SQL statements depending on the mutation strategy.
- That SQL must still obey database constraints/transactions.
- It cannot be used as proof that `ActionQueue` ordering for ordinary entity operations has changed.

If bulk mutations and entity state edits are mixed in one transaction, plan to **flush before bulk when needed**, then refresh/clear or avoid using stale managed instances afterward. Do not call `clear()` while unhandled pending changes remain.

## 17. Generated IDs causing SQL to appear before flush

Many claims that "Hibernate defers all DML until transaction end" fail when forgetting `IDENTITY`.

Example:

```java
@Entity
class Invoice {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
}
```

In many stateful ORM configurations, Hibernate needs the INSERT statement to obtain the generated ID:

```java
Invoice invoice = new Invoice();
em.persist(invoice);

Long id = invoice.getId(); // ID may already be assigned due to early INSERT.
```

Even without calling `flush()`, the INSERT **may already have been sent** to serve ID generation. Seeing `EntityIdentityInsertAction` in the diagram does not mean it always waits for the entity INSERT step of a single flush.

Therefore, when building an experiment to test **INSERT before DELETE**, it is best to use **assigned IDs or a generator that can defer INSERT** to isolate `IDENTITY`'s effect, and then separately test the production generator's behavior.

## 18. AUTO flush can shift ActionQueue boundaries

Example:

```java
tx.begin();

UserAlias old = em.find(UserAlias.class, 1L);
em.remove(old);

// A JPQL query whose query space involves user_aliases:
long count = em.createQuery(
    "select count(a) from UserAlias a",
    Long.class
).getSingleResult();

em.persist(new UserAlias(2L, "primary"));

tx.commit();
```

With `FlushMode.AUTO`, Hibernate can **flush before the query** to return a result consistent with pending changes. This splits work into two phases unlike when no query sits in between:

```text
Phase 1: remove old
    ↓
AUTO flush before related JPQL query
    ↓
DELETE old

Phase 2: persist new
    ↓
Flush at commit
    ↓
INSERT new
```

Thus SQL behavior can change simply because a query appeared between two operations. However:

- Do not treat this as a fix for DML ordering bugs: it depends on flush mode, query overlap, and provider.
- If the query does not overlap pending changes, Hibernate may **not flush**.
- With `COMMIT`/`MANUAL`, the query may not trigger a flush as expected.
- Native SQL has different auto-flush rules depending on JPA/native bootstrap and synchronized spaces.

To separate two phases cleanly, use **explicit `flush()`**, rather than counting on a `SELECT COUNT(*)` query to implicitly control ordering.

## 19. Why ActionQueue order affects constraint consistency

Databases commonly check constraints such as:

| Constraint | What can happen when SQL order is not as hoped |
| --- | --- |
| Primary key | Inserting an existing ID before deleting the old row → duplicate PK error |
| Unique key | INSERTing a new record with an old slug/email before DELETE → UNIQUE error |
| Foreign key | Deleting parent before child → FK error |
| NOT NULL | INSERTing child without FK, expecting a later UPDATE → NOT NULL error |
| Check constraint | Intermediate state of an UPDATE is invalid → CHECK error |
| Composite unique | Swapping position/number in a collection → unique collision |
| Trigger/business constraint | Triggers run per statement and can see intermediate states |

Hibernate tries to plan DML consistently with mapped dependencies, yet **does not guarantee all business/custom constraints are resolved automatically**.

In particular, UNIQUE constraints often depend on **business column values**, not just FKs/PKs. A valid final state does not guarantee every intermediate statement is valid.

### 19.1. Constraint deferral depends on the DBMS

Some DBMSs allow declaring constraints `DEFERRABLE`, deferring checks until transaction end rather than per statement. This is a **database/schema feature**, not a generic Hibernate annotation guaranteed to work across all DBs.

If using PostgreSQL, options like `DEFERRABLE INITIALLY DEFERRED` on deferrable constraints should be evaluated against actual schema design. MySQL and many other DBMSs have different feature sets; do not copy DDL written for one DBMS into another without testing.

## 20. Example with multiple actions in a single flush

Suppose a transaction executes:

```java
tx.begin();

UserAlias toDelete = em.find(UserAlias.class, 1L);
UserAlias toUpdate = em.find(UserAlias.class, 3L);

em.remove(toDelete);
toUpdate.changeAlias("updated");
em.persist(new UserAlias(2L, "new"));

em.flush();

tx.commit();
```

Conceptual diagram:

```text
Java method order
  1. remove UserAlias#1
  2. update field UserAlias#3
  3. persist UserAlias#2
                    │
                    ▼
Flush / dirty checking
  - EntityDeleteAction(#1)
  - EntityUpdateAction(#3)
  - EntityInsertAction(#2)
                    │
                    ▼
ActionQueue order (7.4, typical)
  1. INSERT #2
  2. UPDATE #3
  3. DELETE #1
```

Illustrative SQL:

```sql
INSERT INTO user_aliases (id, alias) VALUES (2, 'new');

UPDATE user_aliases SET alias = 'updated' WHERE id = 3;

DELETE FROM user_aliases WHERE id = 1;
```

If `toUpdate` is not actually dirty, the UPDATE step may be skipped. If the entity has `@Version`, the UPDATE may include a version condition. If the insert violates a unique constraint, flush fails immediately at the beginning, so the two subsequent statements may **not execute**.

### 20.1. One flush does not mean one JDBC call

A single flush can emit multiple SQL statements; JDBC batching can group multiple operations sharing the same prepared statement. DML statement count and database network round-trip count are not the same. Even when application logs show SQL statement by statement, the driver may transmit batches differently.

## 21. Entity version and optimistic locking in ActionQueue

Example:

```java
@Entity
@Table(name = "customers")
public class VersionedCustomer {

    @Id
    private Long id;

    @Version
    private long version;

    private String displayName;
}
```

When Hibernate executes `EntityUpdateAction`, SQL typically guards via version:

```sql
UPDATE customers
SET display_name = ?, version = ?
WHERE id = ? AND version = ?;
```

If another transaction changed the version, the updated row count may be `0`, causing Hibernate to throw the appropriate optimistic locking exception.

However:

- ActionQueue ordering **does not replace** optimistic locking.
- An UPDATE running before DELETE in flush does not mean it always succeeds; version/FK/UNIQUE can still fail.
- Ordinary bulk JPQL/HQL updates have different version semantics from entity dirty checking; consult the corresponding mutation/versioned query documentation.
- If flush fails, roll back the transaction and do not keep using the failed context.

## 22. `@DynamicUpdate` does not change UPDATE's position in the queue

Hibernate provides:

```java
@org.hibernate.annotations.DynamicUpdate
@Entity
public class Customer {
    // ...
}
```

`@DynamicUpdate` can make Hibernate generate SQL updating only columns marked dirty, instead of all updatable columns under the default strategy.

However, that **does not** move `EntityUpdateAction` ahead of entity INSERTs. It changes the **shape of the UPDATE SQL**, not action-group ordering rules.

Moreover, generating varied UPDATE SQL shapes can reduce opportunities to reuse the same prepared statement for batching. If optimizing, balance updated column count against actual batching.

## 23. Observing SQL order via logs

To verify an `ActionQueue` scenario, logging can be enabled in a test environment:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
```

With Spring Boot logging:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

To inspect bound parameters, separate loggers exist by Hibernate version, though **do not log parameter values in production** if passwords, tokens, personal data, or sensitive amounts are present.

### 23.1. Which logs to inspect?

To determine DML order, record:

1. Transaction start time.
2. Calls to `persist`, field edits, `remove`, `flush`.
3. SQL sent by Hibernate to JDBC.
4. Any SQL executed automatically by triggers/database if applicable.
5. Exceptions/causes and transaction rollback.
6. Batch settings and ID strategy.

Descriptive log example:

```text
BEGIN
APP: remove old UserAlias#1
APP: persist replacement UserAlias#2
APP: flush
SQL: insert into user_aliases ...       ← may fail UNIQUE
SQL: delete from user_aliases ...       ← not reached
ROLLBACK
```

Do not rely solely on `show_sql` when batching is active and exact JDBC execution counts are needed. For deeper observation, use a datasource proxy/JDBC tracing or database monitoring tools in a test environment.

### 23.2. Hibernate Statistics

You can enable:

```properties
hibernate.generate_statistics=true
```

and read statistics via:

```java
org.hibernate.SessionFactory sf =
    emf.unwrap(org.hibernate.SessionFactory.class);

org.hibernate.stat.Statistics stats = sf.getStatistics();

System.out.println(stats.getEntityInsertCount());
System.out.println(stats.getEntityUpdateCount());
System.out.println(stats.getEntityDeleteCount());
System.out.println(stats.getFlushCount());
System.out.println(stats.getPrepareStatementCount());
```

Counters are useful for **quantifying**, but they **do not tell statement execution order**. Logs/tracing are required when proving `INSERT` ran before `DELETE`.

Statistics normally apply at `SessionFactory` scope; parallel tests can affect counters. If calling `stats.clear()` to measure one test, do so only in an isolated test environment.

## 24. Self-testing with constraints and transactions

An integration test needs a real database or a test database with constraint behavior matching production. The JUnit 5 example below illustrates the UNIQUE symptom when Hibernate orders INSERT before DELETE.

### 24.1. Fixture assumptions

- An `EntityManagerFactory emf` from JPA/Hibernate is available.
- Table `user_aliases` has real `PRIMARY KEY(id)` and `UNIQUE(alias)`.
- The test runs on a database **checking UNIQUE immediately on each INSERT**.
- Each test has isolated seed data and proper cleanup.
- `UserAlias` uses an **assigned `Long id`**, avoiding `IDENTITY` skewing INSERT timing.
- `orphanRemoval` is not used in this test.

### 24.2. Reproducing the UNIQUE violation

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ActionQueueOrderingTest {

    // emf is created and closed by the test fixture/bootstrap.
    private final jakarta.persistence.EntityManagerFactory emf;

    ActionQueueOrderingTest(
            jakarta.persistence.EntityManagerFactory emf) {
        this.emf = emf;
    }

    @Test
    void removeThenPersistMayStillHitUniqueConstraint() {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            // Assume UserAlias#1 with alias="primary" was already seeded.
            UserAlias old = em.find(UserAlias.class, 1L);
            assertNotNull(old);

            em.remove(old);
            em.persist(new UserAlias(2L, "primary"));

            assertThrows(RuntimeException.class, em::flush);

            // After a flush error, do not attempt to continue the transaction.
            if (tx.isActive()) {
                tx.rollback();
            }
        } finally {
            if (tx.isActive()) {
                tx.rollback();
            }
            em.close();
        }
    }
}
```

**This is an illustrative test body**, not a standalone runnable JUnit class without fixture setup. JUnit 5 does not automatically inject `EntityManagerFactory` into constructors in every setup; a JUnit extension, Spring test, or `@BeforeAll` bootstrap is needed. The test also needs seeding/cleanup and active database constraints.

The exception from `flush()` may be a wrapped Hibernate `ConstraintViolationException`, JPA `PersistenceException`, or another runtime exception. To assert the exact error type, inspect the **root cause and SQLState per DBMS/driver**, rather than assuming one fixed wrapper.

### 24.3. Testing two separate flushes

```java
@Test
void explicitFlushCanSeparateDeleteAndInsert() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        UserAlias old = em.find(UserAlias.class, 1L);
        assertNotNull(old);

        em.remove(old);
        em.flush(); // DELETE old first.

        em.persist(new UserAlias(2L, "primary"));
        em.flush(); // INSERT replacement second.

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
```

Use this pattern only when the business rule genuinely requires a **new identity**. If an FK references `UserAlias#1`, DELETE may still fail due to dependent rows. In that case resolve the schema/relationship rather than adding random `flush()` calls.

### 24.4. Counting and comparing logs

A valuable test should record:

```text
Case A: remove(); persist(); flush()
    → typically INSERT, then DELETE
    → potential UNIQUE violation

Case B: remove(); flush(); persist(); flush()
    → DELETE first, then INSERT
    → can succeed if other constraints permit
```

If running with a different Hibernate version/DBMS yields different results, **record the logs along with the exact version/configuration** rather than altering expectations on intuition. Ordering is a provider implementation detail, not a portable JPA guarantee.

## 25. Common errors and symptoms

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Calling `remove` then `persist` with same UNIQUE value fails on INSERT | Entity insert executed before entity delete in same flush | Consider updating existing entity, or deliberately split into two flushes |
| `ConstraintViolationException` even though final state looks valid | Constraint checked on each intermediate SQL statement | Inspect SQL order, unique/FK/triggers/deferral |
| FK error when deleting parent | Child rows still reference parent | Cascade/remove children, reassign owner, or use business-appropriate DB cascade |
| FK error when inserting child | Parent does not exist yet or owning-side FK not assigned | Persist parent, fix mapping/cascade, check insert ordering |
| `NOT NULL` error when inserting child then updating FK | Unidirectional OneToMany FK mapping may require UPDATE after INSERT | Consider `@ManyToOne` owning FK; check actual SQL |
| Seeing INSERT right after `persist()` | `IDENTITY` needs DB-assigned ID | Check generator; do not assume all INSERTs wait for flush |
| No UPDATE despite calling setter | Entity not dirty, detached, or immutable/updatable=false mapping | Check state, flush, access type, and annotations |
| Single `Set.remove()` emits many SQL statements | Collection action recreates link rows | Check collection semantics; consider another mapping |
| Batching enabled yet few batches | Interleaved SQL, identity generator, unsuitable batch size/config | Measure, try `order_inserts/updates`, check ID strategy |
| `flush()` does not make data visible to other transactions | Not committed yet; isolation hides uncommitted data | Distinguish flush from commit/isolation |
| Mid-transaction query runs SQL early | AUTO flush before query with overlapping query spaces | Analyze flush mode and SQL timeline |
| Managed entity remains stale after bulk update | Bulk DML does not sync L1 state like dirty checking | Refresh/clear properly; avoid merging stale state |
| Exception at flush yet code keeps using EM | Persistence context/transaction may be invalid after SQL error | Roll back and close/recreate context |
| `order_updates=true` does not fix UNIQUE swap | Batch sorting does not resolve constraint cycles | Use multi-step workflow, deferrable constraints, or different schema |

## 26. Diagnostic workflow for ActionQueue errors

When encountering an error where **Java order looks right yet the database rejects it**, follow these steps:

**Step 1 — Identify the intended business behavior.**

For example: "Delete `UserAlias#1` and then create `UserAlias#2` with the same alias" differs from "transfer alias from user A to user B" or "edit the existing record".

**Step 2 — Inspect database constraints.**

Check PK/FK/UNIQUE/CHECK, `NOT NULL`, triggers, deferrability, and related tables. Do not only read annotations; the production schema may differ.

**Step 3 — Check entity lifecycle and owning side.**

Which entity is `managed`, `new`, `removed`, `detached`? Are cascades/`orphanRemoval` configured? Which side owns the FK? Is there a `@OnDelete` database cascade?

**Step 4 — Check flush boundaries.**

Did any explicit `flush()`, commit, JPQL/HQL query, or native query run earlier than expected? Is flush mode `AUTO`, `COMMIT`, `ALWAYS`, or `MANUAL`?

**Step 5 — Check ID strategy.**

Does `IDENTITY` cause INSERT to run early? Is there a sequence/assigned ID? Is the ID assigned before insert?

**Step 6 — Observe actual SQL.**

Enable safe SQL logging/tracing in a test environment; record statement order and involved constraint values.

**Step 7 — Compare against the ActionQueue of your exact Hibernate version.**

For Hibernate ORM 7.4, see the action group list in Section 6. Do not apply an ordering table from Hibernate 5 to every version.

**Step 8 — Choose a domain-appropriate fix.**

Options include UPDATE instead of delete+insert, intentional explicit flush, reordering relation lifecycles, changing schema, using constraint deferral, or redesigning the join entity.

**Step 9 — Regression-test in an integration test.**

Test against a DBMS resembling production, with real constraints, and with multiple transactions if race conditions exist; ensure proper rollback/cleanup.

## 27. Misconceptions to avoid

**"`remove()` comes before `persist()`, so SQL DELETE definitely comes before INSERT."** No. `ActionQueue` can execute entity INSERT before ordinary entity DELETE within the same flush.

**"The action queue is just a FIFO SQL list."** No. Hibernate constructs actions from lifecycle, dirty checking, cascades, and collection changes; it then applies the provider's execution order.

**"Only entity insert/update/delete exist, no collection actions."** No. Collection tables, join tables, order indexes, and orphan removal have their own actions.

**"Every DELETE runs last."** No. `OrphanRemovalAction` and SQL DELETEs generated by collection actions can run before ordinary entity deletions.

**"`flush()` is commit."** No. Flush synchronizes DML, yet the transaction can still roll back.

**"Enabling `order_inserts` guarantees INSERTs stay in Java order."** No. It is a batching optimization respecting FKs, not a guarantee of source-code sequence.

**"With IDENTITY, INSERT still always waits for flush."** No. Hibernate usually has to INSERT early to obtain the ID from the database.

**"Just add `flush()` after every call to be safe."** Do not. That reduces batching, increases round trips, and hides domain flaws; place flush boundaries only where synchronization is truly needed.

**"Bulk JPQL updates use the same ActionQueue as editing managed fields."** No. Bulk queries follow a different execution path and can leave L1 state stale.

**"ActionQueue ensures all constraints at transaction end are valid."** No. Databases check constraints according to their own timing/deferral rules; unique swaps, FK cycles, and custom triggers still need dedicated solutions.

**"One `INSERT` in the log equals one JDBC round trip."** Not necessarily when JDBC batching is enabled; use proper measurement tools.

## 28. Scenario exercises

### Exercise 1 — Delete first, insert second

```java
em.remove(oldUser);
em.persist(newUser);
em.flush();
```

`oldUser` and `newUser` have different IDs yet share a UNIQUE email. Why can this still fail?

**Explanation:** Under typical Hibernate 7.4 action ordering, the insert action can run before the ordinary entity delete. The database sees the old email still present and rejects the INSERT.

### Exercise 2 — Flush boundaries

```java
em.remove(oldUser);
em.flush();
em.persist(newUser);
em.flush();
```

Has the DELETE committed after the first flush?

**Explanation:** No. It was synchronized to the database within the current transaction, not committed yet. Rollback can still undo both DELETE and INSERT.

### Exercise 3 — Setter with no UPDATE

```java
Customer c = em.find(Customer.class, 10L);
c.rename(c.getDisplayName());
em.flush();
```

Must Hibernate always execute `EntityUpdateAction`?

**Explanation:** No. Dirty checking can detect unchanged state, so no UPDATE is needed.

### Exercise 4 — Three edits to one field

```java
c.rename("A");
c.rename("B");
c.rename("C");
em.flush();
```

Are three UPDATEs required?

**Explanation:** No. Without intermediate flushes and while `c` is managed, the ORM usually only needs to synchronize the final value `"C"`.

### Exercise 5 — Parent-child FK

`OrderLine` has FK `order_id NOT NULL`, yet the app only adds the line to `PurchaseOrder`'s inverse collection without setting `line.order`. What is the risk?

**Explanation:** The owning side is not updated; the FK may be missing, causing flush to fail. Use a helper that syncs both sides and appropriate cascades.

### Exercise 6 — OrphanRemovalAction

Does removing an `InvoiceLine` in `@OneToMany(orphanRemoval=true)` have the same action position as `em.remove(someUnrelatedEntity)`?

**Explanation:** Not necessarily. Orphan removal has its own action, preceding entity inserts in the Hibernate 7.4 diagram; ordinary entity deletion usually comes last.

### Exercise 7 — UNIQUE swap

Two seats have codes `"A1"` and `"A2"`. Directly swapping both fields and flushing fails UNIQUE. Will enabling `order_updates=true` definitely fix it?

**Explanation:** No. Reversing the UPDATE order still collides with the unique constraint on the first statement. Handle via an intermediate value, valid constraint deferral, or a different model.

### Exercise 8 — Collection table

Removing an element from `@ElementCollection Set<String>` shows a DELETE in logs before the parent entity DELETE. Does this contradict entity DELETE running last?

**Explanation:** No. That DELETE belongs to a **collection action**, not the parent's `EntityDeleteAction`.

### Exercise 9 — IDENTITY

Why does an INSERT appear right after `em.persist()` even without `em.flush()`?

**Explanation:** `GenerationType.IDENTITY` usually needs to execute INSERT so the database returns the generated ID. Check the strategy before inferring ActionQueue order.

### Exercise 10 — Interleaved query

Why does adding a JPQL query between `remove()` and `persist()` change the DML log?

**Explanation:** `AUTO` flush can synchronize pending changes before a query with overlapping query spaces, splitting the actions across two flushes. Do not use queries as implicit flush-ordering controls.

### Exercise 11 — Bulk update

Bulk JPQL changed the status of many orders, yet already-managed `Order` objects still hold the old value. Why?

**Explanation:** Bulk mutations do not update individual managed entities via normal dirty checking. Plan refresh/clear and control pending changes.

### Exercise 12 — JDBC batching

`hibernate.jdbc.batch_size=50`, yet each INSERT runs individually because of IDENTITY. Is the setting misconfigured?

**Explanation:** Not necessarily. The identity generator commonly restricts insert batching. Consult Hibernate/DBMS docs and evaluate ID strategy and uniform statement count before concluding.

## 29. Official references

- [Hibernate ORM 7.4 User Guide — Flushing, Flush operation order](https://docs.hibernate.org/stable/core/userguide/html_single/#flushing-flush-order): action group order, INSERT-before-DELETE example, and relationship with dirty checking.
- [Hibernate ORM 7.4 User Guide — Flushing](https://docs.hibernate.org/stable/core/userguide/html_single/#flushing): transactional write-behind, `AUTO`, `COMMIT`, `ALWAYS`, `MANUAL`, and synchronization timing.
- [Hibernate ORM 7.4 User Guide — Batching](https://docs.hibernate.org/stable/core/userguide/html_single/#batch): JDBC batching, `hibernate.jdbc.batch_size`, `hibernate.order_inserts`, `hibernate.order_updates`, and `IDENTITY` limitations.
- [Hibernate ORM Javadoc — `ActionQueue`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/engine/spi/ActionQueue.html): role of the DML queue in session and related methods.
- [Hibernate ORM Javadoc — `BatchSettings`](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/cfg/BatchSettings.html): meaning of batch settings and INSERT/UPDATE ordering.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): `EntityManager.persist`, `remove`, `flush`, flush modes, and persistence context semantics.
- [PostgreSQL Documentation — Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html): PK, FK, UNIQUE, and constraint effects in the database.
- [PostgreSQL Documentation — SET CONSTRAINTS](https://www.postgresql.org/docs/current/sql-set-constraints.html): timing of deferred constraint checks when supported.

**Version scope:** The eight action groups listed in this article are based on Hibernate ORM 7.4. Releases 5.x, 6.x, or newer development branches may differ in detail; before relying on execution order for a sensitive business workflow, verify your **exact Hibernate version, database, ID type, cascades, flush mode, and actual SQL**.

## Conclusion

Hibernate is **not** a tool that executes every `persist()`, setter, and `remove()` call as SQL immediately in exact Java order. The persistence context holds state; dirty checking identifies changes needing writes; `ActionQueue` plans the actions; and `flush()` synchronizes them over JDBC according to Hibernate's rules.

In Hibernate ORM 7.4, orphan-removal actions, entity inserts, entity updates, collection action groups, and ordinary entity deletes have **their own execution order**. Therefore calling `remove()` before `persist()` can still result in `INSERT` before `DELETE`, causing `UNIQUE` errors even though the programmer's intended final state is valid. Foreign keys, generated IDs, cascades, JDBC batching, and AUTO flushes before queries further complicate the SQL timeline.

The durable way to handle this is **designing lifecycles and constraints properly**, observing SQL in real transactions, using `flush()` between phases **only when truly needed**, and testing on the target DBMS and Hibernate version. Never take Java call order as proof of **database insert, update, delete order**.
