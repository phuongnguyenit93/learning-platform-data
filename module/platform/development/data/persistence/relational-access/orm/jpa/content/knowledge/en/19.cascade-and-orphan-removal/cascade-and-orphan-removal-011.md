# Testing Shared Graphs to Prevent Unintended Data Deletion

In JPA, `cascade` and `orphanRemoval` determine how operations on one entity can propagate to other entities in the **object graph**. These two mechanisms are very convenient when child entities truly belong to the parent's lifecycle. However, if the graph includes **shared entities**, a careless deletion configuration can delete data that other entities still depend on.

For example: two orders have different order lines, yet reference the same product. If one order is deleted, the system must delete that order's lines, **never deleting the product** because the product still belongs to the catalog and is still referenced by other orders.

The lesson **"Testing Shared Graphs to Prevent Unintended Data Deletion"** belongs to the **Cascade and orphanRemoval** chapter in the **Data Persistence Relational Access ORM JPA** topic. The focus is not only knowing how to pick annotations, but also building **integration tests with sufficiently challenging graph structures** to catch wrong deletion cascades, misapplied orphan removal, and bugs masked by the persistence context.

After this lesson, learners can:

- Identify which entities **own lifecycles** and which are merely **referenced or shared**.
- Distinguish deleting a root entity, deleting a child entity, and merely removing a link.
- Build fixtures with at least **two roots sharing one target** to test the impact of `CascadeType.REMOVE`, `CascadeType.ALL`, and `orphanRemoval`.
- Write integration tests asserting both **data that must be deleted** and **data that must survive**.
- Use `flush()`, `clear()`, fresh transactions, and verification queries so the first-level cache does not mislead results.
- Test rollback boundaries, database constraints, concurrent access, and future mapping changes.

Examples use Jakarta Persistence (`jakarta.persistence`), Java 17+, and JUnit Jupiter (JUnit 5). Code snippets are design patterns meant to fit into a project with an appropriate persistence unit, migrations, and test database.

## 1. Core problem: linking does not mean lifecycle ownership

Consider two types of relationships:

1. **Order – order line:** each `OrderLine` belongs to one `PurchaseOrder`. Deleting an order may need to delete its lines. An order line removed from an order can be deleted via `orphanRemoval = true`.
2. **Order line – product:** each `OrderLine` references a `Product` from the shared catalog. Deleting an order line **must not delete Product** because the product can be used by many lines across other orders.

Illustrative graph:

```text
  PurchaseOrder A                         PurchaseOrder B
        │                                        │
        │ owns order lines                       │ owns order lines
        ▼                                        ▼
    OrderLine A1                              OrderLine B1
        │                                        │
        └───────────────┐         ┌──────────────┘
                        ▼         ▼
                      Product P
                   (shared entity)


  PurchaseOrder A
        │
        ▼
    OrderLine A2
        │
        ▼
     Product Q
  (other product)
```

When deleting `PurchaseOrder A`, the desired business outcome:

```text
DELETED:
  PurchaseOrder A
  OrderLine A1
  OrderLine A2

MUST SURVIVE:
  PurchaseOrder B
  OrderLine B1
  Product P
  Product Q
```

In particular, **Product Q must still survive even when no order line references it after A is deleted**. Having no remaining OrderLine references does not turn Product into a child entity belonging to Order's lifecycle.

That Product Q case helps a test catch an erroneous deletion that foreign keys do not necessarily block: if no other row references Q, a wrong REMOVE cascade can delete Q completely without any DB error.

### Important rule

**Cascade REMOVE and orphan removal must follow lifecycle ownership, not simply follow JPA relationship direction or the fact that one entity holds a reference to another.**

An entity having a `product` field does not mean it has the right to delete Product. An entity being the foreign key owning side also does not mean it is the lifecycle owner of the target.

## 2. Distinguishing cascade and orphanRemoval

### Cascade: propagating EntityManager operations

An association can declare:

```java
@OneToMany(
    mappedBy = "order",
    cascade = {CascadeType.PERSIST, CascadeType.REMOVE}
)
private List<OrderLine> lines = new ArrayList<>();
```

This lets `persist(order)` propagate persist to `OrderLine`s; `remove(order)` propagates remove to related lines.

Common standard cascades:

| Cascade | Core effect | Business question |
| --- | --- | --- |
| `PERSIST` | Propagates persist operation | When creating parent, auto-create children? |
| `MERGE` | Propagates merge | Intentionally synchronizing detached graph? |
| `REMOVE` | Propagates remove | Does deleting parent permit deleting target? |
| `REFRESH` | Propagates refresh | Refreshing related entity state? |
| `DETACH` | Propagates detach | Detaching related entities from context? |
| `ALL` | Includes all standard cascades | Truly want **every** operation including REMOVE to propagate? |

For shared entities, be especially careful with `REMOVE` and `ALL`.

### Orphan removal: deleting child entities removed from an owning relationship

`orphanRemoval = true` is supported on `@OneToOne` and `@OneToMany` under JPA semantics.

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

If a persistent `OrderLine` is removed from the owning relationship, it can be deleted when the provider synchronizes the persistence context. This is not `CascadeType.REMOVE`: orphan removal can occur **when removing a child from the relationship without deleting the parent**.

Two cases:

```java
em.remove(order);       // Delete parent: cascade REMOVE if declared.
order.removeLine(line); // Remove child: orphanRemoval handles line if declared.
```

When using `orphanRemoval = true`, JPA also carries semantics to delete targets when the root is removed on an appropriate owning relationship. Still, to express order-line lifecycles clearly across different operations, the examples below use explicit configurations and test the required behaviors.

### Comparison by operation

| Operation | Cascade REMOVE | orphanRemoval |
| --- | --- | --- |
| `em.remove(order)` | Can propagate remove to OrderLines | Mechanism deleting association-dependent targets; ownership semantics |
| `order.removeLine(line)` while order lives | Does not auto-trigger just from removing one element | Can delete orphaned OrderLine |
| Remove reference to shared Product | Must not delete Product | Must not use orphanRemoval on shared Product |
| Delete root whose target is used by another root | Risk of deleting target by mistake | Risk if model mistakes shared target for owned child |

**Do not apply orphan removal merely because a collection has "children" in its name.** Ask whether an entity removed from the collection must genuinely end its lifecycle.

## 3. Classifying graph edges before writing tests

A model becomes easy to test when each edge is classified by semantics.

| Edge | Cardinality | Lifecycle ownership | Suggested configuration | On remove/delete |
| --- | --- | --- | --- | --- |
| `PurchaseOrder → OrderLine` | OneToMany | Order owns order lines | Cascade PERSIST/REMOVE, orphanRemoval true when fitting | Delete lines belonging to Order |
| `OrderLine → Product` | ManyToOne | No: Product is independent | No REMOVE/ALL cascade | Only remove reference/line; keep Product |
| `Playlist ↔ Song` | ManyToMany | Song is independent, shared | No REMOVE/ALL cascade to Song | Delete join row; keep Song |
| `Employee → Department` | ManyToOne | Department independent, shared by Employees | No REMOVE cascade | Deleting Employee does not delete Department |
| `Customer → Address` | Model-dependent | Depends on whether Address is independent/shared | Cascade remove only if genuinely exclusive lifecycle | Design per actual ownership |
| `Account → Profile` | OneToOne | Can be dependent or independent | Evaluate business rules | Do not infer from OneToOne that orphan removal is always needed |

Especially with ManyToOne and ManyToMany, applying `CascadeType.REMOVE` may be non-portable under JPA rules and risks accidentally deleting shared targets. For `@ManyToMany`, default to assuming both sides have independent lifecycles, using cascade only when business rules prove otherwise and the provider/spec permits it.

## 4. Modeling the test with three entity types

The example consists of `Product`, `PurchaseOrder`, and `OrderLine`. Design intent:

- Product is an independently existing catalog item.
- PurchaseOrder owns the lifecycle of OrderLine.
- OrderLine references Product yet does not own Product's lifecycle.
- Many OrderLines can reference the same Product.
- An OrderLine belongs to only one PurchaseOrder.

Illustrative schema:

```sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,

    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id),

    CONSTRAINT fk_lines_product
        FOREIGN KEY (product_id) REFERENCES products(id),

    CONSTRAINT ck_lines_quantity CHECK (quantity > 0)
);
```

`GENERATED BY DEFAULT AS IDENTITY` syntax is illustrative; adjust DDL per dialect for PostgreSQL, MySQL, or other databases. In production projects, constraints can also be managed via independent migrations.

In this schema, foreign keys preserve referential integrity; they **do not express all lifecycle rules**. For example, if only one OrderLine points to Product Q, the database would allow deleting both OrderLine and Product Q even though business rules require keeping Product Q. Therefore, **constraints are necessary but not sufficient: integration tests must assert surviving data**.

## 5. Product entity: independent of OrderLine

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 80)
    private String sku;

    protected Product() {}

    public Product(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku");
        }
        this.sku = sku.trim();
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }
}
```

The `Product` entity does not need an `orderLines` collection just for testing. If reverse navigation is desired, an inverse `@OneToMany(mappedBy = "product")` can be declared, yet **never place cascade REMOVE from Product to OrderLine or vice versa if it violates business lifecycles**.

Product has its own identity and can exist even with zero orders.

## 6. PurchaseOrder entity: owning OrderLine lifecycle

```java
import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @OneToMany(
        mappedBy = "order",
        cascade = {CascadeType.PERSIST, CascadeType.REMOVE},
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(String orderNumber) {
        if (orderNumber == null || orderNumber.isBlank()) {
            throw new IllegalArgumentException("orderNumber");
        }
        this.orderNumber = orderNumber.trim();
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public OrderLine addLine(Product product, int quantity) {
        OrderLine line = new OrderLine(this, product, quantity);
        lines.add(line);
        return line;
    }

    public void removeLine(OrderLine line) {
        if (line != null && lines.remove(line)) {
            line.detachFromOrder();
        }
    }
}
```

Mapping explanation:

- `mappedBy = "order"` points to `OrderLine.order`; `OrderLine` owns the `order_id` foreign key.
- Cascade `PERSIST` allows persisting Order together with new lines.
- Cascade `REMOVE` allows deleting Order together with its lines.
- `orphanRemoval = true` allows removing an OrderLine from Order and deleting that line entity per lifecycle.
- No cascade from Order to Product because there is no direct Order–Product association in this example.

Using `CascadeType.ALL` on Order–OrderLine could also make sense if order lines' lifecycles depend completely on Order, yet the snippet deliberately declares **exact required operations** to prevent unneeded propagation.

## 7. OrderLine entity: referencing shared Product, never cascading deletion to Product

```java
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
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    OrderLine(PurchaseOrder order, Product product, int quantity) {
        if (order == null || product == null) {
            throw new IllegalArgumentException("Missing association");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity");
        }

        this.order = order;
        this.product = product;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public Product getProduct() {
        return product;
    }

    public int getQuantity() {
        return quantity;
    }

    void detachFromOrder() {
        this.order = null;
    }
}
```

Note the lines:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "product_id", nullable = false)
private Product product;
```

**There is no `cascade = CascadeType.REMOVE` and no `cascade = CascadeType.ALL`.**

This decision protects shared Products. Deleting an OrderLine must delete the **order line**, not the **product**.

The `detachFromOrder()` method sets the Java reference to null to synchronize the object graph when removing an order line. Because `order_id` mapping is declared mandatory, this operation must only be used together with the orphan removal workflow to delete the line, not to keep a persistent OrderLine without an Order. Depending on provider and constraints, SQL ordering during orphan deletion must be tested on a real DB; if a provider tries updating the FK to null before DELETE, it will hit an error and mapping/service must be adjusted accordingly.

## 8. Anti-pattern: cascade REMOVE running across a shared edge

The following is very dangerous:

```java
// WRONG regarding lifecycle ownership:
@ManyToOne(
    fetch = FetchType.LAZY,
    cascade = CascadeType.ALL
)
@JoinColumn(name = "product_id")
private Product product;
```

`CascadeType.ALL` includes `REMOVE`. If deleting an OrderLine causes the provider to propagate remove to Product, the system may try deleting the shared product.

Suppose Product P is still referenced by OrderLine B1. If the database has foreign keys, attempting to delete Product P can cause a constraint violation. That saves the data from deletion, yet breaks the order-deletion workflow.

Worse still, Product Q is referenced solely by OrderLine A2. If Order A and A2 are deleted first, a wrong remove cascade can delete Product Q with **no remaining foreign key in the database to block it**, losing a valid product from the catalog.

Thus tests must catch both situations:

1. **Target currently used by another root:** deletion must neither destroy the target nor break other roots.
2. **Target left unreferenced after operation:** target must still survive if it is an entity with an independent lifecycle.

Simply asserting "no foreign key exception" is insufficient. Erroneous deletions can succeed **completely validly in SQL** while being wrong in business terms.

## 9. Why must tests have a genuine shared graph?

An overly simple fixture:

```text
Order A ──► Line A1 ──► Product P
```

cannot prove the shared-product rule. With only one root, a test can pass happy cases—deleting Order, deleting Line, even deleting Product—and commit successfully. If assertions only check Order is gone, the test will **pass green even when Product was wrongly deleted**.

A better fixture:

```text
             Product P (shared)
                 ▲      ▲
                 │      │
Order A ─► Line A1      Line B1 ◄─ Order B
    │
    └────► Line A2 ────► Product Q
                           (no longer used
                            after Order A is deleted)
```

This fixture tests two independent invariants:

- **Invariant A:** Product P must remain because Order B still uses it.
- **Invariant B:** Product Q must also remain because Product does not belong to OrderLine's lifecycle.

At the same time, verify:

- Order A is deleted.
- Lines A1 and A2 are deleted.
- Order B still exists.
- Line B1 still exists.
- B1 still references Product P.

A test with this full set of assertions detects accidental target deletion, lost links, missing cascades, unremoved orphans, or constraint rollbacks.

## 10. Designing fixtures with explicit IDs and isolated data

We create two Orders sharing Product P and another Product Q.

Fixture logic example:

```java
Product shared = new Product("P-SHARED");
Product independent = new Product("P-INDEPENDENT");

PurchaseOrder first = new PurchaseOrder("ORDER-A");
PurchaseOrder second = new PurchaseOrder("ORDER-B");

OrderLine lineA1 = first.addLine(shared, 2);
OrderLine lineA2 = first.addLine(independent, 1);
OrderLine lineB1 = second.addLine(shared, 3);

em.persist(shared);
em.persist(independent);
em.persist(first);
em.persist(second);

// Cascade PERSIST from Order to OrderLine.
// No cascade persist/remove to Product.
```

After flush and commit succeed, the database contains:

| Entity | Hypothetical ID | Link |
| --- | ---: | --- |
| Product P | 100 | Shared |
| Product Q | 200 | Independent |
| Order A | 10 | Has A1 and A2 |
| Order B | 20 | Has B1 |
| Line A1 | 1000 | Order A → Product P |
| Line A2 | 1001 | Order A → Product Q |
| Line B1 | 2000 | Order B → Product P |

IDs are illustrative; real tests must read IDs from entities after persist/flush rather than hardcoding hypothetical IDs.

When tests run in parallel or reuse one database, generate distinct order numbers and SKUs per fixture (e.g., incorporating UUIDs) so tests do not interfere with one another.

An important rule: **the fixture must be committed before starting the deletion under test**, and results must be re-read in a fresh persistence context. If everything sits in one persistence context creating and deleting together, the first-level cache can mask the DB state.

## 11. JUnit integration test skeleton using EntityManagerFactory

The following assumes the project has a test persistence unit named `integration-test`, registered entity mappings, and a prepared test database schema.

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import java.util.UUID;
import java.util.function.Function;

import static org.junit.jupiter.api.Assertions.*;

class SharedGraphDeletionIT {

    private static EntityManagerFactory emf;

    @BeforeAll
    static void openFactory() {
        emf = Persistence.createEntityManagerFactory("integration-test");
    }

    @AfterAll
    static void closeFactory() {
        if (emf != null) {
            emf.close();
        }
    }

    private static <T> T inTransaction(
            Function<EntityManager, T> operation) {

        EntityManager em = emf.createEntityManager();

        try {
            em.getTransaction().begin();
            T result = operation.apply(em);
            em.getTransaction().commit();
            return result;
        } catch (RuntimeException ex) {
            if (em.getTransaction().isActive()) {
                try {
                    em.getTransaction().rollback();
                } catch (RuntimeException rollbackEx) {
                    ex.addSuppressed(rollbackEx);
                }
            }
            throw ex;
        } finally {
            em.close();
        }
    }

    private static <T> T readFresh(
            Function<EntityManager, T> operation) {

        EntityManager em = emf.createEntityManager();

        try {
            return operation.apply(em);
        } finally {
            em.close();
        }
    }

    // Tests and seedGraph() will be added in subsequent sections.
}
```

In Spring/JTA environments, transactions are usually managed by the framework/container instead of calling `em.getTransaction()`. The helpers above only illustrate controlling isolated **resource-local transactions** between data setup and verification steps.

Benefits of giving each stage a fresh `EntityManager`:

1. The fixture is committed before testing deletion.
2. Deletion runs in a separate transaction.
3. Assertions read from a fresh context, not relying on stale managed objects.
4. Exceptions/constraints surfacing at flush or commit are observed.
5. Each test can create isolated data with distinct IDs and SKUs.

Never use a shared static `EntityManager` for parallel tests: EntityManager is not a thread-safe resource for concurrent sharing across threads.

## 12. Defining GraphIds and creating a committed fixture

Inside the test class, add a record holding identifiers so managed entities do not span across transactions:

```java
record GraphIds(
    Long orderAId,
    Long orderBId,
    Long sharedProductId,
    Long independentProductId,
    Long lineA1Id,
    Long lineA2Id,
    Long lineB1Id
) {}
```

Fixture creation method:

```java
private GraphIds seedGraph() {
    return inTransaction(em -> {
        String suffix = UUID.randomUUID().toString();

        Product shared =
            new Product("SHARED-" + suffix);
        Product independent =
            new Product("INDEPENDENT-" + suffix);

        em.persist(shared);
        em.persist(independent);

        PurchaseOrder orderA =
            new PurchaseOrder("ORDER-A-" + suffix);
        PurchaseOrder orderB =
            new PurchaseOrder("ORDER-B-" + suffix);

        OrderLine lineA1 = orderA.addLine(shared, 2);
        OrderLine lineA2 = orderA.addLine(independent, 1);
        OrderLine lineB1 = orderB.addLine(shared, 3);

        em.persist(orderA);
        em.persist(orderB);

        // Ensure IDENTITY IDs are generated before closing transaction.
        em.flush();

        return new GraphIds(
            orderA.getId(),
            orderB.getId(),
            shared.getId(),
            independent.getId(),
            lineA1.getId(),
            lineA2.getId(),
            lineB1.getId()
        );
    });
}
```

`em.flush()` here clarifies when identities are assigned and required SQL is synced, though flush itself does not commit. `inTransaction` commits before returning data outside.

Entity objects never escape the helper; tests only receive IDs. This prevents accidentally reusing a detached object from the fixture context.

### SQL to verify the fixture

Direct SQL or JPQL can verify:

```sql
SELECT order_id, product_id, quantity
FROM order_lines
WHERE order_id IN (?, ?);
```

To confirm both Orders share Product P:

```sql
SELECT product_id, COUNT(DISTINCT order_id)
FROM order_lines
GROUP BY product_id
HAVING COUNT(DISTINCT order_id) > 1;
```

The decisive point is that the fixture has **at least one Product used by two different Orders**. Otherwise, the test is not genuinely testing a shared graph.

## 13. Test 1: deleting one root leaves shared targets intact

Goal:

- Delete Order A.
- Both lines belonging to A are deleted.
- Order B and B's line remain.
- Both Product P and Product Q remain.

JUnit test:

```java
@Test
void removingOneOrderDoesNotDeleteSharedProducts() {
    GraphIds ids = seedGraph();

    inTransaction(em -> {
        PurchaseOrder orderA =
            em.find(PurchaseOrder.class, ids.orderAId());

        assertNotNull(orderA);

        em.remove(orderA);
        em.flush();

        return null;
    });

    readFresh(em -> {
        assertNull(
            em.find(PurchaseOrder.class, ids.orderAId())
        );

        assertNotNull(
            em.find(PurchaseOrder.class, ids.orderBId())
        );

        assertNull(
            em.find(OrderLine.class, ids.lineA1Id())
        );
        assertNull(
            em.find(OrderLine.class, ids.lineA2Id())
        );
        assertNotNull(
            em.find(OrderLine.class, ids.lineB1Id())
        );

        assertNotNull(
            em.find(Product.class, ids.sharedProductId())
        );
        assertNotNull(
            em.find(Product.class, ids.independentProductId())
        );

        return null;
    });
}
```

The test has both **deleted** and **not deleted** assertions. If someone accidentally adds cascade REMOVE to `OrderLine.product`, the test can fail because:

- Provider attempts to delete Product P while B1 still references it, causing a foreign key violation; or
- Provider deletes Product Q successfully and `assertNotNull(find(Product Q))` fails; or
- Another configuration mutates the graph unexpectedly.

### Why assert Product Q too?

Suppose we only checked that Product P remained. A DB FK can reject cascading deletion of P because B1 references it. The test would fail, which is good; yet it would miss a stealthier bug: **wrongly deleting a Product with no remaining references without throwing an error**.

Product Q proves **Products are preserved due to independent lifecycles, not merely because another order line happens to hold an FK guard**.

### Do not merely assert no exception

This test is too weak:

```java
assertDoesNotThrow(() -> deleteOrder(orderAId));
```

Because an operation could delete Order, Lines, and Products yet commit cleanly. You must re-read the DB to verify **entities that must survive**.

## 14. Test 2: removing one order line, orphanRemoval deletes only OrderLine

In this test, Order A stays alive, while one line is removed from its collection.

```java
@Test
void removingOneLineDeletesOnlyTheOrphanLine() {
    GraphIds ids = seedGraph();

    inTransaction(em -> {
        PurchaseOrder orderA =
            em.find(PurchaseOrder.class, ids.orderAId());

        OrderLine lineA1 =
            em.find(OrderLine.class, ids.lineA1Id());

        assertNotNull(orderA);
        assertNotNull(lineA1);

        orderA.removeLine(lineA1);
        em.flush();

        return null;
    });

    readFresh(em -> {
        assertNotNull(
            em.find(PurchaseOrder.class, ids.orderAId())
        );
        assertNotNull(
            em.find(PurchaseOrder.class, ids.orderBId())
        );

        assertNull(
            em.find(OrderLine.class, ids.lineA1Id())
        );
        assertNotNull(
            em.find(OrderLine.class, ids.lineA2Id())
        );
        assertNotNull(
            em.find(OrderLine.class, ids.lineB1Id())
        );

        assertNotNull(
            em.find(Product.class, ids.sharedProductId())
        );
        assertNotNull(
            em.find(Product.class, ids.independentProductId())
        );

        return null;
    });
}
```

The test confirms `orphanRemoval` acts on the right target: **OrderLine A1**, not `Product P`.

### Why use a persistent entity instead of removing a freshly created object?

Orphan removal has semantics for entities removed from an owning relationship. For new entities that were never persisted and for transferring/reassigning an orphan between owners, lifecycle details can differ or be non-portable. When the goal is verifying deletion of a **saved** order line, the fixture should commit OrderLine first, then remove it in a fresh transaction.

### Both sides of the relationship must stay synced

`PurchaseOrder.lines` is the inverse side of `@OneToMany(mappedBy = "order")`, while `OrderLine.order` owns the FK. The `removeLine()` helper updates both collection and reference so the object graph does not contradict itself.

If a test only removes from the inverse collection without updating the owner side in a mapping without orphanRemoval, DB changes may not happen as expected. Thus test the actual domain API used by the application rather than using reflection to bypass helpers.

## 15. Test 3: deleting both Orders still must not delete Product

After deleting both Order A and Order B, no OrderLine references Product P anymore. Yet if Product is an independent catalog entity, Product P must still survive.

```java
@Test
void deletingAllOrdersStillKeepsProductCatalog() {
    GraphIds ids = seedGraph();

    inTransaction(em -> {
        PurchaseOrder orderA =
            em.find(PurchaseOrder.class, ids.orderAId());
        PurchaseOrder orderB =
            em.find(PurchaseOrder.class, ids.orderBId());

        em.remove(orderA);
        em.remove(orderB);
        em.flush();

        return null;
    });

    readFresh(em -> {
        assertNull(
            em.find(PurchaseOrder.class, ids.orderAId())
        );
        assertNull(
            em.find(PurchaseOrder.class, ids.orderBId())
        );

        assertNull(
            em.find(OrderLine.class, ids.lineA1Id())
        );
        assertNull(
            em.find(OrderLine.class, ids.lineA2Id())
        );
        assertNull(
            em.find(OrderLine.class, ids.lineB1Id())
        );

        assertNotNull(
            em.find(Product.class, ids.sharedProductId())
        );
        assertNotNull(
            em.find(Product.class, ids.independentProductId())
        );

        return null;
    });
}
```

This is a high-value test because it proves Product survives **independently of remaining OrderLine links**. If a faulty mapping cascades remove to Product when the last Order is deleted, this test catches data loss that no foreign key stops.

Also check whether the product model has an archive or soft-delete policy: if business rules forbid deleting Products with transaction history, tests must express that specific policy, not just row counts.

## 16. Test 4: verifying order line counts per Product

Per-ID assertions are clear, while aggregate queries help verify remaining links, especially in large graphs.

Helper:

```java
private long countLinesForProduct(
        EntityManager em, Long productId) {

    return em.createQuery(
        "SELECT COUNT(l) FROM OrderLine l " +
        "WHERE l.product.id = :productId",
        Long.class
    )
    .setParameter("productId", productId)
    .getSingleResult();
}
```

Test deleting Order A:

```java
@Test
void remainingOrderKeepsItsSharedProductLink() {
    GraphIds ids = seedGraph();

    inTransaction(em -> {
        PurchaseOrder orderA =
            em.find(PurchaseOrder.class, ids.orderAId());
        em.remove(orderA);
        return null;
    });

    readFresh(em -> {
        assertEquals(
            1L,
            countLinesForProduct(em, ids.sharedProductId())
        );

        assertEquals(
            0L,
            countLinesForProduct(em, ids.independentProductId())
        );

        assertNotNull(
            em.find(Product.class, ids.sharedProductId())
        );
        assertNotNull(
            em.find(Product.class, ids.independentProductId())
        );

        return null;
    });
}
```

Here:

- Product P has exactly one remaining order line (B1).
- Product Q has zero remaining order lines.
- Both Products still exist.

This assertion set is tighter than merely checking whether a Product exists, because it also guards the **correctness of graph edges**.

### Do not confuse row count with cached object count

If you only check `orderB.getLines().size()` on an object loaded prior to deleting Order A and keep reusing that object, the collection in the persistence context may not accurately reflect DB state at the desired point. Using a fresh `EntityManager` and direct COUNT queries reduces the risk of tests being masked by the first-level cache.

## 17. Test 5: Product is not deleted when merely changing an association

A business change may allow swapping the product on an order line or removing a separate association. Key point: **clearing a reference does not mean deleting the target**.

With `OrderLine.product` as a mandatory ManyToOne, you must not set product to null and keep the line in the DB since it would violate `product_id NOT NULL`. Instead, business logic can replace Product A with Product B:

```java
public void replaceProduct(Product newProduct) {
    if (newProduct == null) {
        throw new IllegalArgumentException("newProduct");
    }
    this.product = newProduct;
}
```

If that method is added to `OrderLine`, a test can:

1. Create Product P and Q.
2. Fetch managed Line A1 referencing P.
3. Call `lineA1.replaceProduct(Q)`.
4. Commit transaction.
5. In a new context, verify A1 references Q.
6. Verify both P and Q still exist.

Example:

```java
@Test
void replacingProductReferenceDoesNotDeleteOldProduct() {
    GraphIds ids = seedGraph();

    inTransaction(em -> {
        OrderLine line =
            em.find(OrderLine.class, ids.lineA1Id());
        Product replacement =
            em.find(Product.class, ids.independentProductId());

        line.replaceProduct(replacement);
        return null;
    });

    readFresh(em -> {
        OrderLine updated =
            em.find(OrderLine.class, ids.lineA1Id());

        assertEquals(
            ids.independentProductId(),
            updated.getProduct().getId()
        );

        assertNotNull(
            em.find(Product.class, ids.sharedProductId())
        );
        assertNotNull(
            em.find(Product.class, ids.independentProductId())
        );

        return null;
    });
}
```

This test assumes `replaceProduct` is added to `OrderLine`. It catches confusing **updating a foreign key** with **deleting the entity at the other end**.

## 18. A test can pass "false green" if it does not check after commit

Suppose a test does:

```java
em.getTransaction().begin();

PurchaseOrder order = em.find(PurchaseOrder.class, id);
em.remove(order);

assertNull(em.find(PurchaseOrder.class, id));

em.getTransaction().rollback();
```

This test does not prove the database ultimately deleted Order or kept Product intact.

Problems:

- `find()` in the same context can reflect the in-memory `removed` state right away.
- SQL DELETE may not even have been sent.
- The transaction rolled back, so deletion was never committed.
- Shared Products may not have been queried.
- There is no confirmation of final DB state.

Good pattern:

```text
SETUP:
  Transaction 1: seed graph → COMMIT

ACTION:
  Transaction 2: remove root → FLUSH → COMMIT

ASSERT:
  Fresh EntityManager/context:
    verify rows that must vanish
    verify rows that must survive
    verify links that must remain
```

When testing rollback behavior, a different scenario is needed:

```text
SETUP: commit fixture
ACTION: remove → flush → rollback
ASSERT: fresh context sees graph as before
```

Never mix both goals and draw conclusions from a single assertion.

## 19. Test 6: rolling back a deletion must preserve the entire graph

If deletion rolls back, the database must commit none of that transaction's changes. Dedicated test:

```java
@Test
void rollbackOfDeleteKeepsOrdersLinesAndProducts() {
    GraphIds ids = seedGraph();

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        PurchaseOrder orderA =
            em.find(PurchaseOrder.class, ids.orderAId());

        em.remove(orderA);
        em.flush();

        em.getTransaction().rollback();
    } finally {
        em.close();
    }

    readFresh(verify -> {
        assertNotNull(
            verify.find(PurchaseOrder.class, ids.orderAId())
        );
        assertNotNull(
            verify.find(PurchaseOrder.class, ids.orderBId())
        );

        assertNotNull(
            verify.find(OrderLine.class, ids.lineA1Id())
        );
        assertNotNull(
            verify.find(OrderLine.class, ids.lineA2Id())
        );
        assertNotNull(
            verify.find(OrderLine.class, ids.lineB1Id())
        );

        assertNotNull(
            verify.find(Product.class, ids.sharedProductId())
        );
        assertNotNull(
            verify.find(Product.class, ids.independentProductId())
        );

        return null;
    });
}
```

Calling `flush()` before `rollback()` makes the test meaningful: required SQL DELETE statements may have been sent, yet were never committed.

### Do not use old entities to assert after rollback

Do not inspect `orderA.getLines()` on an instance removed inside a failed transaction to infer database contents. Rollback does not automatically restore collection mutations and Java object states. Tests must re-read in a fresh context.

## 20. If a foreign key violates, what should the test do?

With a wrong mapping:

```java
@ManyToOne(cascade = CascadeType.REMOVE)
private Product product;
```

when deleting an OrderLine referencing a shared Product, the provider may try deleting that Product. If another OrderLine still references Product, the DB can reject it with a foreign key violation.

That shows the constraint works, yet **does not mean the mapping is right**.

Never fix it by doing:

```sql
ALTER TABLE order_lines DROP CONSTRAINT fk_lines_product;
```

because that turns a loud bug into silent data loss.

The fix is:

- Remove cascade remove from associations to shared Products.
- Keep foreign keys to protect referential integrity.
- Design tests confirming deleting Order and Lines succeeds while Product stays intact.
- Audit existing data and fix consequences if the system previously deleted records wrongly.

If the application uses soft delete on Product, tests must verify Product's `deleted` status remains right, not just that the row wasn't physically deleted.

## 21. ManyToMany case: Playlists sharing Songs

Another model very prone to errors:

```text
Playlist A ── song 1 ─┐
                       ├── Song S (shared)
Playlist B ── song 1 ─┘
```

Simple right mapping:

```java
@Entity
@Table(name = "playlists")
public class Playlist {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "playlist_songs",
        joinColumns = @JoinColumn(name = "playlist_id"),
        inverseJoinColumns = @JoinColumn(name = "song_id")
    )
    private Set<Song> songs = new HashSet<>();

    protected Playlist() {}

    public void addSong(Song song) {
        songs.add(song);
    }

    public void removeSong(Song song) {
        songs.remove(song);
    }
}

@Entity
@Table(name = "songs")
public class Song {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    protected Song() {}
}
```

Here **neither `CascadeType.REMOVE` nor `CascadeType.ALL` is declared from Playlist to Song**.

When deleting Playlist A, A's join rows must be removed per appropriate mapping/SQL. Song S remains intact and Playlist B remains linked to Song S.

### ManyToMany anti-pattern

```java
// Dangerous when Song is a shared entity:
@ManyToMany(cascade = CascadeType.ALL)
private Set<Song> songs;
```

If cascade REMOVE reaches Song, deleting Playlist A may try deleting Song S which Playlist B uses. Adding cascade ALL to avoid calling `persist(song)` is not a valid excuse, because ALL includes REMOVE.

### What conditions must the test cover?

1. Create Song S.
2. Create Playlist A and B, both containing S.
3. Commit fixture.
4. Delete Playlist A or call `playlistA.removeSong(S)`.
5. Commit.
6. From a fresh context, verify Playlist B survives.
7. Verify Song S survives.
8. Verify association B–S survives.
9. Verify join row A–S was deleted.
10. If deleting Playlist A, verify no Playlist A row remains.

Specifically, if Song S is no longer in any playlist, Song must still survive if it is an independent library item. Add a "delete last playlist" test case to catch wrong cascades not blocked by foreign keys.

### Illustrative SQL

```sql
-- Join table:
CREATE TABLE playlist_songs (
    playlist_id BIGINT NOT NULL,
    song_id BIGINT NOT NULL,
    PRIMARY KEY (playlist_id, song_id),
    FOREIGN KEY (playlist_id) REFERENCES playlists(id),
    FOREIGN KEY (song_id) REFERENCES songs(id)
);

-- Remove one link:
DELETE FROM playlist_songs
WHERE playlist_id = ? AND song_id = ?;
```

The link deletion SQL is NOT:

```sql
DELETE FROM songs WHERE id = ?;
```

**In ManyToMany, removing from a collection usually means deleting the link row, not deleting the target entity.**

## 22. If the join table is a separate entity: orphanRemoval must target the association entity

Suppose a playlist needs playback order, added timestamp, and who added it. Then `PlaylistSong` becomes an association entity:

```text
Playlist 1 ─── * PlaylistSong * ─── 1 Song
                    │
                    ├── position
                    └── addedAt
```

Model:

- `Playlist` owns the lifecycle of `PlaylistSong`s.
- `PlaylistSong` references shared `Song`.
- Removing a playlist entry must delete **PlaylistSong**, not **Song**.

Mapping:

```java
// In Playlist:
@OneToMany(
    mappedBy = "playlist",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<PlaylistSong> entries = new ArrayList<>();

// In PlaylistSong:
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "playlist_id", nullable = false)
private Playlist playlist;

@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "song_id", nullable = false)
private Song song;
```

Test when removing an entry:

| Object | Required assertion |
| --- | --- |
| Playlist A | Remains |
| PlaylistSong A–S | Deleted |
| Song S | Remains |
| PlaylistSong B–S | Remains |
| Playlist B | Remains |

Using `CascadeType.ALL` on `PlaylistSong.song` reintroduces the risk of deleting shared Songs. Tests must guard the **exact boundary between owned association entities and shared targets**.

## 23. Testing "removing from a collection" and "deleting parent" are two separate use cases

If you only test:

```java
em.remove(order);
```

you have only tested root deletion and cascade REMOVE.

Meanwhile:

```java
order.removeLine(line);
```

while Order remains alive tests orphan removal. Do not infer from a passing Order-deletion test that orphan removal on removing one line works properly.

Hence each owned relationship needs at least two kinds of tests:

**Root deletion test:**

- Delete Order.
- Lines belonging to Order are deleted.
- Shared Product survives.

**Child removal test:**

- Keep Order.
- Remove one Line.
- Only that Line is deleted.
- Remaining Lines and related Products survive.

If business rules allow moving children between two parents, test the owner-transfer case separately. Yet with `orphanRemoval = true`, reassigning an orphaned entity in the same transaction has no portable semantics to "rescue" the entity from deletion. If children frequently switch owners, an orphan removal model may not fit; design explicit owner-transfer operations and lifecycles.

## 24. Tests distinguishing relationship removal from target deletion

Test suites should have names clearly stating expectations:

```java
void removingOrderRemovesItsLinesButKeepsProducts()

void removingOneLineRemovesOnlyThatLine()

void removingPlaylistFromSongDoesNotRemoveSong()

void deletingLastReferenceStillKeepsIndependentProduct()

void rollingBackRootDeletionRestoresDatabaseGraph()
```

Names like `testDelete()` or `testCascade()` are too generic, leaving readers unsure which rule is protected.

A structured naming format:

```text
[When action]_[What is deleted]_[What must survive]
```

Example:

```java
void deletingOrderRemovesOwnedLinesAndPreservesCatalogProducts()
```

That name directly documents the ownership boundary.

## 25. Do not use old lazy collections to verify DB state

JPA manages entities in the persistence context using an identity map. Testing deletion and asserting on objects already loaded in the same context can accidentally inspect **cached Java state**, not committed data.

Unreliable example:

```java
PurchaseOrder orderA = em.find(PurchaseOrder.class, aId);
PurchaseOrder orderB = em.find(PurchaseOrder.class, bId);

em.remove(orderA);

assertTrue(orderB.getLines().size() > 0);
```

This assertion does not prove commit succeeded, Product was not deleted, or joins/foreign keys in the DB remain intact. `orderB.getLines()` might even be a previously loaded lazy collection.

A better verification cycle:

```text
1. Persist fixture and commit.
2. Close fixture context.
3. Open fresh context, execute deletion, flush, and commit.
4. Close operation context.
5. Open fresh context, verify using find/queries.
```

`em.clear()` after flush can force a context to reload state, yet for tests needing to prove **committed state**, opening a fresh EntityManager after commit is clearer. Calling `clear()` before commit can discard unflushed pending changes.

### Direct queries

Besides `find`, you can use:

```java
Long count = em.createQuery(
    "SELECT COUNT(p) FROM Product p WHERE p.id = :id",
    Long.class
).setParameter("id", productId)
 .getSingleResult();

assertEquals(1L, count);
```

To prove a DB row exists independently of Product's mapping, use native queries or JDBC against the test schema, keeping flush/cache and transactions in mind. Avoid checking state from the same context holding pending deletes and treating that as durable results.

## 26. Spring `@DataJpaTest`: understand default rollback

In Spring Boot, `@DataJpaTest` is a convenient tool for testing repositories and mappings. However, many test configurations wrap each test in a transaction and **roll back after each test** for data isolation.

This helps tests run fast, yet when the goal is **asserting post-commit effects**, be careful. A test may assert inside the persistence context within a transaction and end with a rollback; it has not proven deletion committed.

Repository test skeleton:

```java
@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    private TestEntityManager testEntityManager;

    // Tests checking mappings inside test transaction.
}
```

This is only a skeleton; Spring Data JPA is a framework outside the Jakarta Persistence specification. When verifying post-commit results is required, you can:

- Use `TestTransaction` in Spring-supported test contexts to intentionally end a transaction and start a new one.
- Split setup/action/verification into separate transactions via `TransactionTemplate` or appropriate service tests.
- Use integration tests not wrapped in a default rollback transaction, managing data cleanup yourself.
- Initialize an isolated database for the test and verify from another transaction/context.

The objective is testing **actual transaction behavior**, not seeing green assertions on an uncommitted graph.

### Do not overuse `@Rollback(false)`

Disabling default rollback can leave test data behind and make later tests order-dependent. To commit, establish an explicit cleanup/database isolation strategy. With Testcontainers, each test can use separate transactions and isolate data per configuration; do not assume the container auto-resets the entire database between every test.

## 27. H2 or a real database for cascade testing?

H2 or in-memory databases are very useful for catching basic mapping bugs and running fast tests. However, for data-deletion behavior, also run integration tests on a **production-like RDBMS** or equivalent environment because:

- Foreign key enforcement and DDL can differ.
- Constraint names and DML execution ordering can differ.
- Transaction isolation and locking differ.
- Deferrable constraint mechanisms differ.
- Triggers, DB cascades, and soft deletes differ.
- Hibernate/JPA provider dialects affect SQL.

Using Testcontainers to run PostgreSQL in tests is one implementation approach; this lesson does not force projects onto a specific library version. What matters is that tests verify **committed data on a DB enforcing real constraints**.

### Test databases must enable foreign keys

A test running on a DB setup that does not enforce FKs can miss dangerous cascade bugs. Verify constraints:

```sql
SELECT *
FROM information_schema.table_constraints
WHERE table_name = 'order_lines';
```

Metadata query syntax depends on the RDBMS. In test environments, using migrations matching production avoids differences between JPA auto-DDL and the real schema.

**Yet remember:** FKs do not replace asserting that Product still exists. An independent Product no longer referenced by any OrderLine can still be deleted wrongly without the DB raising an error.

## 28. Both database cascade and JPA cascade must be tested

Two cascade types are easily confused:

**JPA cascade:**

```java
@OneToMany(cascade = CascadeType.REMOVE)
private List<OrderLine> lines;
```

This is propagating **`EntityManager.remove`** across the object graph.

**Database cascade:**

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

This is a database rule applied when a parent row is deleted.

The two mechanisms are not synonymous:

- JPA cascade involves managed entity lifecycles, callbacks, and persistence contexts.
- DB cascade happens in the SQL engine, not necessarily updating already loaded managed objects in JPA.
- DB cascade can delete rows for which JPA never loaded entities.
- An application running native SQL DELETE goes through DB cascade while bypassing JPA cascade.
- A provider may have extensions supporting DB-level on-delete behavior, yet that is not standard `CascadeType.REMOVE`.

Test suites must exercise **the exact execution path the application actually uses**. If the service deletes via JPA `remove()`, test that. If a job uses native SQL DELETE and DB-level cascade, write a dedicated test for the job's impact. Never use tests of one path to prove the other.

## 29. Testing soft delete and audit retention

In some systems, Products and Orders are not physically deleted but marked `deleted` or `archived`.

Example:

```java
@Column(name = "archived", nullable = false)
private boolean archived;
```

Then tests must not just check:

```java
assertNotNull(em.find(Product.class, productId));
```

because Product might still have a row yet have been wrongly marked archived or filtered out of business queries.

Verify the exact invariants:

- Product physically exists if retention policy requires history.
- Product is not unintentionally marked archived/deleted.
- Price, SKU, and critical attributes are not overwritten by wrong cascades/merges.
- Remaining Orders still reference Product accurately.
- Audit history remains complete.

If using a provider extension for soft delete, a `remove()` call may become a SQL UPDATE on a deletion flag instead of DELETE. Therefore, base assertions on business rules rather than merely expected DELETE counts.

## 30. Common test design mistakes

### Mistake 1: Fixture lacks shared entities

Creating only one OrderLine for one Product. The test can miss a wrong cascade when no other root references the target.

**Fix:** create at least two independent roots referencing the same target, plus an independent target left unreferenced after the operation.

### Mistake 2: Asserting only that the root was deleted

`assertNull(find(Order A))` is not enough. Product, Order B, Line B1, and B's links must also be verified.

### Mistake 3: Not committing the fixture

Creating and deleting the graph in the same transaction and rolling back does not prove deletion of persisted graphs works.

**Fix:** commit the fixture first and capture IDs to act on in a fresh transaction.

### Mistake 4: Verifying inside the same persistence context

First-level cache can return already loaded objects or modified state, failing to prove the DB committed properly.

**Fix:** use a fresh EntityManager in the verification step.

### Mistake 5: Relying solely on FK violations

An FK can block deleting shared Product P, yet will not block deleting independent Product Q once unreferenced. Assert Q survives.

### Mistake 6: Using `CascadeType.ALL` on all associations

ALL includes REMOVE. Using it on an edge pointing to a shared target can cause accidental deletion.

### Mistake 7: Using orphanRemoval on shared targets

Orphan removal expresses that the target belongs to the owner's lifecycle; inappropriate for shared Products/Songs/Departments.

### Mistake 8: Testing only root deletion, not child removal

Orphan removal when removing from a collection and cascade remove when deleting a root are two different workflows. Test them separately.

### Mistake 9: Not checking actual SQL/constraints

A mapping can trigger extra INSERT/DELETE/UPDATE statements depending on provider. When a test fails, inspect SQL, not just the exception stack trace.

### Mistake 10: Testing with mock repositories instead of a real DB

A mock can return `null` after `delete()` as configured by the test while missing cascades to Product or FK violations. For this topic, **integration tests with a JPA provider and database** are essential.

### Mistake 11: Fixed test data colliding across runs

Reusing `"ORDER-A"`, `"P-SHARED"` in an unreset database can cause unique constraint errors or order-dependent tests.

**Fix:** generate per-test identifiers, isolate transactions/databases, and clean up properly.

### Mistake 12: Default-rollback tests concluding about commits

Default-rollback tests can still assert transient JPA state properly, yet do not verify post-commit data.

### Mistake 13: Combining rollback tests and delete-success tests

Rolling back and asserting deletion succeeded in the same test creates conflicting expectations. Separate tests by intent.

### Mistake 14: Assuming fixed SQL DELETE ordering

Providers may batch, reorder statements, or use DB cascades differently. Assert final invariants; only assert specific SQL when that is an explicit requirement.

## 31. Testing concurrency when two roots share a target

Shared data also introduces risks when transactions run concurrently:

```text
Transaction A                          Transaction B
delete Order A                         update Product P
       │                                    │
       │                                    │
       └────────── Shared Product P ────────┘
```

If mapping wrongly cascades REMOVE to Product P, transaction A may try deleting Product while B is using or updating it. Outcomes depend on locks, FKs, transaction isolation, and provider.

Minimum tests must ensure deleting Order A **never attempts to delete Product**. Then add dedicated concurrency tests for stronger requirements:

- Transaction A deletes Order A.
- Transaction B reads/updates Product P or adds OrderLine B2 referencing P.
- Commit in deterministic order.
- Verify P survives and OrderLines are valid.
- Observe optimistic/pessimistic locks, deadlocks, or constraint behavior.

### Do not use `Thread.sleep()` to guess ordering

Concurrency tests need controlled synchronization like latches/barriers and timeouts. Random sleeps easily cause flaky tests.

For concurrency tests, run against a production-representative DB and transaction manager. In-memory DBs can handle locking significantly differently.

### When should a conflict be expected?

If two transactions simultaneously try updating one versioned entity, `@Version` helps detect optimistic locking conflicts. Yet deleting Order A and editing Product P should not inherently conflict if there is only a reference association and nobody is deleting Product.

Do not create artificial conflicts via bad cascades and try hiding them with retries; fix ownership first.

## 32. Mutation testing: intentionally planting a bug to check if tests catch it

A useful technique to gauge **test strength** is deliberately altering a mapping on an experimental branch (never apply to production) and seeing if tests fail.

Mutation example:

```java
// Correct mapping:
@ManyToOne(fetch = FetchType.LAZY)
private Product product;

// Intentionally broken mapping:
@ManyToOne(
    fetch = FetchType.LAZY,
    cascade = CascadeType.ALL
)
private Product product;
```

After the mutation, `removingOneOrderDoesNotDeleteSharedProducts` or `deletingAllOrdersStillKeepsProductCatalog` must fail, because deleting Product is wrong.

If the test still passes green, ask:

- Did the fixture genuinely create a shared Product?
- Did it assert Product survives after commit?
- Did it assert independent Product Q survives?
- Did it read from a fresh context?
- Is it running on a broken FK schema?
- Was the delete action never flushed/committed?
- Did the provider bypass the cascade path the test thought it was exercising?

This is a test-quality verification technique in development practice. **In authoring this documentation, mutation tests and Content QA were not executed**; this section describes how learners can apply it in their own projects.

## 33. A reference testing matrix

| Test case | Action | Allowed to delete | Must survive |
| --- | --- | --- | --- |
| Delete one Order | `remove(Order A)` | A, A1, A2 | B, B1, P, Q |
| Remove one OrderLine | `A.removeLine(A1)` | A1 | A, A2, B, B1, P, Q |
| Delete both Orders | Remove A then B | A, B, A1, A2, B1 | P, Q |
| Swap Line's Product | `A1.replaceProduct(Q)` | No entities deleted | A, B, all Lines, P, Q |
| Delete one Playlist | `remove(Playlist A)` | Playlist A, A's link rows | Playlist B, shared Song |
| Remove Song from Playlist | `A.removeSong(S)` | Link A–S | Playlist A, B, Song S, link B–S |
| Remove association entity | `Playlist.removeEntry(entry)` | Removed entry | Song, other entries |
| Rollback Order deletion | `remove(A)` then rollback | No committed deletions | Entire initial graph |
| Delete last root | Remove all Orders | Corresponding Orders/Lines | Independent catalog Products |
| Concurrent deletion | Remove A while B still uses P | A / A's Lines | P, B, and link B–P |

The matrix turns business rules into concrete test names, setups, and assertions. A single test need not cover every case; splitting by intent pinpoints failures clearly.

## 34. Principles to prevent accidental deletion even before running tests

Tests are an important safety net, yet sound mappings and domain design are the foundation.

### 34.1. Cascade by lifecycle ownership

- `PurchaseOrder → OrderLine`: can usually cascade PERSIST/REMOVE.
- `OrderLine → Product`: no REMOVE cascade to Product.
- `Playlist ↔ Song`: no REMOVE cascade between independent entities.
- `Employee → Department`: deleting Employee does not delete Department.
- Association entity `Enrollment`: deleting Enrollment does not delete Student or Course.

### 34.2. Orphan removal only for dependent entities

`orphanRemoval = true` fits when leaving the parent terminates the child's lifecycle. It is not a mechanism to "auto-clean every object missing from a collection."

### 34.3. Properly declared FKs and UNIQUE constraints

Constraints protect referential integrity and uniqueness. Never drop FKs to avoid cascade errors; those errors can signal faulty mappings.

### 34.4. Do not infer ownership from JPA's owning side

`@ManyToOne` usually owns the foreign key; that does not mean the child has authority to delete the target entity. The association owning side and lifecycle ownership are two distinct concepts.

### 34.5. Domain methods keep both sides consistent

In bidirectional relationships, helpers adding/removing children must update both the collection and appropriate reference. Otherwise, the persistence context can hold a graph contradicting business intent.

### 34.6. Every deletion operation is an explicit transaction

That lets tests verify commit/rollback outcomes; the application can translate constraint violations into meaningful business errors.

### 34.7. Testing "what remains" matters as much as testing "what disappears"

In shared graphs, protecting shared targets is often a higher priority than making root deletion succeed. Every deletion test should also ask: **"Which entities must absolutely never change?"**

## 35. Practice exercises

### Exercise 1: Identifying shared edges

An application has:

```text
Invoice 1 ──► InvoiceLine A ──► TaxRate R
Invoice 2 ──► InvoiceLine B ──► TaxRate R
```

**Question:** When deleting Invoice 1, what should cascade deletion target?

**Answer:** InvoiceLine A can be deleted if it belongs to Invoice 1's lifecycle. TaxRate R must not be deleted because Invoice 2 still references it and TaxRate is shared data.

### Exercise 2: Minimum assertions needed in a test

Two Orders share Product P. Delete Order A.

**Suggested answer:** Assert A and A's Lines are deleted; assert B, B's Lines, and Product P survive; assert link B–P survives. Add an unreferenced Product Q to verify independent Products survive too.

### Exercise 3: Does removing from a collection equal deleting the entity?

```java
playlist.getSongs().remove(song);
```

**Question:** Should `Song` be deleted from the DB?

**Answer:** No, if Song is part of a shared library. Only delete the Playlist–Song link row. Do not configure cascade REMOVE to Song.

### Exercise 4: Where does orphanRemoval belong?

A `PurchaseOrder` owns `OrderLine`s. Each Line references a shared `Product`.

**Question:** Put `orphanRemoval = true` on `Order.lines` or on `Line.product`?

**Answer:** If business rules require removed lines to be deleted, put it on `Order.lines` (OneToMany). There is no standard orphanRemoval on ManyToOne and Product does not belong to Line's lifecycle.

### Exercise 5: Why are FKs not enough?

Product Q is referenced only by OrderLine A2; deleting Order A along with A2 and a wrong mapping also deletes Product Q.

**Question:** Why might the DB raise no error?

**Answer:** Once A2 is deleted, no FK points to Q, so deleting Q can be valid under referential integrity while violating business rules. Assert Product Q still exists.

### Exercise 6: Tests running in a default-rollback transaction

A test uses `@DataJpaTest` to create a graph, delete Order, check inside the same EntityManager, and then the framework rolls back.

**Question:** Has the test proven post-commit deletion works?

**Answer:** Not yet. Verify in a new transaction/context after commit when the goal is committed results, while arranging proper cleanup.

### Exercise 7: Entity graph after rollback

A test calls `remove(Order A)`, rolls back, yet continues reading `orderA.getLines()` to deduce how many Lines remain in the DB.

**Question:** Is this reliable?

**Answer:** No. The Java object graph is not automatically restored after rollback. Open a fresh context and query the DB to check.

### Exercise 8: Wrong mapping on ManyToMany

```java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Song> songs;
```

Playlist A and B both contain Song S.

**Question:** What is the latent bug?

**Answer:** `ALL` includes `REMOVE`; deleting Playlist A may try deleting Song S, causing an FK violation or data loss if constraints do not stop it. Never cascade remove to shared Songs.

### Exercise 9: Association entity with state

`Enrollment` joins Student and Course, having `grade` and `status` fields.

**Question:** When removing Enrollment from Student, which entity is deleted?

**Answer:** If Enrollment belongs to the enrollment relationship lifecycle and mapping permits, Enrollment can be deleted. Independent Student and Course must survive.

### Exercise 10: Mutation test

Temporarily add `cascade = REMOVE` to `OrderLine.product`.

**Question:** Which tests must fail?

**Answer:** Tests deleting an Order while keeping shared Products, and especially the test deleting the last Order while keeping independent Products. If none fail, fixtures/assertions are too weak or the wrong deletion path was exercised.

### Exercise 11: Native SQL and DB cascade

A batch job uses native SQL to delete Orders, while the API uses `EntityManager.remove`.

**Question:** Is a single JPA remove test suite enough?

**Answer:** No. The two execution paths can trigger different cascades. Add separate integration tests for native SQL/DB cascades and check shared targets.

### Exercise 12: Soft delete

Product is not physically deleted, yet has an `archived` flag.

**Question:** Is `assertNotNull(find(Product))` enough to protect Product?

**Answer:** Not yet. Product may still have a row yet be unintentionally archived. Assert business status, remaining associations, and key fields.

## 36. Final checklist when designing shared-graph tests

Before shipping a cascade/orphanRemoval change to production, ask:

1. **Which entity is the business root?** `PurchaseOrder`, `Playlist`, or another aggregate?
2. **Which entities truly depend on the root's lifecycle?** `OrderLine`, `PlaylistSong`, or association entities?
3. **Which entities are shared?** `Product`, `Song`, `Department`, `TaxRate`?
4. **Do at least two roots reference the same target in the fixture?**
5. **Is there a target left unreferenced after deletion that still must survive?**
6. **Are root deletion and child removal tested separately?**
7. **Does the mapping have cascade REMOVE/ALL on an edge to a shared target?**
8. **Is orphanRemoval placed on relationships whose target genuinely belongs exclusively to the owner?**
9. **Do helpers sync owning and inverse sides?**
10. **Does the database have matching FK/UNIQUE/NOT NULL constraints?**
11. **Does the test commit the deletion transaction?**
12. **Do assertions run in a fresh EntityManager/context?**
13. **Are deleted entities, surviving entities, and surviving associations all verified?**
14. **Is deleting the last referencing root tested while keeping the independent target?**
15. **Is rollback tested separately from delete-success tests?**
16. **Are soft delete or provider-specific delete behaviors tested if applicable?**
17. **Are native SQL/DB cascade paths tested if the application actually uses them?**
18. **Is verification run on a production-equivalent DB?**
19. **Are FK errors diagnosed as faulty mappings rather than rushing to drop constraints?**
20. **If cascade mappings change, do tests catch wrong-deletion mutations?**

This checklist turns a seemingly minor annotation change into a change verifiable by **post-transaction database invariants**.

## Conclusion

Testing `cascade` and `orphanRemoval` is not only about proving entities marked for deletion vanished. In JPA graphs with shared entities, the more critical requirement is usually **proving that entities not meant to be deleted still survive, while remaining links stay intact**.

A strong fixture should include at least **two roots sharing one target** plus an independent target left unreferenced after deleting a root. Test suites must separate root deletion from orphan removal on child removal, verify results after **commit** from a fresh persistence context, and assert both **"must disappear"** and **"must survive."**

In the order model, `PurchaseOrder` may own `OrderLine`'s lifecycle, yet `OrderLine` **does not own `Product`'s lifecycle**. In the playlist model, removing a link to a Song should only delete the join row or association entity, never the shared Song. Foreign keys protect data from certain wrong deletes, yet cannot replace assertions about business ownership.

When preparing a data-deletion test, ask four questions: **"Am I deleting an entity or merely a link? Is the target entity used by another root? What must survive even with zero remaining references? Did I verify committed state in a fresh context?"** Answering these catches wrong cascades, wrong orphan removals, and limits the risk of unintended data loss early.
