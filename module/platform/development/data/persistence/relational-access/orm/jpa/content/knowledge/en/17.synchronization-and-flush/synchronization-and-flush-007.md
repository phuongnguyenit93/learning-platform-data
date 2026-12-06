# Distinguishing Method Call Order from Actual SQL Order in JPA

When programming with Jakarta Persistence (JPA), it is tempting to read Java lines top-to-bottom and assume SQL statements must appear in that exact same order. That is an unsafe assumption.

~~~java
em.persist(newCategory);
em.persist(newProduct);
oldProduct.changePrice(new BigDecimal("199000.00"));
em.remove(discontinuedProduct);
~~~

The four calls above **do not necessarily correspond immediately to four SQL statements in the same order**. Depending on entity state, key allocation strategy, cascades, flush mode, batching configuration, foreign key dependencies, and the JPA provider, some SQL may run early, many operations may wait until `flush()`, or SQL statements may be grouped and reordered. Sometimes a Java call emits no SQL; sometimes a single call leads to multiple SQL statements.

This lesson explains how to distinguish **Java-layer operation order**, **the order of change requests managed by the persistence context**, **SQL execution order**, and **when changes are actually committed**. This is foundational for understanding why "delete first then add later" code can still violate `UNIQUE`, why relationships fail with `FOREIGN KEY` errors, why `persist()` sometimes inserts immediately, and how to observe actual behavior without blindly depending on a particular version of Hibernate or EclipseLink.

## 1. Four different kinds of ordering

Consider a product catalog update transaction:

~~~text
Java call order in the application
    1. category.setName(...)
    2. em.persist(product)
    3. em.remove(oldProduct)
    4. em.flush()

           |
           v

Persistence context state
    - Managed Category has changed name
    - New Product is managed / awaiting insert
    - OldProduct is marked removed

           |
           v

SQL the provider may send during synchronization
    INSERT ...          (may have happened early or at flush)
    UPDATE categories ...
    DELETE FROM products ...
    -- Order and statement count depend on mapping/provider.

           |
           v

Transaction commit or rollback
    - COMMIT: confirms SQL executed in the transaction.
    - ROLLBACK: cancels SQL effects of the transaction per DBMS.
~~~

Terms to distinguish:

| Layer | What the ordering concerns | Who primarily decides? |
| --- | --- | --- |
| **Java call order** | Which line calls `persist`, `remove`, or setters first | Application code |
| **Managed state / unit of work** | Which entities are new, dirty, removed; which associations changed | Persistence context and JPA provider |
| **Flush / SQL execution order** | When and in what order `INSERT`, `UPDATE`, `DELETE`, and link SQL are sent | Provider, configuration, JDBC, constraints, and DBMS |
| **Commit / visibility order** | When a transaction is confirmed and what other transactions can read | Transaction manager, DBMS, isolation |

**There is no general JPA rule stating SQL statement order must equal the call order of JPA methods in source code.** The specification requires guaranteeing mapping correctness and synchronized state within defined behavior bounds, without publishing a fixed SQL emission schedule for every provider.

## 2. Why doesn't JPA emit SQL immediately after each setter?

JPA uses a **persistence context** to manage entities and track changes needing persistence. When a managed entity is modified:

~~~java
Product product = em.find(Product.class, 101L);
product.changePrice(new BigDecimal("249000.00"));
~~~

the second statement only mutates a persistent attribute of a Java object. The provider can record the change via snapshot/dirty checking or another tracking mechanism. It **does not need to send an UPDATE immediately**.

This helps because a unit of work may modify the same entity multiple times:

~~~java
product.changePrice(new BigDecimal("209000.00"));
product.changePrice(new BigDecimal("219000.00"));
product.changePrice(new BigDecimal("249000.00"));
~~~

Without an intervening flush, the provider can simply save the **final state** 249000 instead of sending three UPDATEs. The model is not meant to record every setter invocation; if business logic needs an audit of every price change, build a dedicated history/event model.

Changes to collections, relationships, and newly created/removed entities can also accumulate into a **unit of work** to be synchronized together. That is why SQL order can be adjusted by the provider for dependencies, optimization strategies, or implementation details.

## 3. Database model used in this lesson

The running example is an order management system with three tables:

~~~text
customers
-------------------------------
id (PK) | email (UNIQUE)

orders
----------------------------------------
id (PK) | customer_id (FK) | order_code

order_items
---------------------------------------------
id (PK) | order_id (FK) | sku | quantity
~~~

Key constraints:

- `orders.customer_id` references `customers.id`.
- `order_items.order_id` references `orders.id`.
- An order has many order items; each order item belongs to one order.
- Order code `order_code` is unique per business rules.

Illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(60) NOT NULL,
    CONSTRAINT uq_orders_order_code UNIQUE (order_code),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES orders(id)
);
~~~

The Java examples below use the `jakarta.persistence` namespace and an `EntityManager` inside a transaction. Illustrative SQL syntax is not guaranteed to match byte-for-byte what every provider emits.

## 4. Entities and relationship mappings

We declare `Customer`, `PurchaseOrder`, and `OrderItem`.

### 4.1. Customer

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 320)
    private String email;

    protected Customer() {
    }

    public Customer(String email) {
        this.email = email;
    }

    public Long getId() {
        return id;
    }
}
~~~

### 4.2. PurchaseOrder

~~~java
package com.example.persistence;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(
        name = "order_code",
        nullable = false,
        unique = true,
        length = 60)
    private String orderCode;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true)
    private List<OrderItem> items = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderCode, Customer customer) {
        this.orderCode = orderCode;
        this.customer = customer;
    }

    public void addItem(OrderItem item) {
        items.add(item);
        item.assignTo(this);
    }

    public void removeItem(OrderItem item) {
        if (items.remove(item)) {
            item.assignTo(null);
        }
    }

    public Long getId() {
        return id;
    }
}
~~~

### 4.3. OrderItem

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_items")
public class OrderItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false, length = 80)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderItem() {
    }

    public OrderItem(String sku, int quantity) {
        if (quantity < 1) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        this.sku = sku;
        this.quantity = quantity;
    }

    void assignTo(PurchaseOrder order) {
        this.order = order;
    }
}
~~~

**Notes on ownership:**

- `PurchaseOrder.customer` is the owning side for FK `orders.customer_id`.
- `OrderItem.order` is the owning side for FK `order_items.order_id`.
- `PurchaseOrder.items` has `mappedBy = "order"`, making it the inverse side; `addItem()` must synchronize `item.order`.
- `cascade = ALL` and `orphanRemoval = true` fit here under the assumption that order items depend on the order's lifecycle. Do not apply this configuration mechanically to shared entities like `Customer` or `Role`.

Examples of SQL ordering must be read in light of the declared mapping and constraints, because **simply changing nullability or cascade can change flush behavior**.

## 5. `persist()` is not an "INSERT right now" command in all cases

When calling:

~~~java
Customer customer = new Customer("an@example.com");
em.persist(customer);
~~~

JPA performs these steps semantically:

1. Transitions the new entity into the **managed** state in the persistence context.
2. Schedules persisting the entity's state to the database per key strategy and flush rules.
3. May emit INSERT immediately, or hold the operation until the next synchronization.

Therefore:

~~~java
em.persist(a);
em.persist(b);
em.persist(c);
~~~

**does not promise** exactly three INSERTs are sent immediately at those three lines. Provider execution can change with `GenerationType.IDENTITY`, `SEQUENCE`, `UUID`, cascades, and JDBC batching.

### 5.1. Distinguish Java identity from database identity

An entity may already be managed by the context without a committed row existing yet. Calling:

~~~java
em.contains(customer) // true
~~~

only reports that the object is managed in that context. It is not a check that other transactions can see the `customers` row.

Similarly, `customer.getId() != null` can occur before the transaction commits and can still be rolled back.

## 6. Key allocation strategies alter when INSERTs are emitted

A major reason SQL order differs from call order is that **JPA needs primary keys to create FK links**.

### 6.1. `GenerationType.SEQUENCE`

When IDs are sequence-generated, the provider can obtain an ID before INSERT:

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "order_seq")
@SequenceGenerator(
    name = "order_seq",
    sequenceName = "order_id_seq",
    allocationSize = 50)
private Long id;
~~~

Assuming the database has the matching sequence, a sequence might be:

~~~text
Java: em.persist(orderA)
SQL:  SELECT nextval('order_id_seq')   [or from pre-allocated ID range]

Java: em.persist(orderB)
Java: em.persist(orderC)

Java: em.flush()
SQL:  INSERT INTO orders ...           [can be batched]
SQL:  INSERT INTO orders ...
SQL:  INSERT INTO orders ...
~~~

Having an ID allocated by a sequence **does not mean the row has been INSERTed**, because sequence allocation and row INSERT have separate lifecycles. The provider can pre-allocate multiple IDs in ranges (*allocation/pooled optimizer*), avoiding a sequence call on every persist.

### 6.2. `GenerationType.IDENTITY`

With an identity column, the ID is typically generated by the DB during INSERT. To learn the ID, the provider may need to emit INSERT earlier:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

A common flow:

~~~text
Java: em.persist(customer)
SQL:  INSERT INTO customers ...  -- May be needed to get the ID.
Java: customer.getId()          -- ID is now populated.
Java: em.persist(order)
SQL:  INSERT INTO orders ...     -- Depends on provider and timing.
~~~

However, **do not treat "IDENTITY always INSERTs immediately at persist" as a portable rule**. Some providers support deferral in certain contexts or apply proprietary mechanisms. Remember that **database-side ID generation can force SQL to appear earlier than expected**, especially when key values are needed to write dependent rows.

### 6.3. UUID or application-assigned IDs

If an entity has a UUID assigned prior to INSERT, the provider knows identity and FKs without sending an INSERT. This helps defer writes and batch, though it does not guarantee a specific SQL order or count: that still depends on provider, mapping, and transaction.

### Comparison

| Strategy | When is the ID known? | Potential impact on SQL order |
| --- | --- | --- |
| `IDENTITY` | Usually after DB-generated INSERT | May require early INSERT; INSERT batching capability may be limited |
| `SEQUENCE` | Possibly before INSERT | Allows easier ordering/grouping of INSERTs |
| `TABLE` | Via an ID management table | Adds SQL/locks for ID allocation; do not assume high efficiency |
| UUID/provider-generated | Possibly before INSERT | Row write SQL can be deferred |
| Assigned ID | Provided by application | No ID-generation SQL needed, though uniqueness must still be ensured |

Choosing an ID strategy requires balancing portability, throughput, batching, and DBMS traits—not choosing solely to "control INSERT order".

## 7. Foreign key dependencies affect INSERT order

Suppose an application creates a new customer and order in the same transaction:

~~~java
Customer customer = new Customer("binh@example.com");
PurchaseOrder order =
        new PurchaseOrder("ORD-2027-001", customer);

em.persist(customer);
em.persist(order);
~~~

Because `orders.customer_id NOT NULL` references `customers.id`, the database requires a valid customer row before checking the order INSERT's FK, unless the DBMS uses a suitable deferrable constraint. The provider must handle key creation and dependencies for valid writes per the designed mapping.

A possible SQL sequence:

~~~sql
INSERT INTO customers(email) VALUES (?);
INSERT INTO orders(customer_id, order_code) VALUES (?, ?);
~~~

Yet even if Java order is swapped:

~~~java
em.persist(order);
em.persist(customer);
~~~

**do not conclude SQL will definitely INSERT order before customer**. Operations still depend on `customer`'s reference state, cascades, ID allocation, and how the provider orders flushes. In some configurations, persisting `order` while it references a transient `customer` without `PERSIST` cascade can even raise an error at flush or earlier.

### 7.1. Clear style: create parent then child

When not using cascades, the application should explicitly persist the parent first:

~~~java
Customer customer = new Customer("binh@example.com");
em.persist(customer);

PurchaseOrder order =
        new PurchaseOrder("ORD-2027-001", customer);
em.persist(order);
~~~

This is a **clear expression of business dependency**, yet still not a promise of SQL count or emission timing from the provider. Notably, `persist(customer)` may INSERT immediately with IDENTITY or only allocate an ID beforehand with SEQUENCE.

### 7.2. Cascade persist on appropriate relationships

When business lifecycles align, mappings can cascade persist to referenced entities. For instance, `Order` owns `OrderItem`s with `cascade = PERSIST/ALL`; calling:

~~~java
order.addItem(new OrderItem("BOOK-JPA", 2));
em.persist(order);
~~~

causes the provider to cascade-persist the OrderItems. At the DB level, FK `order_items.order_id` must still reference an order with a valid ID.

**Cascade specifies which operations propagate, not a guaranteed "SQL schedule" in source code.**

## 8. Cascades and object graph traversal do not equal SQL order

Suppose:

~~~java
PurchaseOrder order = new PurchaseOrder("ORD-NEW", customer);
order.addItem(new OrderItem("SKU-A", 1));
order.addItem(new OrderItem("SKU-B", 3));

em.persist(order);
~~~

From Java, there appears to be only **one `persist(order)` call**. Yet this operation can produce multiple SQL statements:

~~~sql
INSERT INTO orders (...);
INSERT INTO order_items (...);
INSERT INTO order_items (...);
~~~

With sequences, batching, or other relationships, actual statement ordering and ID-allocation SQL can vary.

### 8.1. Ordered collections do not force INSERTs in that order

A `List<OrderItem>` with Java traversal order:

~~~text
SKU-A before SKU-B
~~~

does not mean the database creates two rows in a guaranteed "first, second order" queryable without `ORDER BY`. SQL tables fundamentally **have no guaranteed row order**.

If business logic needs to store item positions, add a position column and mapping such as `@OrderColumn` (when appropriate for the relationship and ownership), or an explicit `lineNumber` field. When querying, specify an explicit ordering criterion.

### 8.2. `@OrderBy` differs from SQL write order

`@OrderBy("sku ASC")` configures **collection read ordering** based on an entity attribute; it does not force the provider to emit INSERTs in SKU order. Do not use `@OrderBy` to "fix" constraint issues at flush.

## 9. `remove()` does not necessarily send DELETE immediately

When calling:

~~~java
PurchaseOrder oldOrder = em.find(PurchaseOrder.class, oldOrderId);
em.remove(oldOrder);
~~~

`oldOrder` is marked removed in the persistence context. The database has not necessarily received a DELETE yet.

If the order still has order items with FK `order_items.order_id`, deleting the parent before the children violates the FK. With appropriate `cascade = REMOVE/ALL` and `orphanRemoval`, the provider must consider dependent entities and synchronization; lacking an appropriate cascade or DB policy, deleting the parent can be blocked.

Example SQL a DBMS typically needs to delete without violating standard FKs:

~~~sql
DELETE FROM order_items WHERE order_id = ?;
DELETE FROM orders WHERE id = ?;
~~~

In practice, the provider may issue multiple DELETEs by ID, batch them, or rely on database `ON DELETE CASCADE` if schema and mapping are designed accordingly.

**Do not assume calling `em.remove(parent)` before `em.remove(child)` in Java means SQL will DELETE parent before child.** Nor should you expect the provider to bypass every constraint when lifecycle mappings are misconfigured.

## 10. Classic case: calling delete before insert yet still hitting UNIQUE

Suppose the `accounts` table has a unique email:

~~~sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE
);
~~~

Initial database state:

~~~text
id = 10, email = support@example.com
~~~

Business logic wants to delete the old account and create a new account with the same email in the **same transaction**:

~~~java
Account old = em.find(Account.class, 10L);
em.remove(old);

Account replacement = new Account("support@example.com");
em.persist(replacement);

tx.commit();
~~~

Looking at Java:

~~~text
1. remove(old)
2. persist(replacement)
3. commit()
~~~

Yet with some providers/configurations (such as Hibernate's action queue mechanism), synchronized SQL may execute as:

~~~sql
INSERT INTO accounts(email) VALUES ('support@example.com');
-- Violates UNIQUE because the old row is still in the database.

DELETE FROM accounts WHERE id = 10;
~~~

**Method call order does not enforce INSERT/DELETE order.** Operation queues and flush execution order may place INSERT before DELETE. That is why "I called remove first" does not prevent a UNIQUE violation.

### 10.1. Solution 1: update the existing entity

If business logic merely updates details of **the same account**, do not delete it just to create a new row. Update fields on the managed entity:

~~~java
Account account = em.find(Account.class, 10L);
account.changeDisplayName("New Support Department");
~~~

Keeping the same ID and email avoids duplicate INSERTs. This is usually the best option when "replacing" simply means updating content.

### 10.2. Solution 2: separate synchronization passes with `flush()`

If business logic truly requires creating a **new entity with a new identity**, request that the old DELETE be synchronized before introducing or flushing the new INSERT:

~~~java
tx.begin();

Account old = em.find(Account.class, 10L);
em.remove(old);
em.flush(); // Synchronizes the previously scheduled DELETE.

Account replacement = new Account("support@example.com");
em.persist(replacement);

tx.commit();
~~~

Conditions:

- All operations remain inside **one transaction**.
- No other FKs reference the old account and block DELETE.
- No other pending INSERT/UPDATEs violate constraints.
- With identity IDs, `persist(replacement)` may INSERT early after flush.
- If the new INSERT fails, **roll back the entire transaction**; the old DELETE was not committed independently.

**Flush creates a synchronization boundary, not a commit boundary.** The `remove → flush → persist` pattern can control certain SQL ordering cases, though it does not solve all constraints or concurrency issues.

### 10.3. Why not drop UNIQUE to avoid the error?

If the domain requires unique emails, removing the constraint permits duplicate data from other transactions and write paths. Fix the operation design or transaction, not by breaking valid business constraints.

## 11. Limitations of "flush between two operations"

Developers sometimes write:

~~~java
em.remove(old);
em.flush();
em.persist(newObject);
~~~

and treat it as a universal fix. In reality, `flush()` has clear limits:

1. It synchronizes **all pending changes in the persistence context**, not just the single object `old` under standard JPA guarantees.
2. If other dirty or new entities exist, they may also be written in that flush.
3. It does not commit, so locks can be held until the end of the transaction.
4. It does not make FKs from other tables vanish.
5. A constraint may be checked by the DBMS at commit time if defined as deferrable.
6. Within a single persistence context, removing and re-persisting an entity with **the same identity** follows different state rules than deleting a row to insert a record with a new ID.
7. If the provider already emitted SQL early due to IDENTITY or query-induced flush, part of the actual order occurred before the explicit flush call.

So before adding `flush()`, identify **which SQL ordering you are enforcing, which objects have constraints, and which state is still pending**.

## 12. Reassigning FK links and intermediate states

Another scenario: moving an `OrderItem` from order A to order B. If `order_items.order_id NOT NULL`:

~~~java
item.assignTo(null);
em.flush();
item.assignTo(orderB);
~~~

can produce:

~~~sql
UPDATE order_items SET order_id = NULL WHERE id = ?;
~~~

and violate NOT NULL right at flush.

If the domain permits moving an order item and `item` is managed, express it directly:

~~~java
item.assignTo(orderB);
~~~

while keeping the collections of order A and order B synchronized in memory via appropriate helpers. The provider can UPDATE the FK directly from A to B at flush, avoiding an invalid intermediate NULL state in SQL.

### Be careful with `orphanRemoval = true`

In our example mapping, `Order.items` has `orphanRemoval = true` because items belong to an order's lifecycle. If you remove `item` from order A, the provider may treat it as an orphan to delete. **Do not assume moving that same item to order B is safe** across every provider and orphan-removal semantics.

If business rules genuinely allow moving items between orders while preserving IDs, redesign the lifecycle ownership model. That is the difference between **transferring a relationship** and **deleting a child entity and creating a new one**.

## 13. One-to-one case: UNIQUE FK makes SQL order sensitive

Suppose:

~~~sql
CREATE TABLE customer_profiles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
~~~

Each customer has at most one profile. When replacing the old profile with a new profile:

~~~java
em.remove(oldProfile);
em.persist(newProfileForSameCustomer);
~~~

the call order is remove then persist, yet if the provider emits INSERT before DELETE, two profiles share the same `customer_id` and violate UNIQUE. Handling is similar to Section 10:

- Prefer **updating the same managed profile** if the domain does not require a new identity.
- If a new row is required, design delete/flush/insert appropriately in the same transaction.
- If the old profile is referenced by other tables, handle FKs before deleting.
- If the mapping uses `@MapsId` shared primary keys, replacing the profile for the same customer also involves **duplicate identity** on a managed entity; it cannot be handled like two rows with independent IDs.

### Not only UNIQUE, also duplicate PK

With a shared PK:

~~~sql
customer_profiles(
    customer_id BIGINT PRIMARY KEY REFERENCES customers(id),
    display_name VARCHAR(150) NOT NULL
)
~~~

the old and new profiles of the same customer have **the same primary key**. Within a single persistence context, two Java entity instances of the same type and ID cannot simultaneously exist as two independent managed identities. This scenario is usually better suited for **updating the existing row**, or separating deletion/creation with very careful context and transaction handling.

## 14. UPDATE order can also cause UNIQUE violations

Not just INSERT/DELETE—**multi-row UPDATEs** can hit intermediate constraints too.

Suppose:

~~~text
employees:
id=1, seat_code=A
id=2, seat_code=B
UNIQUE(seat_code)
~~~

Requirement to swap seats:

~~~java
employee1.setSeatCode("B");
employee2.setSeatCode("A");
~~~

Even if the final intent is simply swapping A and B, whichever UPDATE runs first creates a temporary collision:

~~~sql
UPDATE employees SET seat_code = 'B' WHERE id = 1;
-- UNIQUE violation: employee 2 still holds B.
~~~

Calling the setter for employee 2 right afterward **does not make the DB ignore uniqueness on the first statement**. The provider may emit UPDATEs in an order you cannot control via setter order.

### Design approaches

- Use a **valid temporary placeholder value** within the transaction when domain and schema allow.
- Or use DBMS deferrable constraints / transactional swap mechanisms if supported and carefully configured.
- Or model "seats"/"positions" and assignment rules differently to avoid invalid intermediate states.
- Account for concurrency; two transactions swapping simultaneously may need locks and deadlock/retry handling.

Example using a temporary value when the column allows a reserved placeholder code:

~~~sql
BEGIN;
UPDATE employees SET seat_code = '__TEMP__' WHERE id = 1;
UPDATE employees SET seat_code = 'A' WHERE id = 2;
UPDATE employees SET seat_code = 'B' WHERE id = 1;
COMMIT;
~~~

The placeholder must satisfy CHECK/length/UNIQUE constraints and not collide with other concurrent sessions. This is purely SQL illustration; a JPA application needing exact ordering must design explicit flush steps or appropriate native SQL, rather than calling three setters and trusting the provider to emit three intermediate UPDATEs in order.

## 15. Hibernate ActionQueue: example of provider SQL ordering

Hibernate is a popular JPA provider. It uses an internal mechanism commonly called **ActionQueue** to collect actions to execute at flush, such as:

- Inserting new entities.
- Updating dirty entities.
- Deleting entities.
- Handling orphan removal.
- Modifying collection memberships or join table rows.

The queue can execute **action groups in an internal order** rather than the order Java statements were called. Across Hibernate versions, groups of inserts, updates, collection actions, and deletes are ordered to serve execution, batching, and constraints.

**Distinguish knowledge scope:**

1. The concept that flush synchronizes state and SQL need not follow call order is a **core principle when using JPA**.
2. The `ActionQueue` structure name and exact ordering of action groups are **Hibernate implementation details**, not a portable JPA API.
3. Exact ordering can change across Hibernate versions, mappings, ID generators, cascades, and configurations.
4. Do not write domain code relying on a fixed rule like "Hibernate always INSERTs all entities before DELETing any entity" in all cases.

### Why reorder?

Providers can optimize:

- **JDBC batching**: grouping multiple INSERTs or UPDATEs with similar SQL shapes.
- **Foreign key dependencies**: attempting to handle links needing a specific order.
- **Collection table operations**: removing/adding link rows for collections.
- **Dirty checking**: emitting UPDATE once final state is determined.

These decisions reduce round-trips and protect some consistency, yet they do not guarantee resolving every **unique constraint**, cyclic FK, or application-level "replace entity with new identity" semantic.

## 16. JDBC batching means one call does not equal one SQL transmission

With proper batching configuration, the provider can send multiple identically structured statements via a JDBC batch. Example:

~~~java
for (int i = 0; i < 100; i++) {
    em.persist(new InventoryItem("SKU-" + i));
}
~~~

At the Java level there are 100 `persist()` calls. At the logical SQL level 100 INSERTs may be needed. However:

- The provider may accumulate pending INSERTs.
- The driver may execute them as one or more JDBC batches.
- Logs may display prepared statements and batches differently from actual network round-trips.
- Some databases/drivers may rewrite batches into multi-row INSERTs.
- SQL may be reordered to group by entity/table.

**Number of Java calls, logical SQL statements, JDBC batches, and network round-trips are four different numbers.**

### 16.1. Illustrative Hibernate configuration

Provider-specific properties example:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

These properties are **not part of standard JPA**, and actual effectiveness depends on Hibernate, JDBC driver, dialect, SQL type, and ID strategy.

- `hibernate.jdbc.batch_size` requests batching up to an appropriate size.
- `hibernate.order_inserts` can sort INSERTs by entity type/PK, increasing batching opportunities.
- `hibernate.order_updates` can sort UPDATEs for batching and in some workloads reduce lock contention, though it also alters SQL execution order.

### 16.2. IDENTITY often limits batch INSERTs

If every INSERT must finish to return an ID, insert batching opportunities as used by Hibernate can be restricted. Using SEQUENCE with suitable allocation often increases batching opportunities, though you should not switch generators solely for batching if the system has other ID or DBMS constraints.

### 16.3. What effect does ordering for batching have?

Suppose:

~~~java
em.persist(order1);
em.persist(customer1);
em.persist(order2);
em.persist(customer2);
~~~

One provider may process inserts by dependency; a batching provider may group inserts by table. **Do not treat method call order in a loop as a guarantee of row lock order or generated ID order**.

When ordering is a **business invariant**, design clear models, transactions, and constraints instead of tweaking `order_inserts` to "see if the error goes away".

## 17. `flush()` is a synchronization boundary, not "flush one entity"

JPA provides:

~~~java
em.flush();
~~~

Its meaning is requesting the provider to **synchronize pending changes of the persistence context** to the database per rules. It takes no entity parameter and does not promise to affect only one object.

Example:

~~~java
Product a = em.find(Product.class, 101L);
Product b = em.find(Product.class, 102L);

a.changePrice(new BigDecimal("100.00"));
b.changePrice(new BigDecimal("200.00"));

em.flush();
~~~

The provider can execute both UPDATEs in that synchronization pass, even if the programmer only "wanted to flush a".

### Creating meaningful boundaries

~~~java
em.remove(oldEntity);
em.flush();              // Earlier group of changes synchronized.
em.persist(replacement);
em.flush();              // Subsequent group of changes synchronized.
~~~

If other pending operations existed before the first flush, they may be synchronized too. Keep a **clean unit of work, avoiding mixing unrelated tasks** in the same persistence context.

### Flush does not commit

After flush, SQL has been executed by the DB within the current transaction, yet can still be rolled back. Other transactions do not necessarily see results until commit, depending on isolation.

~~~text
Java call order:   remove  -> flush -> persist -> flush -> commit
SQL boundary:      DELETE ...       INSERT ...        COMMIT
Visibility:        uncommitted      uncommitted       committed
~~~

If the INSERT fails, rollback cancels the previously flushed DELETE as well. This is the difference between **controlling SQL execution order** and **completing a transaction**.

## 18. `FlushModeType.AUTO`: queries can cause SQL to run early

If a managed entity has been modified:

~~~java
Product p = em.find(Product.class, 101L);
p.changePrice(new BigDecimal("249000.00"));
~~~

and code then executes a JPQL query:

~~~java
List<Product> expensive = em.createQuery(
        "SELECT p FROM Product p WHERE p.price >= :min",
        Product.class)
    .setParameter("min", new BigDecimal("240000.00"))
    .getResultList();
~~~

With `FlushModeType.AUTO`, the provider must ensure pending changes that could affect the query result are reflected per JPA rules; a common approach is **flushing before the query**.

Thus, the actual sequence may be:

~~~text
Java:
  1. changePrice(249000)
  2. createQuery(...).getResultList()
  3. em.persist(other)
  4. commit()

SQL (one possibility):
  UPDATE products ...          <-- Flushed because query needs consistent data.
  SELECT ... FROM products ...
  INSERT ... other ...         <-- After persist or at commit.
  COMMIT
~~~

**Do not assume all write SQL happens only at `commit()`**, because a SELECT/JPQL query can cause the provider to flush beforehand.

### 18.1. `FlushModeType.COMMIT`

If you set:

~~~java
em.setFlushMode(FlushModeType.COMMIT);
~~~

the provider can defer many changes until commit; the effect of pending changes on query results prior to commit is **not strictly specified like AUTO**.

This does not mean:

- No write SQL will run before commit.
- IDENTITY cannot cause early INSERTs.
- Every native query is guaranteed not to flush.
- Queries in the same transaction always see the latest managed object state.

Using `COMMIT` requires understanding the business read–write flow; do not switch modes just to "stop JPA from reordering SQL".

### 18.2. Flush mode on a query

JPA also allows setting flush mode on an individual query where supported, such as:

~~~java
query.setFlushMode(FlushModeType.COMMIT);
~~~

This applies flush semantics for that query; it does not redefine the ordering of pending INSERT/UPDATE/DELETE statements in general.

## 19. Native SQL and bulk JPQL have distinct ordering behavior

Not all SQL in a transaction originates from entity dirty checking.

### 19.1. Bulk UPDATE/DELETE

~~~java
int updated = em.createQuery(
        "UPDATE Product p SET p.active = false "
      + "WHERE p.discontinued = true")
    .executeUpdate();
~~~

Assuming `Product` actually has mapped `active` and `discontinued` fields (the snippet merely illustrates JPQL form), this is a **bulk query** sent directly to the DB upon invocation, not a series of `setActive(false)` calls on each managed entity.

Consequences:

- SQL executes inside the transaction when `executeUpdate()` is called per query semantics.
- Previously loaded managed entities do not automatically have those field values updated.
- Other pending dirty changes may flush before the bulk query depending on flush mode/provider.
- Managed changes still pending after the bulk operation may overwrite bulk results if uncoordinated.
- Bulk updates do not automatically increment/check `@Version` per entity like normal dirty checking.

### 19.2. Coordinating with the persistence context

An intentional sequence:

~~~java
em.flush(); // Synchronize pending managed changes before bulk.

int affected = em.createQuery(
        "UPDATE Product p "
      + "SET p.status = :status "
      + "WHERE p.price = :price")
    .setParameter("status", "INACTIVE")
    .setParameter("price", new BigDecimal("0.00"))
    .executeUpdate();

em.clear(); // Discard managed instances that may now be stale.
~~~

This example assumes `Product` has `status` and `price` declared on a corresponding entity; the snippet simply illustrates flush–bulk–clear ordering. `clear()` detaches all managed entities in the context, so only use it when subsequent code **does not need to keep tracking old instances**.

### 19.3. Native SQL

~~~java
em.createNativeQuery(
        "UPDATE orders SET order_code = ? WHERE id = ?")
    .setParameter(1, "ORD-2027-NEW")
    .setParameter(2, orderId)
    .executeUpdate();
~~~

A native UPDATE is a direct SQL operation; it bypasses dirty checking on `PurchaseOrder.orderCode`. A managed instance may still retain the old code in RAM. Whether the provider flushes before native queries and how it manages context synchronization can vary by version/API.

To control ordering transparently, `flush()` before native SQL and then `refresh()` or `clear()` affected state as needed. Do not use native SQL to bypass ownership/constraints expecting JPA to automatically track everything.

## 20. Query timing vs. `find()` differs

When calling:

~~~java
PurchaseOrder a = em.find(PurchaseOrder.class, 10L);
PurchaseOrder b = em.find(PurchaseOrder.class, 10L);
~~~

within the same persistence context, JPA usually returns the **same managed instance**, and the second call needs no new SQL SELECT.

By contrast, a JPQL query filtering by another field must typically send new SQL; depending on flush mode, the query may also trigger an earlier flush.

Therefore:

| Call | Necessarily emits SQL? | Related to SQL order? |
| --- | --- | --- |
| `find()` on unmanaged entity | Usually needs a read, barring matching cache/hints | May emit SELECT |
| `find()` same managed identity | Usually uses existing instance | Not necessarily SELECT |
| Getter for loaded basic field | No separate SQL needed | Reads RAM |
| Getter for unloaded lazy association | May trigger SELECT | SELECT runs upon access |
| JPQL query | Usually needs query execution | May flush pending changes beforehand |
| `persist()` | May defer or INSERT early | Depends on ID/mapping |
| `remove()` | Usually marks removed first | DELETE may wait until flush |
| `flush()` | May emit multiple DML statements | Synchronizes context, does not commit |

**Reading SQL logs by looking only at Java line order is insufficient.** You must know whether entities are managed or lazy-loaded, how queries interact with flush mode, and where transaction boundaries lie.

## 21. DELETE order and collections/join tables

A `@ManyToMany` relationship between `UserAccount` and `Role` often has a table:

~~~sql
CREATE TABLE user_roles (
    user_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,
    PRIMARY KEY (user_id, role_id),
    FOREIGN KEY (user_id) REFERENCES user_accounts(id),
    FOREIGN KEY (role_id) REFERENCES roles(id)
);
~~~

When removing a role from a user:

~~~java
user.getRoles().remove(role);
~~~

if this collection is the **owning side** of the relationship, the provider schedules deleting a row in `user_roles`. It **does not necessarily send DELETE right at the collection `remove` line**.

When deleting a user, rows in `user_roles` must be handled appropriately before or alongside deleting the user row if the FK lacks a matching DB cascade mechanism. SQL may look like:

~~~sql
DELETE FROM user_roles WHERE user_id = ?;
DELETE FROM user_accounts WHERE id = ?;
~~~

Yet JPA cascades and DB `ON DELETE CASCADE` are distinct. Do not casually add `CascadeType.REMOVE` to `@ManyToMany`: deleting a user **should not delete a `Role`** still used by other users.

### 21.1. A dirty collection does not imply updating the owner entity

Adding a role may simply insert a row into the join table without updating the `user_accounts` row. Some providers still increment the owner's version under certain collection-tracking settings, so do not assume every collection modification shares the same SQL shape.

### 21.2. Bidirectional relationships

Modifying the inverse `mappedBy` side without updating the owning side may emit no link SQL at all. That is a **mapping ownership** issue, not a "wrong flush order" bug. Before investigating ActionQueue, verify the application updates the side governing the FK/join table.

## 22. Database constraints ultimately decide which SQL is accepted

While the provider orders SQL, the DBMS enforces constraints:

| Constraint | When a violation arises | Relation to SQL order |
| --- | --- | --- |
| `FOREIGN KEY` | Child references nonexistent parent or parent deleted while children remain | INSERT/DELETE depend on order and cascade |
| `UNIQUE` | Two rows share the same business key at check time | New INSERT before old DELETE can fail |
| `NOT NULL` | An UPDATE/INSERT supplies an invalid NULL value | Flushing an intermediate NULL state can fail |
| `CHECK` | Value fails rule expression | Intermediate SQL—even if "fixed later"—can be blocked |
| `PRIMARY KEY` | Same identity appears multiple times | Deleting/creating same PK needs context identity and DB handling |
| `@Version` / optimistic lock | UPDATE with stale version no longer matches | Concurrent transaction order affects outcome |

Annotations like `@JoinColumn(nullable = false)` or `@Table(uniqueConstraints = ...)` are **JPA metadata**, not proof that the running schema has physical constraints. When schemas are managed via migrations, constraints must be created and maintained in the DB.

### 22.1. Deferrable constraints can change check timing

Some DBMSs such as PostgreSQL allow declaring certain FK/UNIQUE constraints as **DEFERRABLE** to postpone checking until the end of the transaction when properly configured.

Illustrative example:

~~~sql
CREATE TABLE numbered_slots (
    id BIGINT PRIMARY KEY,
    slot_number INTEGER NOT NULL,
    CONSTRAINT uq_slot_number
        UNIQUE (slot_number)
        DEFERRABLE INITIALLY DEFERRED
);
~~~

When a constraint is genuinely deferred, UPDATEs temporarily creating duplicates can succeed inside the transaction as long as the final state at check time satisfies UNIQUE. However:

- Syntax and supported constraint types **depend on the DBMS**.
- Not every unique index/constraint is deferrable.
- Errors may only appear at COMMIT if the final state is invalid.
- JPA provides no portable way to make all constraints deferred.
- This strategy requires coordinating migrations, transactions, and exception handling.

**Do not use "the DB might defer it" as an excuse to ignore SQL ordering in systems without intentionally designed deferrable constraints.**

## 23. DB triggers and cascades can generate extra SQL beyond JPA calls

An entity INSERT can fire a database trigger:

~~~sql
INSERT INTO orders (...);
-- A DB trigger may additionally insert into audit_log.
~~~

From the application side, we only see `persist(order)`; in the database, additional actions may run:

- Triggers inserting audit records.
- Triggers modifying summary columns.
- FK `ON DELETE CASCADE` deleting child rows.
- Computed/generated columns changing values.
- Stored procedures modifying multiple tables.

Therefore, **provider-emitted SQL** is not necessarily the totality of physical changes performed by the database. When investigating why a row appeared or vanished, inspect triggers, constraints, and other SQL actors.

### 23.1. Triggers do not immediately update Java objects

If a trigger generates `updated_at` or modifies a code, the managed entity may keep stale state until the provider reads generated values or the application calls `refresh()`.

This is the difference between **SQL order and in-RAM state**. When DB-generated data is needed inside the same transaction, ensure INSERT/UPDATE has flushed and then reload in a controlled manner.

## 24. Transaction commit is a different milestone from SQL execution

Note the sequence:

~~~text
BEGIN
  Java: em.remove(old)
  Java: em.flush()
  DB:   DELETE old row

  Java: em.persist(new)
  DB:   INSERT new row  (possibly at persist or flush)

  Java: tx.commit()
  DB:   COMMIT
END
~~~

Between DELETE and COMMIT, the **current transaction** can see the old row deleted. Other transactions normally do not see uncommitted changes under isolation modes disallowing dirty reads.

If the subsequent INSERT violates UNIQUE/FK, the transaction must roll back:

~~~text
BEGIN
DELETE old      -- executed
INSERT new      -- failed
ROLLBACK        -- DELETE old is also undone
~~~

Do not confuse:

- *Executed SQL* = the DB has run the statement in the transaction.
- *Committed SQL effect* = the transaction has been confirmed.
- *Visible to another transaction* = depends on isolation, snapshots, and caches.

Success of `flush()` does not promise `commit()` will succeed. Deferred constraints, deadlocks, connection failures, or serialization errors can still happen at commit.

## 25. Concurrency: two transactions can interleave execution order

Even when SQL ordering **inside one transaction** is clear, two concurrent transactions can interleave:

~~~text
Transaction T1                      Transaction T2
--------------------------------    --------------------------------
BEGIN                               BEGIN
SELECT account email=...            SELECT account email=...
-> not found                        -> not found
INSERT email=x@example.com          INSERT email=x@example.com
COMMIT                              -> waits or fails UNIQUE
                                    ROLLBACK
~~~

Java line order in T1 does not control T2's SQL timing. A UNIQUE constraint protects data integrity; the application must handle conflicts and perform controlled retries if business rules allow.

### 25.1. Optimistic locking

For an entity with:

~~~java
@Version
private Long version;
~~~

the provider typically updates with a condition on the old version:

~~~sql
UPDATE products
SET price = ?, version = ?
WHERE id = ? AND version = ?;
~~~

When another transaction has changed the version, the update matches zero rows and triggers an optimistic locking exception. **Dirty checking and SQL order** do not solve lost updates on their own; `@Version` is a separate check mechanism.

### 25.2. Locking and deadlocks

Across multiple rows, two transactions acquiring locks in different orders can deadlock. Consistent statement ordering sometimes lowers deadlock likelihood, though you must choose appropriate locking/isolation strategies rather than merely reordering setters.

Example:

~~~java
Product p = em.find(
        Product.class,
        productId,
        LockModeType.PESSIMISTIC_WRITE);
~~~

This snippet requires importing `LockModeType` and an appropriate transaction. Pessimistic locking can make other transactions wait, yet does not make JPA auto-commit or auto-refresh entities in other contexts.

## 26. Where do exceptions occur when SQL ordering causes errors?

Suppose a new insert violates UNIQUE. The error may surface:

- Right at `persist()`, if the provider must INSERT early due to IDENTITY or other circumstances.
- At `flush()` when pending SQL is emitted.
- When a JPQL query triggers a flush under `AUTO`.
- At `commit()` if flushing occurs at commit or the DB has deferred constraints.

Example of a `RESOURCE_LOCAL` transaction:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Account old = em.find(Account.class, oldId);
    em.remove(old);
    em.flush();

    Account replacement = new Account(oldEmail);
    em.persist(replacement);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

The example assumes `Account` has a matching table/email mapping and constructor, and `oldId` / `oldEmail` are valid known values; it illustrates transaction handling sequence.

### Do not continue a failed transaction

After the database rejects SQL due to a constraint or the provider reports a persistence error, the transaction may be marked rollback-only or the connection may require rollback. Never do:

~~~java
try {
    em.flush();
} catch (Exception ex) {
    // Ignore and try em.persist(...) again in the old transaction.
}
~~~

Roll back and create a fresh unit of work if you want to retry. Only retry when you understand the error and ensure the operation is idempotent or safely repeatable.

## 27. Spring Data JPA: `save()` and `saveAndFlush()`

In Spring Data JPA applications, you commonly see:

~~~java
repository.save(entity);
~~~

or:

~~~java
repository.saveAndFlush(entity);
~~~

These are **Spring Data APIs**, not standard methods on `EntityManager`.

General meaning:

- `save()` uses appropriate persistence operations based on entity state per repository implementation; it is not a promise that SQL has committed before returning.
- `saveAndFlush()` requests saving and synchronizing pending changes via flush, yet **is not an independent commit** if the current transaction remains open.
- Spring `@Transactional` defines transaction boundaries per configuration; calling two repository methods inside a larger transaction can still share one persistence context.

Example:

~~~java
@Transactional
public void replaceAccount(Long id, String email) {
    accountRepository.deleteById(id);
    accountRepository.flush();
    accountRepository.save(new Account(email));
}
~~~

This code simply illustrates deliberately creating a synchronization boundary when the repository supports `flush()`. Behavior of `deleteById` also depends on entity existence, state, and implementation. If the DB has other FKs or pending operations, `flush()` can still fail.

### Do not treat `save()` as "write exactly one INSERT"

A repository can use `persist` or `merge` depending on entity state/newness. A single save call can trigger cascades, insert/update multiple entities, or emit no SQL if there are no dirty changes. Understand actual behavior rather than treating the method name as a predetermined SQL statement.

## 28. `@PrePersist`, `@PreUpdate`, and callbacks do not represent the full SQL schedule

JPA supports lifecycle callbacks:

~~~java
@PrePersist
void beforePersist() {
    // Assign business values before insert.
}

@PreUpdate
void beforeUpdate() {
    // Execute permitted logic in callback.
}
~~~

However:

- `@PrePersist` relates to the entity's persist lifecycle; **it does not mean INSERT ran immediately after the callback**.
- `@PreUpdate` relates to the update process; it is not a callback fired every time a setter is invoked.
- Callback order across multiple different entities is not an API governing transaction-wide SQL order.
- Callbacks restrict allowed operations; do not call `EntityManager` to manage transactions or run complex queries arbitrarily inside callbacks.
- Bulk JPQL UPDATE/DELETEs do not invoke per-entity callbacks like regular managed updates do.

If the domain needs an exact ordered event stream, use an appropriate event model, transaction, and persistence mechanism instead of treating logged `@PrePersist` order as proof of INSERT order.

## 29. Observing actual SQL: look at the right source

To investigate SQL order, inspect **actual statements executed by the provider/driver/DBMS**, not just source code.

### 29.1. Provider SQL logging

With Hibernate in development, enable logging to trace SQL statements and bind parameters according to your version's configuration:

~~~properties
hibernate.show_sql=true
hibernate.format_sql=true
~~~

Exact logger configuration differs by Hibernate and logging framework. `show_sql` lets you see SQL, though it is not a full transaction tracer and can produce noisy logs.

When reading logs, track:

- Transaction/request identifier.
- Timing of important method calls.
- Entity identity or business key.
- SQL and bind parameters (in a safe environment, without exposing sensitive data).
- Flush, commit, and rollback milestones.
- JDBC batching details when needed.

Do not log passwords, tokens, personal data, or secrets into public logs just to debug SQL.

### 29.2. JDBC proxies or database logs

Tools like datasource proxies/P6Spy or DBMS-side logs let you observe statements at a lower layer. Distinguish between:

- SQL generated at the provider.
- Prepared statements added to a JDBC batch.
- Batches executed by the driver.
- Actual SQL received by the DBMS and triggers/cascades run by the DBMS.

One SQL log line in the ORM **does not necessarily correspond to one network round-trip**. If the driver rewrites batches, displayed statements and DB-received operations may differ.

### 29.3. Using timestamped/tagged logs

Example:

~~~text
[TX-42] begin
[TX-42] Java: em.remove(account10)
[TX-42] Java: em.persist(accountReplacement)
[TX-42] Java: em.flush()
[TX-42] SQL: INSERT INTO accounts ...
[TX-42] SQL error: duplicate key ...
[TX-42] rollback
~~~

This log proves the exact SQL order **in that specific run**, not that every run across every provider shares the same order. Account for context, DBMS, version, and configuration before drawing conclusions.

## 30. Testing flush behavior and constraints

When code relies on SQL ordering to satisfy FK/UNIQUE constraints, **integration tests against a real database or an engine matching production** are far more reliable than unit tests mocking EntityManager.

### 30.1. Testing delete-then-create with the same business key

Suppose an account has a unique email; an integration test can:

1. Create the old account and commit.
2. Open a new transaction and find the old account.
3. Delete the old account and explicitly `flush()`.
4. Persist the new account with the same email.
5. Commit.
6. Open a fresh context, verify only one account has that email, and verify the ID changed as required.

Expected assertions must verify **committed state**, not just setter counts or objects sitting in the persistence context.

### 30.2. Testing parent–child dependencies

1. Create an order and items with appropriate cascades.
2. Flush/commit.
3. Use SQL or a fresh context to verify FK `order_items.order_id`.
4. Delete the order per the designed lifecycle policy.
5. Verify no orphaned FKs remain in the DB.

If mapping gets the owning side wrong or lacks cascades, the error lies in state/cascade rather than SQL order.

### 30.3. Testing concurrent inserts

Two transactions attempt to INSERT the same business key. Tests must handle DB locking/unique violations cleanly and assert the final invariant that **the DB contains no duplicate records**, rather than assuming a specific thread interleaving across all machines.

### 30.4. Do not over-constrain SQL order in tests when not a business requirement

Do not write tests asserting "Hibernate must issue the 3rd INSERT before the 4th DELETE" if the application does not deliberately rely on implementation details. Test invariants:

- No orphaned FKs.
- Business keys remain unique.
- Transaction rollbacks leave no partial data.
- Entity replacement succeeds per expected semantics.
- Version conflicts are handled.

When truly relying on a specific flush sequence, write an integration test verifying the `flush()` boundary or chosen SQL/constraint strategy and document the provider/DBMS dependency.

## 31. Common misconceptions

| Misconception | Why is it wrong? | Accurate understanding |
| --- | --- | --- |
| "Java calls `remove` before `persist`, so SQL DELETEs before INSERT." | Provider can reorder actions at flush | Only `flush()` at an appropriate boundary can separate synchronization passes, subject to constraints |
| "Setters always emit UPDATE." | Dirty checking may defer or find no net change | Setters modify RAM; SQL depends on managed state and flush |
| "`persist()` always waits until commit to INSERT." | IDENTITY and other cases can INSERT early | INSERT timing depends on generator/provider |
| "Having an ID means the row committed." | IDs can be allocated before INSERT or before commit | IDs and committed state are distinct |
| "Flush is commit." | Flush only synchronizes SQL inside a transaction | Only commit confirms the transaction |
| "JPA resolves every FK automatically if cascade is used." | Cascade does not replace correct mapping/constraints | Design owning sides, FKs, and lifecycles clearly |
| "`List` collection determines INSERT and SELECT order." | SQL does not guarantee row order | Use a position column / `ORDER BY` when needed |
| "With `@OrderBy`, provider writes in that order." | `@OrderBy` mainly controls read ordering | Do not use it to govern DML scheduling |
| "Flush only synchronizes the entity just modified." | `em.flush()` synchronizes the context | Consider all pending changes |
| "SQL UPDATE log means DB committed." | UPDATE may be inside an uncommitted transaction | Track commit/rollback |
| "Just adding flush fixes all UNIQUE violations." | Constraints, other FKs, and concurrency can still block | Pick the right business semantics and SQL boundaries |
| "Enabling batching forces INSERTs in code order." | Batch/`order_inserts` can group/reorder | Do not use batching to dictate business ordering |
| "JPA cascade and ON DELETE CASCADE are the same." | One is provider-side, the other is DBMS-side | Understand both separate mechanisms |
| "Bulk JPQL UPDATE syncs all managed entities." | Bulk modifies DB directly; context can become stale | Flush before; clear/refresh after when appropriate |
| "An error at commit definitely originated at commit." | Pending SQL may execute at query/flush earlier | Inspect the full timeline |
| "One Hibernate version proves JPA's SQL schedule." | ActionQueue is a provider detail | Avoid non-portable dependencies |

## 32. Design checklist when SQL order matters

When hitting FK, UNIQUE, or "out-of-order" SQL issues, clarify:

1. **Identify the failing constraint.** UNIQUE, FK, NOT NULL, CHECK, PK, or optimistic version?
2. **Identify existing rows.** Does the DB have an old row or referencing children?
3. **Identify object states.** Which entities are new, managed, dirty, detached, removed?
4. **Read mappings and owning sides.** Which table holds the FK; how are cascades/orphan removal configured?
5. **Identify ID allocation strategy.** IDENTITY, SEQUENCE, or app-assigned IDs?
6. **Identify flush mode and query boundaries.** Are there AUTO-flushing queries or native SQL in between?
7. **Observe actual SQL.** Log provider/JDBC/DB statements with transaction IDs and safe bind values.
8. **Check batching/ordering settings.** Are provider-specific groupings changing statement schedules?
9. **Clarify business semantics.** Do you truly need to delete the old row and insert a new one, or simply UPDATE?
10. **Choose explicit synchronization boundaries.** If DELETE must precede INSERT, consider remove–flush–persist, accounting for other constraints and pending changes.
11. **Check transaction concurrency.** Single-threaded success is not sufficient for production.
12. **Test committed state.** Use a fresh context/transaction and a realistic database.

### A short decision tree

~~~text
Seeing SQL differ from code order?
            |
            v
Is there a data integrity error?
    |                       |
   No                      Yes
    |                       |
    v                       v
Just log order differs? Which constraint?
    |                       |
    v                       v
Avoid depending        UNIQUE / FK / NOT NULL / Version
on SQL order                |
                            v
                  Are mapping & business logic valid?
                            |
                     +------+------+
                     |             |
                    No            Yes
                     |             |
                     v             v
                Fix mapping    Choose UPDATE,
                /ownership     flush boundary,
                               transaction/locking,
                               or suitable DB constraint
~~~

The first thing to fix is rarely "forcing Hibernate to run DELETE first"—it is whether **the data model and operation semantics match the domain**.

## 33. Practice exercises

### Exercise 1 — Calls and INSERTs

An entity uses `GenerationType.SEQUENCE`:

~~~java
em.persist(a);
em.persist(b);
em.persist(c);
~~~

Can you conclude exactly three INSERTs ran immediately after the last line?

**Hint:** No. The provider may allocate IDs early, wait until flush to INSERT, and batch them.

### Exercise 2 — IDENTITY

An entity uses `GenerationType.IDENTITY`. Why might an INSERT appear right after `persist()` even without calling flush?

**Hint:** The provider may need INSERT to retrieve the ID from the database. That is not a commit.

### Exercise 3 — Delete old, add new, UNIQUE violation

Old and new accounts share the same email. Code calls `remove(old)` then `persist(new)`. The DB reports a duplicate email. Must the bug be a missing `remove` call?

**Hint:** No. The delete may still be pending while insert runs first. If a truly new entity is needed, consider remove–flush–persist inside an appropriate transaction.

### Exercise 4 — Parent–child FK

A new order references a new unpersisted customer; the mapping lacks `PERSIST` cascade. Why can calling `em.persist(order)` fail?

**Hint:** The transient customer lacks a persisted identity/row and the FK is required. Persist the parent explicitly or configure an appropriate lifecycle cascade.

### Exercise 5 — List collection

Two `OrderItem`s are added to a `List` in order A then B. Can you rely on ascending IDs or SELECT order to assert A always precedes B?

**Hint:** No. SQL does not guarantee row order; use an explicit position field or `ORDER BY`.

### Exercise 6 — Query-induced flush

After changing a managed Product's price, the application runs a JPQL query filtering by price under flush mode AUTO. Why can UPDATE appear before SELECT without calling `flush()`?

**Hint:** The provider must ensure the query reflects affecting pending changes; flushing before the query is one mechanism.

### Exercise 7 — Swapping two UNIQUE values via UPDATE

Two employees have `seat_code` A and B; setters swap A→B and B→A before flush. Why can this still fail?

**Hint:** The first SQL statement can create an intermediate UNIQUE collision. Use a valid swap strategy or deferrable constraints where supported by the DBMS.

### Exercise 8 — Batching

With `hibernate.jdbc.batch_size = 50`, the application calls `persist()` 100 times. Can you conclude the driver sends exactly two round-trips with SQL in call order?

**Hint:** No. Batch size configures batching eligibility; SQL shape, ID strategy, driver, and provider determine actual execution.

### Exercise 9 — Bulk update in the same context

An application loads a managed Product and then runs a JPQL bulk UPDATE on the same ID. The getter still returns the old price. Did the bulk UPDATE fail to run?

**Hint:** No. Bulk may have updated the DB while the managed object became stale; use controlled refresh/clear.

### Exercise 10 — `flush()` then rollback

`em.flush()` emitted a DELETE for the old row. Then the new INSERT failed and the transaction rolled back. Is the old row permanently lost?

**Hint:** No. Flush does not commit; rollback undoes the transaction's SQL per the DBMS.

### Exercise 11 — Callbacks

Logs in `@PrePersist` for entity A appear before entity B. Can you assert row A INSERTs before row B?

**Hint:** No. Lifecycle callbacks are not a portable SQL schedule, especially when providers use queues/batching.

### Exercise 12 — Testing the right invariants

A test only asserts that Hibernate emits `DELETE` before `INSERT` on one version. What is more important to test?

**Hint:** After commit, only one business key exists, no FK/UNIQUE violations occur, rollback restores data on failure, and operations remain correct on the project's supported DBMS/provider.

## Conclusion

**Java method call order is not the actual SQL order JPA sends to the database.** `persist()` makes a new entity managed, while INSERT may occur early or at flush. Setters dirty an entity, while UPDATE typically synchronizes per unit of work. `remove()` marks an entity for deletion, while DELETE may wait and be reordered alongside other actions. Cascades, FK dependencies, ID generators, batching, and query-induced flushes make SQL execution schedules diverge from how source code reads.

When SQL ordering affects constraints—especially **UNIQUE constraints during delete-then-create**—you cannot rely solely on calling remove before persist. Design proper business semantics, identify owning sides and constraints, use deliberate `flush()` boundaries when required, and remember flush **is not commit**. Specific mechanisms like Hibernate's ActionQueue and `order_inserts` are provider details, not portable JPA ordering contracts.

A reliable habit is **observing real SQL, inspecting transactions, and verifying data after commit**, rather than inferring from Java line order. Once you grasp the separation between *call order*, *managed state*, *SQL execution order*, and *commit visibility*, you can diagnose and resolve most flush, FK, UNIQUE, batching, and concurrency issues in JPA applications.
