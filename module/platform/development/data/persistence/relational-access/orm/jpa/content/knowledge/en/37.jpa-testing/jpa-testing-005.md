# Testing Owning Side, Cascade, and orphanRemoval in JPA

A JPA relationship can look completely valid in Java objects while still saving incorrectly to the database. Consider a purchase order with a list of order lines:

```java
order.getLines().add(line);
```

After this call, `order.getLines().size()` has increased. However, that **does not prove the `order_id` foreign key in the order lines table was updated**. In a bidirectional association using `mappedBy`, only the owning side controls how the link is synchronized in the database. If code only mutates the inverse collection, the two sides can fall out of sync.

Similarly:

```java
em.persist(order);
```

does not automatically persist every related object without appropriate cascade settings; and:

```java
order.removeLine(line);
```

does not automatically mean the database will DELETE the line unless the mapping and update sequence satisfy conditions such as `orphanRemoval = true`.

This lesson belongs to the **JPA Testing** chapter under **Data Persistence Relational Access ORM JPA**, covering **"Testing Owning Side, Cascade, and orphanRemoval"**.

After this lesson, learners will be able to:

1. Correctly identify the **owning side** and **inverse side** of a JPA association.
2. Verify synchronization between Java collections and database foreign keys.
3. Distinguish **persist**, **merge**, and **remove** lifecycle propagation via `CascadeType` from orphan deletion behavior.
4. Write integration tests verifying `@OneToMany`, `@ManyToOne`, and `@OneToOne`.
5. Distinguish `flush()`, `commit()`, and observing state inside the current persistence context.
6. Test adding, detaching, deleting parents, updating relationships, and moving children between parents.
7. Recognize pitfalls involving `equals/hashCode`, `List`/`Set`, nullable foreign keys, and bulk queries.
8. Design tests using independent transactions with fixtures, reading data back from a fresh `EntityManager`.
9. Use JUnit 5, JPA `RESOURCE_LOCAL`, Testcontainers, and Spring JPA tests at the proper boundaries.
10. Avoid false-green tests that assert only in-memory state or rely on auto-generated schemas differing from production.

**Core message:** *Testing JPA relationships must verify both the Java graph and committed database state. Cascade determines how lifecycle operations propagate; the owning side determines how the relationship is written; `orphanRemoval` determines what happens to a child detached from a parent-owned lifecycle.*

---

## 1. Three Independent Concepts That Must Be Tested Separately

### 1.1. Owning Side

In a bidirectional association, JPA designates one side as the **owning side**. This side controls updates to the database representation of the relationship.

Example:

```java
@Entity
class PurchaseOrder {

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}
```

```java
@Entity
class OrderLine {

    @ManyToOne
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;
}
```

`OrderLine.order` is the owning side. `PurchaseOrder.lines` is the inverse side, declared via `mappedBy = "order"`.

### 1.2. Cascade — Propagating Lifecycle Operations

Example:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

On `em.persist(order)`, JPA propagates `persist` to matching lines along the cascaded association.

This **does not change which side owns the foreign key**.

### 1.3. orphanRemoval — Handling a Child Detached from the Relationship

Example:

```java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = true
)
private List<OrderLine> lines;
```

When a **managed child whose lifecycle depends on the parent** is detached from the configured association, the provider executes a remove operation per JPA semantics, typically at flush.

This differs from `CascadeType.REMOVE`, which primarily propagates deleting the **parent** to cascaded targets.

### 1.4. Comparison Table

| Mechanism | Question answered | What it does NOT automatically guarantee |
| --- | --- | --- |
| Owning side | Which side controls the DB link? | Automatic persist/remove |
| `mappedBy` | Which property on the other side owns it? | Automatic sync of both Java sides |
| `CascadeType.PERSIST` | Does persisting parent propagate to child? | Deleting orphans removed from collection |
| `CascadeType.MERGE` | Does merging graph propagate to child? | Every detached graph is safe |
| `CascadeType.REMOVE` | Does removing parent propagate to child? | Removing child from collection triggers DELETE |
| `CascadeType.ALL` | Applies all cascade operations | A domain aggregate is safe across all links |
| `orphanRemoval = true` | Is a detached child removed? | Safely moving an orphaned child to another parent |
| DB `ON DELETE CASCADE` | Does DB delete dependent rows when parent key deleted? | JPA callbacks/context semantics matching cascade remove |

**A proper test states clearly which mechanism it verifies, rather than lumping every result under "cascade works."**

---

# Part I — Owning Side and Relationship Representation

## 2. Where Does the Foreign Key Live?

In the order model:

```text
purchase_orders
+----+------------+
| id | order_code |
+----+------------+
| 10 | PO-10      |
+----+------------+

order_lines
+----+----------+-------+
| id | order_id | sku   |
+----+----------+-------+
| 90 | 10       | SKU-A |
| 91 | 10       | SKU-B |
+----+----------+-------+
```

In a bidirectional `@OneToMany(mappedBy = "order")` + `@ManyToOne` mapping, column `order_lines.order_id` is managed by `OrderLine.order`.

```text
PurchaseOrder.lines            OrderLine.order
    inverse side                  owning side
         |                            |
         +----- same relationship ----+
                                      |
                                      v
                              order_lines.order_id
```

### 2.1. `mappedBy` Points to a Java Property

```java
@OneToMany(mappedBy = "order")
```

`"order"` is the Java property name `OrderLine.order`, **not** the column name `order_id`.

Incorrect:

```java
@OneToMany(mappedBy = "order_id")
```

unless the child actually has a Java property named `order_id`.

### 2.2. The Collection Side Is Not Always the Owner

Many assume `PurchaseOrder` is the parent and therefore always owns every association. In this bidirectional mapping, that assumption is false.

**Aggregate root in domain design** and **owning side in JPA mapping** are two distinct concepts.

The parent can expose domain methods like `addLine`, yet the foreign key is still synchronized from `OrderLine.order`.

### 2.3. Cascade Does Not Change Ownership

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL
)
```

Even with cascade placed on `PurchaseOrder.lines`, the property governing the FK remains `OrderLine.order`.

---

## 3. Why Mutating Only the Inverse Side Is Dangerous

Incorrect:

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class, orderId
);

OrderLine line = em.find(
    OrderLine.class, lineId
);

order.getLines().add(line);

// Forgot: line.setOrder(order)
```

Within the Java object graph, the collection now contains `line`. Yet `line.order` may still point to the previous parent or be `null`.

Never assume JPA will automatically fix the owning property merely because an element was added to the inverse collection.

### 3.1. Which Side Wins in the Database?

In bidirectional associations, portable applications must **keep both sides consistent**. With an inconsistent graph, providers may behave differently or throw errors. Tests should not build business behavior around inconsistent graphs.

### 3.2. Tests Inspecting Only the Java Collection Produce False Greens

```java
assertEquals(2, order.getLines().size());
```

This assertion only proves the current Java structure holds two elements.

To verify the FK, you must:

1. Synchronize and commit the transaction.
2. Close or discard the old persistence context.
3. Open a fresh `EntityManager`.
4. Read back `OrderLine.order.id` or query the actual `order_id`.
5. Assert the committed link.

### 3.3. Helpers Keep Both Sides Synchronized

```java
public void addLine(OrderLine line) {
    if (line == null) {
        throw new IllegalArgumentException(
            "line is required"
        );
    }

    if (line.getOrder() != null) {
        throw new IllegalStateException(
            "Line already belongs to an order"
        );
    }

    lines.add(line);
    line.setOrder(this);
}
```

```java
public void removeLine(OrderLine line) {
    if (lines.remove(line)) {
        line.setOrder(null);
    }
}
```

A **domain method** controlling both the collection and the owning property is far more reliable than exposing public setters/collections for callers to mutate arbitrarily.

---

## 4. Differences with Unidirectional @OneToMany

JPA can map a unidirectional one-to-many:

```java
@OneToMany
@JoinColumn(name = "order_id")
private List<OrderLine> lines;
```

In this mapping, **there is no `mappedBy`**. Ownership semantics and SQL updates differ from bidirectional associations.

If a unidirectional one-to-many omits `@JoinColumn`, the provider may use a join table under default mapping rules.

### 4.1. Do Not Apply Rigid Rules to Every @OneToMany

The rule "the many side is always the owner" applies only to **bidirectional many-to-one/one-to-many** mappings per standard semantics. Unidirectional mappings manage association ownership differently.

### 4.2. Test the Actual Resulting DDL

When switching between bidirectional and unidirectional mappings, check:

- Is there a join table or an FK?
- Nullability and foreign-key constraints.
- SQL UPDATEs/DELETEs emitted by the provider.
- Orphan deletion.
- Add/remove operations.
- Schema migrations.

Never rely solely on checking the size of a Java collection.

---

## 5. @OneToOne and the Owning Side

A bidirectional one-to-one:

```java
@Entity
class Customer {

    @OneToOne(
        mappedBy = "customer",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private CustomerProfile profile;
}
```

```java
@Entity
class CustomerProfile {

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(
        name = "customer_id",
        nullable = false,
        unique = true
    )
    private Customer customer;
}
```

`CustomerProfile.customer` is the owning side due to `@JoinColumn`; `Customer.profile` is the inverse side due to `mappedBy`.

### 5.1. Replacing a Profile

When business logic replaces an old profile with a new one, helpers must update both sides. With `orphanRemoval = true`, the old profile can be scheduled for DELETE while the new profile persists via cascade.

### 5.2. Uniqueness and SQL Ordering

If the database enforces `UNIQUE(customer_id)`, swapping an old profile for a new one in the same flush can trigger a constraint violation depending on DELETE/INSERT timing and provider ordering.

Never assume `orphanRemoval` guarantees the old DELETE runs before the new INSERT in every case. Test on the target DB/driver and plan operation sequencing appropriately.

### 5.3. @MapsId / Shared Primary Key

With one-to-one using a shared primary key, `@MapsId` ties the dependent entity's identity to the parent. Replace/reparent operations have distinct constraints; do not blindly apply patterns from nullable FKs.

---

# Part II — Testable Sample Mapping

## 6. Designing the PurchaseOrder Entity

Examples use Java 17+, Jakarta Persistence 3.x, PostgreSQL, and Hibernate for integration testing. Core rules regarding owning side / cascade / `orphanRemoval` come from JPA; specific test settings may vary by provider.

```java
package com.example.jpa.relationship;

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

    @Column(name = "order_code",
            nullable = false,
            unique = true)
    private String orderCode;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String orderCode) {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException(
                "orderCode is required"
            );
        }
        this.orderCode = orderCode;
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
        if (line == null) {
            throw new IllegalArgumentException(
                "line is required"
            );
        }

        if (line.getOrder() != null) {
            throw new IllegalStateException(
                "Line already belongs to an order"
            );
        }

        lines.add(line);
        line.setOrder(this);
    }

    public void removeLine(OrderLine line) {
        if (lines.remove(line)) {
            line.setOrder(null);
        }
    }
}
```

### 6.1. Why Avoid Exposing a Mutable Collection?

```java
Collections.unmodifiableList(lines)
```

prevents callers from executing:

```java
order.getLines().clear();
```

while bypassing updates to `OrderLine.order`.

Domain methods provide a single gateway to uphold invariants on both sides.

### 6.2. Do Not Arbitrarily Add an orderCode Setter

In this example, `orderCode` is a stable business identity. If business rules allow editing it, add an appropriate domain method, constraints, and tests.

### 6.3. What Does CascadeType.ALL Do?

`ALL` encompasses the cascade types supported by Jakarta Persistence: `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, and `DETACH`.

`ALL` is used here because `OrderLine`'s lifecycle depends entirely on `PurchaseOrder`. **Do not default to `ALL` for every association**, especially links to shared entities.

---

## 7. Designing the OrderLine Entity

```java
package com.example.jpa.relationship;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "order_id",
        nullable = false
    )
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(name = "unit_price", nullable = false)
    private BigDecimal unitPrice;

    protected OrderLine() {
    }

    public OrderLine(
            String sku,
            BigDecimal unitPrice) {

        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "sku is required"
            );
        }

        if (unitPrice == null ||
                unitPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "unitPrice must be non-negative"
            );
        }

        this.sku = sku;
        this.unitPrice = unitPrice;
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

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    // Package-private: only aggregate methods should
    // explicitly configure the association.
    void setOrder(PurchaseOrder order) {
        this.order = order;
    }
}
```

### 7.1. Owning Side

`OrderLine.order` is the owning side because it maps `@ManyToOne` with `@JoinColumn`.

### 7.2. Non-Null Foreign Key

```java
optional = false
@JoinColumn(nullable = false)
```

along with database `NOT NULL` ensure an `OrderLine` cannot durably exist without a `PurchaseOrder`.

Yet `@JoinColumn(nullable=false)` is only metadata and does not prove the production schema enforces `NOT NULL`. Verify the real DDL/migrations.

### 7.3. Do Not Carelessly Place `CascadeType.REMOVE` on ManyToOne

Putting REMOVE cascade on the child side:

```java
@ManyToOne(cascade = CascadeType.REMOVE)
private PurchaseOrder order;
```

means deleting one line could propagate to deleting the entire parent—almost always **wrong semantically**. Cascade follows the direction in which it is declared; it does not infer parent/child ownership.

### 7.4. Notes on equals/hashCode

This example does not override `equals/hashCode`, so `List.remove(line)` within the same persistence context relies on object identity. In real projects:

- With `Set`, `equals/hashCode` governs membership and removal.
- Never compute hash codes from mutable/generated IDs such that an element's hash changes after `persist()`.
- Never include lazy associations or entire collections in `equals/hashCode`.
- If using business-key equality, keys must have stable semantics.

Failures where `remove()` fails to update a collection may stem from `equals/hashCode`, not `orphanRemoval`.

---

## 8. Corresponding DDL

PostgreSQL example:

```sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT
       AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT
       AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(255) NOT NULL,
    unit_price NUMERIC(19,2) NOT NULL,
    CONSTRAINT fk_order_lines_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_orders(id)
);
```

`ON DELETE CASCADE` is omitted in this example so tests clearly observe JPA cascade remove and orphan deletion. Production schemas may choose differently, yet behavior must be tested explicitly.

### 8.1. `ON DELETE CASCADE` Is DB Behavior

Adding:

```sql
FOREIGN KEY (order_id)
REFERENCES purchase_orders(id)
ON DELETE CASCADE
```

lets the database delete lines when the parent row is DELETEd, even without JPA REMOVE cascade.

This **is not equivalent** to JPA cascade regarding entity callbacks and persistence context state.

### 8.2. Tests Must Identify the Source of Deletion

If the goal is testing `CascadeType.REMOVE`, database `ON DELETE CASCADE` can make a "parent delete → children vanish" test pass green even if the ORM issued no child DELETE.

Understand the DDL, and if you want to verify provider-emitted SQL, use logging or JDBC instrumentation in a dedicated provider-specific test.

---

# Part III — Integration Test Configuration

## 9. Why Is a Real Database Needed?

Unit tests do not initialize an EntityManager:

```java
PurchaseOrder order = new PurchaseOrder("PO-1");
OrderLine line = new OrderLine(
    "SKU-A",
    new BigDecimal("10.00")
);

order.addLine(line);

assertSame(order, line.getOrder());
assertEquals(1, order.getLines().size());
```

This is great for verifying **domain helpers**. However, it does not test:

- `mappedBy` references the right property.
- FKs are written properly.
- Cascade PERSIST works in the JPA provider.
- Orphan rows are deleted after flush/commit.
- SQL constraints allow the operation.
- Transaction commit/rollback.
- Data accuracy when opened in a fresh context.

Integration tests require an `EntityManagerFactory`, driver, and matching database.

### 9.1. Do Not Only Check `em.contains(line)`

`contains` shows whether the instance is managed in the context. It does not prove rows committed or foreign keys are right.

### 9.2. Do Not Only Check `getLines().size()`

The L1 collection can contain elements even if the owning FK is unsynchronized; reload after commit.

### 9.3. Complementary Test Types

| Test | Purpose |
| --- | --- |
| Domain helper unit test | Both Java sides stay synchronized |
| JPA integration test | Provider writes relationships, cascade, and orphanRemoval accurately |
| Schema migration integration test | FK/NOT NULL/UNIQUE actually exist |
| SQL instrumentation test | Inspects SQL statement types and order if optimizing |
| API/service test | Business transactions, authorization, and HTTP errors |

---

## 10. Testcontainers + PostgreSQL + JUnit 5

Illustrative setup:

```java
package com.example.jpa.relationship;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import java.util.HashMap;
import java.util.Map;

@Testcontainers
class RelationshipMappingIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    static EntityManagerFactory emf;

    @BeforeAll
    static void createFactory() {
        Map<String, Object> properties = new HashMap<>();

        properties.put(
            "jakarta.persistence.jdbc.driver",
            "org.postgresql.Driver"
        );
        properties.put(
            "jakarta.persistence.jdbc.url",
            postgres.getJdbcUrl()
        );
        properties.put(
            "jakarta.persistence.jdbc.user",
            postgres.getUsername()
        );
        properties.put(
            "jakarta.persistence.jdbc.password",
            postgres.getPassword()
        );

        // ONLY for isolated test databases.
        properties.put(
            "hibernate.hbm2ddl.auto",
            "create-drop"
        );

        emf = Persistence.createEntityManagerFactory(
            "relationship-it",
            properties
        );
    }

    @AfterAll
    static void closeFactory() {
        if (emf != null) {
            emf.close();
        }
    }

    // @Test methods and helpers reside in this class.
}
```

This example depends on Hibernate, pgJDBC, JUnit 5, and Testcontainers PostgreSQL/JUnit Jupiter. Versions should be managed via project BOM / dependency management.

### 10.1. Test Persistence Unit

`src/test/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">

    <persistence-unit
        name="relationship-it"
        transaction-type="RESOURCE_LOCAL">

        <provider>
            org.hibernate.jpa.HibernatePersistenceProvider
        </provider>

        <class>
            com.example.jpa.relationship.PurchaseOrder
        </class>
        <class>
            com.example.jpa.relationship.OrderLine
        </class>

        <exclude-unlisted-classes>true</exclude-unlisted-classes>
    </persistence-unit>
</persistence>
```

In the example, Java classes keep their fully qualified package names. Ensure `persistence.xml` sits in test resources and driver/provider dependencies are present.

### 10.2. `create-drop` Is Only for Isolated Tests

`hibernate.hbm2ddl.auto=create-drop` conveniently initializes test schemas, yet **is not a production migration strategy**.

For tests verifying production DDL, replace it with Flyway/Liquibase/SQL migrations and prevent Hibernate from auto-generating schemas that mask migration bugs.

### 10.3. Testcontainers Does Not Guarantee Full Production Parity Everywhere

A Postgres container gets far closer to PostgreSQL semantics than H2. Still verify exact versions, collations, extensions, constraints, isolation, and actual migrations.

---

## 11. Transaction and Fixture Helpers with Real Commits

Inside the same test class:

```java
private static <T> T inTransaction(
        java.util.function.Function<EntityManager, T> work) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        T value = work.apply(em);

        // DML errors may appear at flush.
        em.flush();

        // Errors can occur at commit, not only flush.
        em.getTransaction().commit();

        return value;

    } catch (RuntimeException ex) {
        try {
            if (em.getTransaction().isActive()) {
                em.getTransaction().rollback();
            }
        } catch (RuntimeException rollbackFailure) {
            ex.addSuppressed(rollbackFailure);
        }

        throw ex;

    } finally {
        em.close();
    }
}
```

Fixture creation helper:

```java
private static Long newOrderWithTwoLines() {
    String code =
        "PO-" + java.util.UUID.randomUUID();

    return inTransaction(em -> {
        PurchaseOrder order = new PurchaseOrder(code);

        order.addLine(new OrderLine(
            "SKU-A",
            new BigDecimal("12.50")
        ));
        order.addLine(new OrderLine(
            "SKU-B",
            new BigDecimal("7.00")
        ));

        em.persist(order);

        return order.getId();
    });
}
```

With `GenerationType.IDENTITY`, IDs are usually assigned when INSERT runs; in this stack `order.getId()` may already exist before flush. To avoid timing assumptions in other fixtures, call `em.flush()` before reading the ID.

### 11.1. Why Must Fixtures Commit?

If a fixture remains inside a test transaction and the test reads in the same persistence context, results may come from L1. Orphan deletion tests must inspect **persisted** objects and committed DB state.

### 11.2. Each Test Uses Unique Business Keys

`UUID` reduces collisions across parallel tests. Do not share `"PO-1"` across multiple tests without an explicit cleanup policy.

### 11.3. Never Share EntityManager Across Threads/Tests

`EntityManager` is not thread-safe. Each attempt/transaction uses a properly managed context. `EntityManagerFactory` may be shared and closed per lifecycle.

---

# Part IV — Owning Side Test Suite

## 12. Testing Domain Helpers Synchronize Both Sides

A unit test:

```java
@Test
void addLineUpdatesBothJavaSides() {
    PurchaseOrder order = new PurchaseOrder("PO-TEST");

    OrderLine line = new OrderLine(
        "SKU-X",
        new BigDecimal("5.00")
    );

    order.addLine(line);

    assertSame(order, line.getOrder());
    assertTrue(order.getLines().contains(line));
}
```

What is checked: `addLine` updates both the inverse collection and the owning property.

### 12.1. Remove Tests Must Also Check Both Sides

```java
@Test
void removeLineUnlinksBothJavaSides() {
    PurchaseOrder order = new PurchaseOrder("PO-TEST");

    OrderLine line = new OrderLine(
        "SKU-X",
        new BigDecimal("5.00")
    );

    order.addLine(line);
    order.removeLine(line);

    assertFalse(order.getLines().contains(line));
    assertNull(line.getOrder());
}
```

This is a Java relationship unit test; it does not check DB DELETE.

### 12.2. Do Not Check One Side and Assume the Other Is Right

If a helper only calls `lines.remove(line)` without setting `line.order = null`, collection assertions can pass even though the graph is inconsistent.

---

## 13. Testing Owning Side Persistence to the Database

Create a parent with two children, commit, then reload:

```java
@Test
void persistCascadesAndWritesOwningForeignKey() {
    Long orderId = newOrderWithTwoLines();

    EntityManager verify = emf.createEntityManager();

    try {
        PurchaseOrder saved =
            verify.find(PurchaseOrder.class, orderId);

        assertNotNull(saved);
        assertEquals(2, saved.getLines().size());

        for (OrderLine line : saved.getLines()) {
            assertNotNull(line.getId());
            assertEquals(
                orderId,
                line.getOrder().getId()
            );
        }
    } finally {
        verify.close();
    }
}
```

### 13.1. Why Is This Test Meaningful?

`newOrderWithTwoLines()` only calls:

```java
em.persist(order);
```

without calling `em.persist(line)` separately. Since both lines exist after commit, the test exercises `CascadeType.PERSIST` inside `CascadeType.ALL`.

Checking `line.getOrder().getId()` also verifies the association via the owning property.

### 13.2. Query Raw FK Columns If Verifying Specific Columns

A test can execute native SQL:

```java
@SuppressWarnings("unchecked")
List<Object[]> rows = verify.createNativeQuery(
    """
    SELECT id, order_id
    FROM order_lines
    WHERE order_id = ?
    """
)
.setParameter(1, orderId)
.getResultList();

assertEquals(2, rows.size());
```

Native queries verify physical schema/FK mappings without replacing JPA tests. With PostgreSQL, ID columns are usually returned by JDBC as matching numeric types; avoid blindly casting `Object[]` elements to `Long` if a driver may return another `Number`.

### 13.3. A Fresh Context Prevents L1 from Masking Bugs

A fresh post-commit context holds none of the fixture's Java collections. Results are reloaded from the database.

---

## 14. Testing Owning Association Reassignment

To test the owning side independently, use a mapping **without `orphanRemoval`** or work on another association suited for reparenting. With `orphanRemoval=true`, moving a child between parents raises a distinct **lifecycle** concern rather than a simple FK update.

Example dedicated mapping for a movable child:

```java
@Entity
class Task {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "project_id")
    private Project project;

    public void assignProject(Project project) {
        this.project = project;
    }
}
```

```java
@Entity
class Project {

    @Id
    private Long id;

    @OneToMany(mappedBy = "project")
    private List<Task> tasks = new ArrayList<>();
}
```

A test verifies:

1. Create two projects and one task under project A.
2. Commit.
3. In a new transaction, set the owning property `task.assignProject(projectB)`.
4. Synchronize both inverse collections using appropriate helpers.
5. Commit.
6. Open a fresh `EntityManager` and verify FK `task.project_id` points to B.
7. Verify A and B collections upon reload.

### 14.1. Do Not Use orphanRemoval to Demonstrate Reparenting

Once a child is considered orphaned upon removal from A, portable JPA semantics do not guarantee you can attach it immediately to B and expect an FK update instead of a DELETE.

Separating **dependent aggregate children** from **movable associations** keeps test contracts clear.

---

## 15. Negative Test: Mutating Only the Inverse Side

With `Task`/`Project` lacking `orphanRemoval`, you can craft an illustrative negative test:

```java
// After project A, project B, and task belonging to A
// have committed, open a new transaction.

Project b = em.find(Project.class, bId);
Task task = em.find(Task.class, taskId);

// Intentionally create an inconsistent Java graph:
b.getTasks().add(task);

// Omit calling task.assignProject(b).
```

After commit, if the JPA provider does not automatically update the owning property, the task still belongs to A when reloaded from the DB. More importantly, **portable applications must never rely on provider behavior for intentionally inconsistent bidirectional graphs**.

### 15.1. What Must Be Emphasized

- This test is a **negative/diagnostic test**, not a valid domain workflow.
- Do not design production logic around behavior in inconsistent states.
- Positive tests always update both sides.
- To protect the contract, focus on testing that public domain helpers prevent callers from mutating inverse collections directly.

### 15.2. Unit Tests Can Prevent This Mistake

Expose collections as unmodifiable and restrict owning-side setters, just like `PurchaseOrder`/`OrderLine`, so callers cannot easily create inconsistencies.

---

# Part V — Cascade PERSIST, MERGE, and REMOVE

## 16. Testing CascadeType.PERSIST

Mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
```

Test creates a new parent + new children, calling only:

```java
em.persist(parent);
```

After commit, check that children exist and FKs are accurate.

### 16.1. What Not to Do

If a test calls:

```java
em.persist(parent);
em.persist(child);
```

the child saves even without `PERSIST` cascade. That test **does not prove PERSIST cascade**.

### 16.2. Negative Test Without PERSIST Cascade

In another model:

```java
@OneToMany(mappedBy = "parent")
private List<Child> children;
```

Persisting only the parent will not automatically cascade-persist new children via this association. Depending on the owning FK and operations, new rows may not appear or the provider may throw an error regarding transient references / unsaved instances.

Do not hardcode a specific exception class unless provider and mapping are fixed; assert the final data contract and appropriate cause.

---

## 17. Testing CascadeType.MERGE

With a detached graph:

```java
PurchaseOrder detached = ...;
```

`em.merge(detached)` propagates merge to children when the association specifies `CascadeType.MERGE`.

### 17.1. Merge Returns a New Managed Instance

```java
PurchaseOrder managed =
    em.merge(detached);
```

`managed` is the instance to use inside the current context. `detached` does not become managed merely by calling `merge`.

### 17.2. Do Not Mask Behavior with Separate Persists

To test cascade `MERGE`, commit a fixture, close the context, modify the detached graph validly, open a new transaction calling **only** `em.merge(detached)`, commit, and reload in another context.

### 17.3. Risks of Merging Detached Graphs

- A collection missing a child may be interpreted as removing the child depending on graph/state and provider.
- With `orphanRemoval`, merging a graph missing elements can trigger DELETE under applicable semantics.
- An unloaded lazy collection does not mean the user intended to delete everything.
- Never merge raw client DTOs into an entity graph without controlling ownership, versions, and authorization.

### 17.4. Simple Update Test

A model variant with a domain setter on `OrderLine.unitPrice` can test modifying the detached child's price, merging the parent, committing, and reloading the price.

Inspect both parent and child from a fresh context; do not assert only fields on the detached object.

---

## 18. Testing CascadeType.REMOVE

In the mapping:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE
)
```

`em.remove(order)` propagates removal to lines along the cascaded association.

With the `CascadeType.ALL` model:

```java
@Test
void removingParentDeletesDependentLines() {
    Long orderId = newOrderWithTwoLines();

    inTransaction(em -> {
        PurchaseOrder order =
            em.find(PurchaseOrder.class, orderId);

        em.remove(order);
        return null;
    });

    EntityManager verify = emf.createEntityManager();

    try {
        assertNull(
            verify.find(PurchaseOrder.class, orderId)
        );

        Number count = (Number) verify
            .createNativeQuery(
                """
                SELECT COUNT(*)
                FROM order_lines
                WHERE order_id = ?
                """
            )
            .setParameter(1, orderId)
            .getSingleResult();

        assertEquals(0L, count.longValue());
    } finally {
        verify.close();
    }
}
```

### 18.1. This Test Checks Lifecycle Cascade

The parent is deleted directly—the scenario where `CascadeType.REMOVE` applies.

### 18.2. OrphanRemoval Also Has Semantics When Removing Parent

In one-to-many / one-to-one with `orphanRemoval = true`, remove operations can cascade to targets per JPA semantics. Consequently, in a mapping combining **both** `CascadeType.REMOVE` and `orphanRemoval=true`, deleting only the parent and seeing children vanish does not **isolate** each mechanism's individual effect.

To test each mechanism independently, use separate mappings/fixtures:

- Cascade REMOVE enabled, orphanRemoval disabled.
- Cascade REMOVE disabled, orphanRemoval enabled.
- Both disabled.
- Controlled database FK behaviors.

### 18.3. Do Not Place REMOVE Cascade on Shared Entities

A `PurchaseOrder` references shared `Customer`, `Product`, or `Category` records; deleting an order **must not delete customers/products** if those entities have independent lifecycles.

Cascade `REMOVE` is particularly hazardous on `@ManyToMany` where targets are shared across multiple parents.

---

## 19. CascadeType.ALL and Lifecycle Scope

`ALL` typically fits true child entities owned by an aggregate, such as line items existing solely as part of an order.

It is usually unsuitable for:

- `Order.customer`: customers exist independently.
- `OrderLine.product`: products are referenced by many order lines.
- `Employee.department`: departments have independent lifecycles.
- Many-to-many shared tags/categories.
- Reference/master data.

### 19.1. Test Business Ownership Before Choosing Cascade

Key question:

> If the parent is deleted, should the target be deleted from the database?

If the answer is **no**, be cautious with `REMOVE`/`ALL` and `orphanRemoval`.

### 19.2. Cascade Is Directional

Setting `cascade=ALL` on `Order.lines` does not mean `em.persist(line)` automatically persists `order` if `line.order` lacks `PERSIST` cascade.

Never assume "the relationship has cascade somewhere" means it propagates bidirectionally.

---

# Part VI — orphanRemoval

## 20. The Core Contract of orphanRemoval

In the model:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

When an **already-persisted** line is detached from the association inside a valid context, it is marked for deletion per JPA orphan-removal semantics when the provider synchronizes.

### 20.1. Removing from Association vs. Removing Parent

```java
order.removeLine(line);
```

The parent survives; the child is detached and may be DELETEd.

Whereas:

```java
em.remove(order);
```

The parent is deleted, and children may be deleted via cascade/lifecycle semantics.

### 20.2. orphanRemoval Applies Only to Appropriate Relationships

JPA supports orphan removal on `@OneToOne` and `@OneToMany`.

Do not configure `orphanRemoval` on `@ManyToMany` or `@ManyToOne`, as Jakarta Persistence does not provide that attribute on them.

### 20.3. Do Not Confuse This Setting with DB FK ON DELETE

`orphanRemoval=true` belongs to the ORM lifecycle; database `ON DELETE CASCADE` is a constraint action triggered when the parent row is deleted.

Removing a child from a collection while the parent remains is not a case DB `ON DELETE CASCADE` handles directly.

---

## 21. Testing Deletion of Existing Orphans

This test is especially critical: the child was persisted and committed in a prior transaction.

```java
@Test
void removingPersistedChildDeletesOnlyThatChild() {
    Long orderId = newOrderWithTwoLines();

    Long removedLineId = inTransaction(em -> {
        PurchaseOrder order =
            em.find(PurchaseOrder.class, orderId);

        OrderLine target = order.getLines().stream()
            .filter(line -> "SKU-A".equals(line.getSku()))
            .findFirst()
            .orElseThrow();

        Long id = target.getId();

        order.removeLine(target);

        assertFalse(
            order.getLines().contains(target)
        );
        assertNull(target.getOrder());

        return id;
    });

    EntityManager verify = emf.createEntityManager();

    try {
        assertNull(
            verify.find(OrderLine.class, removedLineId)
        );

        PurchaseOrder saved =
            verify.find(PurchaseOrder.class, orderId);

        assertNotNull(saved);
        assertEquals(1, saved.getLines().size());
        assertEquals(
            "SKU-B",
            saved.getLines().get(0).getSku()
        );
    } finally {
        verify.close();
    }
}
```

### 21.1. What the Test Proves

- The parent row still exists.
- The child detached from the relationship is gone from the DB.
- The remaining child still exists.
- Database state is verified **after commit** via a fresh `EntityManager`.

### 21.2. Why Is This Test Isolated from CascadeType.REMOVE?

Inside this transaction, **`em.remove(order)` is never called**. Only the child is detached from the association.

Hence, when the child is DELETEd, it reflects `orphanRemoval` behavior rather than cascade remove triggered by deleting the parent.

### 21.3. Do Not Assert DELETE SQL Runs Immediately Inside removeLine

```java
order.removeLine(target);
```

primarily updates state in the persistence context. The SQL DELETE typically occurs at flush or commit; exact timing depends on the provider.

---

## 22. How Does orphanRemoval=false Differ?

If the mapping is:

```java
@OneToMany(
    mappedBy = "order",
    orphanRemoval = false
)
private List<OrderLine> lines;
```

removing an element from the collection does not instruct the ORM to DELETE that row.

If the helper also calls `line.setOrder(null)`:

- With a **nullable** FK, the provider can UPDATE `order_id` to NULL when the owning property synchronizes.
- With a `NOT NULL` FK, the database will reject the UPDATE.
- If only the inverse collection is modified without updating the owning property, the database may retain the old link.

### 22.1. Tests Must Match the Model

Do not map `nullable=false` and expect `orphanRemoval=false` to turn a child into a valid unattached `order_id=NULL` row.

If business rules permit a child to exist independently, design the FK and domain invariants accordingly.

### 22.2. What Does orphanRemoval=true Solve?

It models a **dependent lifecycle**: the child has no meaningful existence separate from its parent.

Do not enable it merely to dodge a `NOT NULL` error without deciding on a data-deletion policy.

---

## 23. Removing a New Unpersisted Child

Per JPA semantics, `orphanRemoval` does not require a remove operation on targets still in **new**, **detached**, or **removed** states in the specified cases.

Example:

```java
PurchaseOrder order = new PurchaseOrder("PO-TEMP");

OrderLine line = new OrderLine(
    "SKU-TEMP",
    new BigDecimal("1.00")
);

order.addLine(line);
order.removeLine(line);

em.persist(order);
```

If `line` was merely a new object removed from the collection **before persist**, there is normally no row for `line` to DELETE.

### 23.1. Do Not Confuse New Objects with Managed Persistent Orphans

A unit test creating `new OrderLine`, removing it from the collection, and asserting no row exists is insufficient to prove orphan removal works.

**Tests must use an already-persisted child** to verify DELETE upon orphan creation.

---

## 24. Do Not Reparent an Orphan Immediately When orphanRemoval=true

A hazardous pattern:

```java
orderA.removeLine(line);
orderB.addLine(line);
```

With `orphanRemoval=true`, the child may already be treated as orphaned when detached from A. Portable applications **should not reassign an orphaned entity to another relationship** or attempt to re-persist it relying on specific SQL ordering.

### 24.1. Why Is It Dangerous?

- The provider may schedule a DELETE for `line`.
- The FK may be updated and then deleted, or trigger a constraint conflict.
- The in-memory graph may look as if the child moved to B.
- Database state after flush/commit may be unpredictable or fail.
- Behavior may vary across providers and versions.

### 24.2. If Business Rules Require Moving a Child

Three design options exist:

1. **Disable `orphanRemoval`** for associations where children can relocate, and manage reassignment explicitly.
2. Express the move as a distinct workflow with controlled lifecycle without reattaching a delete-scheduled orphan in the same attempt.
3. Create a new child on parent B and delete the old child on A if business semantics mean moving/copying data rather than reusing the exact same persistent identity.

Choose based on domain semantics, not just whatever makes Hibernate pass one test.

---

## 25. `clear()` and Replacing the Entire Collection

Suppose:

```java
order.getLines().clear();
```

If the mapping allows direct collection mutation and `orphanRemoval=true`, the provider can delete all managed children upon synchronizing the association.

However, this pattern carries major risk if the collection was only **partially loaded**, a DTO omitted data, or an update request did not distinguish "field omitted" from "delete all."

### 25.1. Expose Intention-Revealing Domain Methods

Instead of a public mutable collection, provide:

```java
public void removeAllLines() {
    for (OrderLine line : new ArrayList<>(lines)) {
        removeLine(line);
    }
}
```

This illustrative snippet resides inside `PurchaseOrder` alongside the other domain helpers.

### 25.2. Bulk Removal Tests Must Verify the DB

Create 3 persisted children, call `removeAllLines` in a new transaction, commit, reopen, and assert zero children while the parent remains.

### 25.3. Replacing the Collection Reference Is Not Always Harmless

Providers like Hibernate manage special collection wrappers. Replacing the entire collection instance via:

```java
this.lines = new ArrayList<>(newLines);
```

can alter orphan tracking or lifecycle behavior, and even cause provider exceptions in some mappings.

Prefer mutating managed collections via controlled domain methods and test against the real provider.

---

# Part VII — Testing Flush, Commit, and Rollback

## 26. Flush Is Not Commit

A test may execute:

```java
em.getTransaction().begin();

PurchaseOrder order =
    em.find(PurchaseOrder.class, orderId);

order.removeLine(target);

em.flush();
```

After flush, the SQL DELETE may have been sent, yet the transaction has not committed.

### 26.1. Verify Commit Using a Fresh Context

```text
Tx A:
  load order
  remove line
  flush
  commit

EM B:
  find deleted line -> null
```

Tests must commit successfully and query in EM B to verify the final persisted state.

### 26.2. L1 Can Yield Misleading Conclusions

After `em.remove(line)`, `em.find(lineId)` in the same context can reflect the removed state without proving the DB committed.

### 26.3. Rollback Undoes DB Changes, Not Java Objects

```java
em.getTransaction().begin();

order.removeLine(line);
em.flush();
em.getTransaction().rollback();
```

After rollback, the DB does not retain the rolled-back DELETE. Yet Java `order.getLines()` may still be missing the line; the old object graph does not rewind automatically.

Reopen a fresh context to inspect committed state.

---

## 27. Testing That Rollback Does Not Permanently Delete Orphans

Scenario:

1. Create an order with two lines, commit.
2. Transaction A loads the order and removes one line.
3. `flush()`.
4. Roll back A.
5. Fresh `EntityManager` B reads the order.
6. Assert both lines still exist in the DB.

The goal is separating **flushed SQL** from **committed DB state**.

### 27.1. Avoid Verifying with the Same Java Object

Asserting:

```java
assertEquals(1, order.getLines().size());
```

right after rollback checks Java state, not the DB.

### 27.2. When Rollback Also Fails

If network/DB connections drop, transaction outcomes become ambiguous. Standard integration tests assume rollback succeeds, whereas production error handling must account for commit ambiguity and idempotency.

---

## 28. Exceptions Can Surface at Persist, Flush, or Commit

With generated identifiers and database constraints:

- `persist()` may issue an early INSERT to obtain an ID.
- `flush()` is typically where pending SQL executes.
- `commit()` can surface errors from delayed flushes or deferred constraints.

Do not write integration tests like:

```java
assertThrows(
    PersistenceException.class,
    () -> em.remove(order)
);
```

if the error actually occurs only at flush/commit.

Wrap the proper unit of work:

```java
assertThrows(
    RuntimeException.class,
    () -> {
        em.remove(order);
        em.flush();
        em.getTransaction().commit();
    }
);
```

Then **classify the exact root cause** rather than asserting an arbitrary `RuntimeException`: network errors or missing tables can otherwise produce false greens.

### 28.1. Discard Failed Contexts

After a failed flush/commit, the transaction may be rollback-only or aborted. Roll back, close the EM, and open a fresh context; never attempt further SQL checks inside a failed transaction.

---

# Part VIII — Testing Multiple Association Types

## 29. One-to-One orphanRemoval

A model:

```java
@Entity
class Account {

    @Id
    private Long id;

    @OneToOne(
        mappedBy = "account",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private AccountProfile profile;

    public void removeProfile() {
        if (profile != null) {
            profile.setAccount(null);
            profile = null;
        }
    }
}
```

```java
@Entity
class AccountProfile {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(
        name = "account_id",
        nullable = false,
        unique = true
    )
    private Account account;

    void setAccount(Account account) {
        this.account = account;
    }
}
```

This sketch requires matching constructors, ID generation, and DDL before running.

### 29.1. Test Case

- Create Account + Profile, persist parent, commit.
- Reload and verify the profile's owning FK is right.
- New transaction calls `account.removeProfile()`.
- Flush/commit.
- Fresh EM: Account still exists, Profile was deleted.
- Verify no Profile row references the account.

### 29.2. Do Not Test Removal by Deleting Account

Calling only `em.remove(account)` fails to distinguish orphan deletion from detaching the profile.

### 29.3. Test Replacing with a New Profile

This test must account for uniqueness and SQL ordering constraints as noted earlier; do not assume every mapping can replace old and new in a single flush.

---

## 30. Many-to-Many: Do Not Use orphanRemoval

Example:

```java
@ManyToMany
@JoinTable(
    name = "article_tags",
    joinColumns = @JoinColumn(name = "article_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private Set<Tag> tags = new HashSet<>();
```

One tag can be referenced by many articles.

### 30.1. Removing the Association Differs from Deleting the Target

```java
article.getTags().remove(tag);
```

normally means deleting the link in the join table, **not** deleting the `tags` row.

### 30.2. `orphanRemoval` Does Not Exist on @ManyToMany

Do not look for ways to enable it to auto-delete Tags. Targets may still be used by other articles.

### 30.3. Cascade REMOVE Can Be Dangerous

If deleting an article cascades `REMOVE` to tags, the database may try to delete tags still referenced by other articles, causing FK errors or losing shared data.

Tests must verify deleting an article **does not delete shared tags** when domain rules forbid it.

### 30.4. Owning Side of Many-to-Many

One side owns the join table mapping while the other uses `mappedBy`. Regardless of which side is domain parent or child, verify join-table rows after commit in a fresh context.

---

## 31. @ElementCollection Is Not Entity orphanRemoval

Example:

```java
@ElementCollection
@CollectionTable(
    name = "order_notes",
    joinColumns = @JoinColumn(name = "order_id")
)
@Column(name = "note")
private List<String> notes = new ArrayList<>();
```

Elements are **value objects / basic values**, not entities with `@Id` and independent lifecycles.

Removing an element from `@ElementCollection` causes the provider to update the collection table, yet it is not the same `orphanRemoval` mechanism as on `@OneToMany` entity associations.

### 31.1. Test by Mapping Type

For value collections: verify rows in the collection table.

For dependent entities: verify entity rows are DELETEd per `orphanRemoval`.

Do not apply identical lifecycle assertions to both.

---

# Part IX — Spring Data JPA and Test Transactions

## 32. `@DataJpaTest` Defaults to Transaction Rollback

In Spring Boot:

```java
@DataJpaTest
class PurchaseOrderRepositoryTest {

    @Autowired
    TestEntityManager testEm;

    @Test
    void createsOrder() {
        PurchaseOrder order =
            new PurchaseOrder("PO-TEST");

        order.addLine(new OrderLine(
            "SKU-A",
            new BigDecimal("10.00")
        ));

        testEm.persistAndFlush(order);

        assertNotNull(order.getId());
    }
}
```

This is valid for many in-transaction checks, yet **normally defaults to rolling back when the test finishes**.

### 32.1. Risk When Verifying Committed State

`persistAndFlush()` **is not commit**. Querying via the same EntityManager or transaction can show data not yet visible to other transactions.

### 32.2. When Real Commits Are Needed

You can:

- Use a test method without an outer test transaction, wrapping operations in `TransactionTemplate`.
- Use `TestTransaction` if supported by the test framework and properly configured.
- Use `@SpringBootTest` with real service-managed transaction boundaries.
- Use JPA `RESOURCE_LOCAL` tests as shown earlier.

Design cleanup/fixture isolation because committed rows will not be rolled back by the test framework.

### 32.3. Avoid Accidental Nested Spring Transactions

If a `@Transactional` service is invoked inside an outer transactional test, it may join the test's transaction instead of committing independently, undermining post-commit cascade/orphan persistence verification.

### 32.4. TestEntityManager.clear() Does Not Commit

`clear()` only detaches entities. It forces reloads within the same transaction in certain cases, yet **does not turn uncommitted data into committed state**.

---

## 33. TransactionTemplate Creates Two Independent Phases

With Spring JPA:

```java
TransactionTemplate tx =
    new TransactionTemplate(transactionManager);
```

Create + commit:

```java
Long orderId = tx.execute(status -> {
    PurchaseOrder order = new PurchaseOrder(
        "PO-" + UUID.randomUUID()
    );

    order.addLine(new OrderLine(
        "SKU-A",
        new BigDecimal("10.00")
    ));

    em.persist(order);
    em.flush();
    return order.getId();
});
```

Once `execute` returns normally, the callback transaction has completed per template semantics.

Verify in another transaction:

```java
Integer lines = tx.execute(status -> {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, orderId);

    return order.getLines().size();
});

assertEquals(1, lines);
```

`em` illustrates a Spring-injected transaction-aware `EntityManager` proxy. This snippet belongs in a test/service wired with an appropriate `transactionManager` and **no outer transaction** accidentally merging both callbacks into one transaction.

### 33.1. Mind REQUIRED Propagation

`TransactionTemplate` defaults to `REQUIRED` propagation; if an active transaction already exists, it joins rather than creating a new transaction.

When a test requires two independent transactions, verify the outer boundary rather than assuming two `execute()` calls guarantee separation.

---

# Part X — Pitfalls Producing False-Green Tests

## 34. Inspecting Only the Object Graph in the Same Context

```java
order.addLine(line);

assertSame(order, line.getOrder());
assertEquals(1, order.getLines().size());
```

Great for unit tests, **insufficient** for JPA integration tests.

## 35. Calling flush Without commit

```java
em.persist(order);
em.flush();
```

Does not prove committed state. Commit and read from a fresh context.

## 36. Calling persist Separately on Child in a Cascade Test

```java
em.persist(order);
em.persist(line);
```

The test passes even if the parent lacks `PERSIST` cascade. To test cascade, persist only the root.

## 37. Deleting Only the Parent When Testing orphanRemoval

```java
em.remove(order);
```

Tests cascade `REMOVE` or DB `ON DELETE CASCADE`, not **removing a child from the association while the parent survives**.

## 38. Database FK ON DELETE CASCADE Masking ORM Behavior

Parent deleted, children vanish due to a DB trigger/constraint. To test JPA `REMOVE` cascade independently, control the schema or inspect provider SQL.

## 39. Testing with a New Unpersisted Child

Creating a new line and removing it from the collection before persisting the parent leaves no persisted orphan to delete. Does not prove `orphanRemoval`.

## 40. Moving a Child Between Parents with orphanRemoval=true

The provider may schedule child DELETE. Never treat this as a portable owning-FK update test.

## 41. Failing to Update the Owning Property

The Java inverse collection updates while the FK may remain unchanged. Public helpers must keep both sides synchronized.

## 42. equals/hashCode Causing Set.remove to Fail

An entity transitioning from null ID to a generated ID can change hash codes if `hashCode` directly uses a mutable ID. When `Set.remove()` fails to locate the item, orphan removal detects no association change.

## 43. Swapping the Collection Reference

Hibernate-managed collection wrappers carry tracking semantics. Replacing the collection instance carelessly breaks orphan tracking. Use domain methods.

## 44. Treating Bulk DELETE Queries Like em.remove()

```java
em.createQuery(
    "DELETE FROM OrderLine l WHERE l.order.id = :id"
)
.setParameter("id", orderId)
.executeUpdate();
```

Bulk JPQL DML lacks per-entity lifecycle/cascade semantics. Managed entities can grow stale; never use bulk queries to test `orphanRemoval`.

## 45. Using H2 Auto-Generated Schemas to Prove PostgreSQL Migrations

H2/ORM-generated DDL can differ from production FK/unique constraints. Test real migrations when production schema fidelity matters.

## 46. Asserting Exact SQL DELETE/UPDATE Ordering Portably

JPA does not promise fixed SQL ordering. If SQL order matters for optimization or driver quirks, document provider/dialect/version and test at the right layer.

## 47. Testing with Outer @Transactional Assuming Real Commit

The test framework rolls back the outer transaction, meaning fixtures never committed. Commit visibility questions demand independent boundaries.

---

# Part XI — Scenario Matrix and Test Strategies

## 48. Recommended Test Matrix

| Scenario | Primary operation | Must verify after commit |
| --- | --- | --- |
| Add new child to new parent | `parent.addLine(child); em.persist(parent)` | Both parent and child exist, FK accurate |
| Add new child to managed parent | `addLine` + appropriate cascade | New child row, owning FK accurate |
| Remove persisted child | `parent.removeLine(child)` | Child DELETEd, parent remains |
| Remove parent | `em.remove(parent)` | Parent gone; children handled per cascade/DB policy |
| Missing PERSIST cascade | Persist parent only | Do not assume child persists |
| Without orphanRemoval | Detach child | Do not assume child DELETEs |
| Update owning FK (movable model) | Set owning association | FK points to new parent |
| Inverse-only mutation | Diagnostic negative test | Never rely on inconsistent graphs |
| One-to-one remove profile | Null both inverse/owning properly | Profile DELETEd, account remains |
| Many-to-many remove tag | Remove join association | Join row gone, shared Tag remains |
| ElementCollection remove | Remove value | Collection table accurate |
| Remove new transient child | Add then remove before persist | No persisted row needs DELETE |
| Orphan remove + rollback | Remove, flush, rollback | DB row still exists |
| Merge detached parent | Merge valid graph | Child updates per cascade MERGE |
| Bulk DML | JPQL/native UPDATE/DELETE | Separate L1 sync, no default cascade |
| Test schema constraints | Invalid FK/NOT NULL operation | DB rejects with right constraint |
| Concurrent edits | Two transactions | Conflict/rollback per locking policy |
| Soft delete | Domain-specific update | No automatic orphan removal |
| Paginated collection | Fetch graph/slice | Do not delete children outside intentionally updated slice |

---

## 49. Practical Fault Diagnosis

### Symptom: Child Is Not Inserted

Check:

- Is `CascadeType.PERSIST` present on the persisted association?
- Was `em.persist(parent)` called, or was only an object graph built?
- Does the child's owning property reference the parent?
- Did the transaction flush/commit?
- Is the child in the same persistence unit with valid mappings?
- Are FK/NOT NULL values missing?

### Symptom: Child Exists with order_id NULL

Check:

- Was `OrderLine.order` set?
- Does `mappedBy` name the right property?
- Did code mutate only the parent inverse collection?
- Is the DB FK mistakenly nullable?
- Did native DML or bulk updates alter state?

### Symptom: Removed from Collection Yet DB Row Remains

Check:

- Is `orphanRemoval=true` set on the right association?
- Was the child already persisted or still transient?
- Did the collection actually remove the element?
- Did `Set`/`List` `equals/hashCode` prevent removal?
- Did flush/commit run?
- Did the test read from a fresh context?
- Did the helper update the owning side?

### Symptom: FK NOT NULL Violation When Removing Child

Likely `orphanRemoval=false` while the helper sets the child's FK to null. If the domain expects child deletion, consider `orphanRemoval` and test DELETE; if children can live independently, revisit nullability/policy.

### Symptom: Deleting Parent Wipes Shared Data

`CascadeType.REMOVE`/`ALL` may be placed on an association to a shared entity, or DB `ON DELETE CASCADE` is too broad. Revisit domain ownership and test negative cases.

### Symptom: Tests Pass Locally Yet Production Behaves Differently

Possible causes:

- Different Hibernate/JPA provider versions.
- Test schema generated by Hibernate instead of migrations.
- Different FK `ON DELETE` rules.
- Different DB isolation/collation.
- `@DataJpaTest` rolling back without real commits.
- Tests asserting only Java collections.

---

# Part XII — Exercises with Solutions

## 50. Scenario Questions

### Exercise 1. Which side owns the FK in a bidirectional OneToMany?

**Solution:** `OrderLine.order` with `@ManyToOne/@JoinColumn`; parent `lines` using `mappedBy` is inverse.

### Exercise 2. Is `mappedBy="order_id"` correct?

**Solution:** Wrong unless there is a Java property named `order_id`. `mappedBy` points to the owning property `order`.

### Exercise 3. Is `order.getLines().add(line)` enough?

**Solution:** No. Also update `line.order` and verify the FK after commit.

### Exercise 4. What should domain helpers do?

**Solution:** Update the collection and set/clear the owning association simultaneously, keeping the Java graph consistent.

### Exercise 5. Does `CascadeType.PERSIST` switch ownership?

**Solution:** No. Cascade lifecycle propagation is independent of association ownership.

### Exercise 6. Persisting only the parent still saves the child?

**Solution:** That is an appropriate way to test `PERSIST` cascade when mappings, graph, and transactions are right.

### Exercise 7. Persisting parent then persisting child separately?

**Solution:** Does not prove `PERSIST` cascade; the child may exist because of the separate `persist` call.

### Exercise 8. Does deleting parent and seeing child disappear prove orphanRemoval?

**Solution:** It fails to separate `REMOVE` cascade, orphan semantics, or DB `ON DELETE CASCADE`.

### Exercise 9. How to accurately test orphanRemoval?

**Solution:** Persist/commit parent and child; in a new transaction detach the child from the association and commit; fresh EM verifies the child was DELETEd while the parent survived.

### Exercise 10. A new child removed from collection before persist?

**Solution:** No persisted row needs DELETE; insufficient to test `orphanRemoval`.

### Exercise 11. `orphanRemoval=false` with nullable child FK?

**Solution:** When the owning association is set to null, the DB can store an unattached child if policy/schema allow; no automatic DELETE.

### Exercise 12. `orphanRemoval=false` with NOT NULL FK?

**Solution:** Detaching the child by nulling the FK triggers a constraint violation. Fix lifecycle policy or schema.

### Exercise 13. Adding an orphaned child to another parent?

**Solution:** Do not rely on this behavior when `orphanRemoval=true`. Use a model permitting reparenting or a different workflow.

### Exercise 14. `CascadeType.REMOVE` on ManyToOne child → parent?

**Solution:** Deleting one child can cascade-delete the parent, which usually violates business ownership.

### Exercise 15. `CascadeType.ALL` on shared Product?

**Solution:** Hazardous, especially `REMOVE`. Products have lifecycles independent of order lines.

### Exercise 16. Removing a tag from many-to-many?

**Solution:** Deletes the join row, not the shared `Tag` row. `orphanRemoval` does not apply to `ManyToMany`.

### Exercise 17. Where does mappedBy go in one-to-one?

**Solution:** The inverse side declares `mappedBy` pointing to the owning property; the side holding the `@JoinColumn` FK is the owning side in the example.

### Exercise 18. Replacing a profile hits a UNIQUE conflict?

**Solution:** Likely caused by unique FK and SQL ordering. Test against the real DB/provider and design a proper replacement workflow.

### Exercise 19. Is `@ElementCollection` entity orphanRemoval?

**Solution:** No. Value collections follow owner-dependent lifecycles without entity association `orphanRemoval` semantics.

### Exercise 20. Flush deleted the row, then rollback happened?

**Solution:** DB undoes the change on transaction rollback; the Java graph may not revert automatically. Verify via a fresh context.

### Exercise 21. Does `em.contains(line)` prove the row committed?

**Solution:** No. It only reports persistence context membership.

### Exercise 22. `getLines().size()` equals 1 after remove?

**Solution:** Proves only the Java collection; use a fresh EM or native SELECT after commit.

### Exercise 23. Replacing Hibernate's collection wrapper?

**Solution:** Can break orphan tracking. Prefer mutating the managed collection via helpers.

### Exercise 24. `Set.remove()` fails to find child?

**Solution:** Inspect `equals/hashCode` and generated IDs/mutable fields; `orphanRemoval` cannot act if the collection never actually detached the item.

### Exercise 25. Does `@DataJpaTest` roll back by default?

**Solution:** Typically yes. `persistAndFlush` does not prove commit; use separate transaction boundaries when testing committed state.

### Exercise 26. Testcontainers H2 or PostgreSQL?

**Solution:** Choose the DB matching production when verifying FK/orphan semantics and migrations; avoid treating H2 behavior as PostgreSQL's standard.

### Exercise 27. Does ORM `create-drop` prove Flyway works?

**Solution:** No. It can mask missing migrations; test migrations separately against a clean database.

### Exercise 28. Does a bulk DELETE query trigger cascade REMOVE?

**Solution:** Not by default; bulk JPQL bypasses per-entity lifecycle/cascade. Watch for stale context and database constraints.

### Exercise 29. When does child SQL DELETE execute?

**Solution:** Usually at flush or commit; not necessarily immediately when calling the collection-removal helper.

### Exercise 30. Should you test native queries on `order_id`?

**Solution:** Useful for verifying physical FK columns, though JPA graph tests remain necessary to test mapping semantics.

### Exercise 31. Which object does cascade MERGE return?

**Solution:** `em.merge(detached)` returns the managed instance; the detached input does not become managed.

### Exercise 32. Merging a graph from a DTO missing children?

**Solution:** Can trigger unintended deletions if `orphanRemoval` and collection semantics apply. Use domain commands/authorization and explicitly test partial updates.

### Exercise 33. Querying from the old context after rollback?

**Solution:** Do not treat stale managed state as DB proof; open a fresh context.

### Exercise 34. Parent deletes children via DB ON DELETE CASCADE?

**Solution:** That is DB constraint behavior; it does not mean JPA called remove on each child.

### Exercise 35. Minimal assertions when deleting an orphan?

**Solution:** Child was previously persisted, parent still exists, orphan is gone post-commit, remaining child survives, verified in a fresh `EntityManager`.

---

## 51. Implementation and Testing Checklist

### Owning Side

1. Are `@JoinColumn`/join table and owning side identified accurately?
2. Does `mappedBy` point to the exact Java property?
3. Do domain helpers update both sides?
4. Are public mutable collections avoided?
5. Do positive tests verify FKs using a fresh context?
6. Do negative tests avoid relying on inconsistent-graph behavior?
7. Are unidirectional mappings verified with dedicated DDL checks?
8. Are many-to-many join tables tested properly?

### Cascade

9. Is cascade PERSIST tested by persisting only the root?
10. Is cascade MERGE tested with a valid detached graph?
11. Is cascade REMOVE tested by removing the parent?
12. Are REMOVE/ALL avoided on shared reference entities?
13. Is cascade directionality respected?
14. Are lifecycle callbacks and soft-delete policies checked?
15. Are JPA cascade and DB `ON DELETE CASCADE` distinguished?

### orphanRemoval

16. Used only on suitable OneToOne/OneToMany associations?
17. Are **already-persisted** children tested upon detachment?
18. Does the parent survive after orphan deletion?
19. Are sibling children intact?
20. Is reparenting an orphan within the same workflow avoided?
21. Is behavior accounted for when `orphanRemoval=false`?
22. Does FK nullability/`NOT NULL` match the business lifecycle?
23. Is arbitrary replacement of collection instances avoided?
24. Are `equals/hashCode` and `List`/`Set` removal behaviors tested?
25. Are detached merges / partial collection updates controlled?

### Transactions and DB

26. Are fixtures committed before testing removal?
27. Do flush/commit occur at the right boundaries?
28. Are results verified via a fresh `EntityManager`?
29. Are rollback tests preserving DB rows included?
30. Are exceptions checked across flush/commit when needed?
31. Is the target DB/provider used?
32. Are migrations/FK constraints verified separately?
33. Do tests avoid outer default transactions masking commits?
34. Are failed contexts discarded after DB errors?
35. Are native/bulk paths tested separately if used?

---

## 52. Mind Map

```text
          JPA relationship behavior
                     |
          +----------+-----------+
          |          |           |
          v          v           v
       Owning      Cascade    orphanRemoval
        side          |           |
          |           |           |
          v           v           v
    Who writes     persist/     Delete target
    the DB link?   merge/       removed from
                   remove       association?
          |           |           |
          +-----------+-----------+
                      |
                      v
             Java graph consistent?
                      |
                      v
          Transaction -> flush -> commit
                      |
                      v
              NEW EntityManager
                      |
                      v
             Query committed DB state
                      |
                      v
        Assert FK, child rows, parent rows
```

A test asserting only the Java graph tests only the **top half** of this diagram.

---

## 53. Conclusion

To properly test **owning side, cascade, and `orphanRemoval`** in JPA, separate three concerns:

- **Owning side:** identifies the property managing the relationship stored in the database; in bidirectional `@OneToMany(mappedBy="order")`/`@ManyToOne`, the FK is governed by `OrderLine.order`.
- **Cascade:** determines which lifecycle operations—such as `PERSIST`, `MERGE`, and `REMOVE`—propagate to targets along the declared mapping direction.
- **orphanRemoval:** manages the lifecycle of an **already-persisted** child detached from a compatible `@OneToOne`/`@OneToMany`, rather than simply serving as an alias for `CascadeType.REMOVE`.

Key principles:

1. **Always keep both sides synchronized via domain methods.** Never add/remove solely on the inverse collection.
2. **Test `CascadeType.PERSIST` by persisting only the parent**, avoiding separate child persists that hide defects.
3. **Test `orphanRemoval` by removing a persisted child while the parent stays alive**, then commit.
4. **Test `CascadeType.REMOVE` by removing the parent**, while accounting for DB `ON DELETE CASCADE` effects.
5. **Do not move an orphaned child to another parent** when the mapping defines parent-owned child lifecycles.
6. **Avoid `REMOVE`/`ALL` on shared entities** when deleting the parent must not delete the target.
7. **`flush()` is not commit; the current `EntityManager` may serve objects from L1.**
8. **Reload with a fresh `EntityManager` after commit** to verify FKs/DELETEs/INSERTs truly landed in the DB.
9. **`@DataJpaTest` may roll back by default**, so define explicit transaction boundaries when checking committed state.
10. **Test against the target database/schema** whenever FKs, DDL, SQL ordering, or migrations matter.
11. **Orphan deletion, association unlinking, and database `ON DELETE CASCADE` are three distinct mechanisms.**
12. **Avoid blindly merging partial detached graphs** where `orphanRemoval` might interpret missing children as deletions.

**A JPA relationship is only thoroughly tested when tests prove the Java graph stays consistent, lifecycle transitions behave properly, and the post-commit database holds the exact foreign keys and surviving rows dictated by the business contract.**
