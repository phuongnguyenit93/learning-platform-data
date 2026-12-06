# Using Flush and Clear to Avoid Testing Only In-Memory Data

In **Jakarta Persistence (JPA)**, a test can pass green even when the actual mapping has not been properly verified. A very common culprit is the **persistence context** (the `EntityManager`'s entity-management memory): when a test saves an entity and immediately looks it up again in the **same** `EntityManager`, JPA can return the exact managed object instance without re-reading data via SQL.

Consider this test:

```java
Product product = new Product("KB-101", "Keyboard");

em.persist(product);

Product loaded = em.find(
    Product.class,
    product.getId()
);

assertEquals("Keyboard", loaded.getName());
```

This test can succeed because `loaded` is simply `product` sitting in the **first-level cache (L1)**, even if the INSERT statement has not executed yet. With certain key generation strategies like `IDENTITY`, the INSERT may run early, yet `find()` returning the already-managed entity **still does not prove** that mapping readback from the database works.

A common testing technique to surface such issues is:

```java
em.persist(product);
em.flush();        // Force pending changes to synchronize to the DB.
Long id = product.getId();

em.clear();        // Evict managed entities from the persistence context.

Product reloaded = em.find(Product.class, id);
assertEquals("Keyboard", reloaded.getName());
```

> **Key takeaway:** `flush()` forces JPA to send pending changes to the database within the current transaction; `clear()` removes managed entities from the persistence context so the subsequent lookup cannot simply return the old instance from L1. However, **flush is not commit**, and **clear does not automatically force a physical database read if a shared/L2 cache remains active**.

This lesson belongs to the **JPA Testing** chapter of the **Data Persistence Relational Access ORM JPA** module. We will distinguish `persist`, `flush`, `clear`, `commit`, and `refresh`, build integration tests with JUnit and Spring Data JPA, verify relationships, database constraints, provider-generated SQL, data consistency, and how to prevent "false-green tests" caused by caches or transactions.

---

## 1. Objectives of JPA Testing

A normal plain-Java class unit test can verify:

```java
Product product = new Product("KB-101", "Keyboard");

assertEquals("KB-101", product.getSku());
assertEquals("Keyboard", product.getName());
```

However, it **does not verify**:

- `@Entity` was recognized by the provider.
- `@Table` maps to the right table name.
- `@Column` maps to the right name, type, and length.
- `@Id`/`@GeneratedValue` works with the target database.
- Data was actually INSERTed or UPDATEd.
- The database enforces required constraints.
- `@ManyToOne` associations store the right foreign key column.
- `@OneToMany` associations reload properly from the DB.
- `@Version` detects stale updates.
- Converters/enums/embedded values round-trip accurately.
- JPQL/native queries execute against the actual dialect.

To verify those, you need **integration tests with a JPA provider and database**, with explicit persistence context and transaction boundaries.

### 1.1. Three Testing Levels to Separate

| Level | Real DB? | What can it confirm? |
| --- | --- | --- |
| Domain/POJO unit test | No | Constructors, getters, business methods, pure validation |
| JPA mapping/integration test | Yes | Persist/flush/read mapping, queries, FKs, constraints, converters |
| Transaction/concurrency test | Yes, independent transactions | Commit, rollback, optimistic locking, races, isolation |

`flush()/clear()` is especially useful at the **second level**. For committed visibility and concurrency, separate transactions or `EntityManager` instances are also typically needed.

### 1.2. Diagram of a Misleading Test

```text
Create Product Java object
        |
        v
EntityManager.persist(product)
        |
        v
Persistence context
  id=101 -> Product instance
        |
        v
EntityManager.find(Product.class, 101)
        |
        +---- L1 cache hit ----> same Product instance
        |
        v
Assertion passes
```

Nothing in this diagram requires a database SELECT during `find`.

### 1.3. Diagram of a Test After Flush and Clear

```text
Create Product
        |
        v
persist(product)
        |
        v
flush()
        |
        +-- Pending INSERT/UPDATE/DELETE sent to DB
        |   within the current transaction
        |
        v
clear()
        |
        +-- Managed entities detached; L1 emptied
        |
        v
find(Product.class, id)
        |
        +-- No matching managed entity in this L1
        |
        +-- May use L2/shared cache if enabled
        |
        +-- Otherwise SELECT from database
        |
        v
Assert reloaded state
```

This testing approach checks the read path far better, though you still need to **control the L2 cache** if the goal is forcing an actual SQL SELECT.

## 2. What Is the Persistence Context?

The **persistence context** is the set of entity instances managed by an `EntityManager` within a given scope.

If a row with primary key `101` is loaded:

```java
Product first = em.find(Product.class, 101L);
Product second = em.find(Product.class, 101L);

assertSame(first, second);
```

Within the same persistence context, JPA maintains a single managed instance per persistent identity. Therefore, a subsequent `find` usually returns the managed object without re-querying the DB.

### 2.1. Identity Map and L1 Cache

```text
PersistenceContext (EntityManager A)
  Product#101  -> Object@ABC
  Product#102  -> Object@DEF
  Category#10  -> Object@GHI
```

JPA uses this state to:

- Maintain object identity and relationships.
- Track modifications (*dirty checking*) when supported by the provider's mechanism.
- Merge query results into a consistent object graph.
- Avoid materializing the same entity multiple times within the same context.
- Manage cascades and entity lifecycles.

This is normal, helpful JPA behavior—not a bug. Yet in persistence testing, it can **mask mapping errors or missing SQL**.

### 2.2. Managed Entity

An entity successfully passed to `persist` or loaded via `find` in a context is typically **managed**.

```java
Product p = em.find(Product.class, 101L);

p.rename("New name");

// Provider may synchronize the UPDATE at flush/commit.
```

There is no need for `em.update(p)`: JPA tracks the entity's state.

### 2.3. Detached Entity

After `clear()`, previously managed entities are no longer managed by the context.

```java
Product p = em.find(Product.class, 101L);

em.clear();

p.rename("Detached change");
```

Modifications on `p` at this stage **are not automatically written to the DB** just because the transaction commits. An explicit operation like `merge()` (with merge semantics) or mutating a freshly loaded entity is required.

### 2.4. Another EntityManager Has a Different L1

```text
EntityManager A
  Product#101 -> Object@ABC

EntityManager B
  Product#101 -> Object@XYZ
```

Two persistence contexts do not share managed instances. However, they may still be served by a **shared/L2 cache** at the EntityManagerFactory/provider level.

## 3. Five Easily Confused Operations

| Operation | Primary effect | Necessarily commits? | Clears L1? |
| --- | --- | --- | --- |
| `persist(entity)` | Makes new entity managed, schedules save | No | No |
| `flush()` | Synchronizes pending changes to DB in transaction | **No** | No |
| `clear()` | Detaches all managed entities from context | No | **Yes** |
| `refresh(entity)` | Reloads state of a managed entity from DB per contract | No | No |
| `commit()` | Completes transaction and makes changes durable if successful | **Yes** | Does not automatically call `clear()` |

Exact behavior depends on transactions, ID strategies, flush modes, caches, locking, and the provider. The table describes **API intent**, not fixed SQL counts.

### 3.1. persist Does Not Equal Immediate INSERT

```java
em.persist(product);
```

JPA may defer the INSERT until flush/commit, or run it early to obtain a generated ID. For instance, with `GenerationType.IDENTITY`, the provider often must execute an early INSERT to obtain the DB-generated key.

Do not design tests assuming "`persist` never emits SQL yet."

### 3.2. flush Does Not Equal commit

```java
tx.begin();

em.persist(product);
em.flush();

tx.rollback();
```

The provider may have sent the INSERT to the database, yet if the transaction rolls back, the data **does not become a committed record**.

### 3.3. clear Does Not Auto-Flush

```java
product.rename("Changed");

em.clear();
```

If changes exist only in a managed entity and have not been flushed, `clear()` can discard that pending update from the management context.

**Therefore, round-trip tests should follow the order `flush()` then `clear()`.**

### 3.4. clear Differs from close

`clear()` drops managed state while keeping the `EntityManager` open. `close()` ends the EntityManager and associated resources per contract; you must not continue using a closed `EntityManager`.

### 3.5. refresh Is Not the Same as clear

`refresh(p)` reloads state for a **managed `p`**, whereas `clear()` detaches **everything**. `refresh()` cannot ordinarily be called on a detached entity.

## 4. A Simple Entity for Testing

Suppose the `Product` entity uses:

```java
package com.example.catalog;

import jakarta.persistence.*;

@Entity
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_product_sku",
        columnNames = "sku"
    )
)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(
        name = "sku",
        nullable = false,
        length = 50
    )
    private String sku;

    @Column(
        name = "name",
        nullable = false,
        length = 160
    )
    private String name;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected Product() {
        // JPA constructor.
    }

    public Product(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public Long getVersion() { return version; }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException(
                "Product name must not be blank"
            );
        }
        this.name = newName;
    }
}
```

### 4.1. Schema Assumptions

The database is prepared with a compatible migration, e.g. (PostgreSQL-style illustrative DDL):

```sql
CREATE SEQUENCE product_seq START WITH 1;

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL,
    name VARCHAR(160) NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT uq_product_sku UNIQUE (sku)
);
```

The sequence name expected by the provider with `GenerationType.SEQUENCE` **is not fixed solely by the annotation above**. Real projects should declare `@SequenceGenerator` with an explicit `sequenceName` aligned with migrations, or let test schema generation create the corresponding sequence.

To avoid ambiguity in this example, if using the `product_seq` database migration, declare explicitly:

```java
@Id
@SequenceGenerator(
    name = "product_id_gen",
    sequenceName = "product_seq",
    allocationSize = 1
)
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "product_id_gen"
)
private Long id;
```

Replace the `id` field in the entity with the snippet above when running against the illustrative DDL. Throughout the remainder, the focus is **round-trip state**, independent of specific generator syntax.

### 4.2. Why Use SEQUENCE in This Example?

`SEQUENCE` clearly illustrates the difference between "ID assigned" and "row INSERTed." The provider may fetch a sequence value during `persist` without INSERTing the Product row until flush.

However, **do not assume every provider/DB defers INSERT identically**. Robust tests explicitly call `flush()`.

### 4.3. The Real Schema Is Part of the Test

If migrations create a table named `catalog_products` while `@Table(name="products")` is mapped, mapping tests must catch that mismatch. Tests that only instantiate a Java `Product` cannot detect it.

## 5. Weak Test: Only Checking the In-Memory Object

```java
@Test
void weakPersistTest() {
    Product product = new Product("KB-101", "Keyboard");

    em.persist(product);

    Product loaded = em.find(
        Product.class,
        product.getId()
    );

    assertNotNull(loaded);
    assertEquals("Keyboard", loaded.getName());
}
```

### 5.1. Why Can This Test Produce a False Green?

After `persist()`, `product` is usually managed. `em.find()` may return that exact instance.

We have NOT verified:

- An INSERT occurred.
- Constraints were checked.
- Values round-tripped through the database/JDBC.
- The `name` column mapped properly.
- A read query actually executed.
- A fresh EntityManager can see the data.

### 5.2. assertSame Reveals Its True Nature

```java
assertSame(product, loaded);
```

Within the same persistence context, this is intentional behavior per the identity map. It confirms JPA identity semantics, **not database persistence**.

### 5.3. Does This Test Still Have Value?

Yes, if the explicit goal is testing the identity map or managed entity lifecycle. The problem is **mislabeling its goal**, such as calling it "verify database insert succeeded" when storage was never checked.

## 6. Good Pattern: persist → flush → clear → find

```java
@Test
void shouldReloadPersistedProduct() {
    Product product =
        new Product("KB-101", "Keyboard");

    em.persist(product);
    em.flush();

    Long id = product.getId();

    em.clear();

    Product reloaded = em.find(Product.class, id);

    assertNotNull(reloaded);
    assertNotSame(product, reloaded);
    assertEquals("KB-101", reloaded.getSku());
    assertEquals("Keyboard", reloaded.getName());
}
```

This snippet assumes the test already holds an `EntityManager` and active transaction.

### 6.1. Meaning of Each Step

**Step 1 — `persist`:** places the new Product in the persistence context, scheduling it to be saved on sync.

**Step 2 — `flush`:** synchronizes the pending INSERT with the database in the transaction. If constraints fail when the DB checks them, an exception may be thrown.

**Step 3 — save ID:** retains the key so we can call `find` after detaching the entity.

**Step 4 — `clear`:** evicts all managed objects from L1.

**Step 5 — `find`:** forces the provider to resolve `Product#id` as an entity absent from L1, via shared cache or database.

**Step 6 — assertions:** compares values read back after clearing old managed state.

### 6.2. Why Is assertNotSame Helpful?

`assertNotSame(product, reloaded)` shows we did not simply retrieve the exact old Java reference from the persistence context.

Note, however: it **does not suffice to prove a JDBC SELECT occurred**, because an L2 cache could supply state for a new instance.

### 6.3. Non-Null ID Does Not Prove Insert

`product.getId() != null` after persist might only prove the ID generator issued an ID. Never use it as the sole assertion for "saved to DB successfully."

## 7. A JUnit 5 Integration Test with Explicit Transactions

The example below uses Java SE JPA with `RESOURCE_LOCAL` and `EntityManagerFactory`. The runtime requires:

- A JPA provider.
- `persistence.xml`/mappings.
- A JDBC connection/datasource.
- A test database and compatible schema.
- JUnit Jupiter.

```java
package com.example.catalog;

import jakarta.persistence.*;
import org.junit.jupiter.api.*;

import static org.junit.jupiter.api.Assertions.*;

class ProductJpaTest {

    private static EntityManagerFactory emf;

    @BeforeAll
    static void openFactory() {
        emf = Persistence.createEntityManagerFactory(
            "catalogTestPU"
        );
    }

    @AfterAll
    static void closeFactory() {
        if (emf != null) {
            emf.close();
        }
    }

    @Test
    void persistFlushClearThenReload() {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            Product product = new Product(
                "KB-441-01",
                "Mechanical Keyboard"
            );

            em.persist(product);
            em.flush();

            Long id = product.getId();
            assertNotNull(id);

            em.clear();

            Product reloaded =
                em.find(Product.class, id);

            assertNotNull(reloaded);
            assertNotSame(product, reloaded);
            assertEquals(
                "KB-441-01",
                reloaded.getSku()
            );
            assertEquals(
                "Mechanical Keyboard",
                reloaded.getName()
            );

            // Test data is rolled back.
            tx.rollback();
        } finally {
            if (tx.isActive()) {
                tx.rollback();
            }
            em.close();
        }
    }
}
```

### 7.1. What the Test Proves

Within the test transaction, JPA synchronized state, resolved an entity missing from L1, and returned values matching the mappings.

### 7.2. What the Test Does Not Prove

Because the transaction **rolls back**, it does not prove data committed durably for another transaction to see.

Additionally, if L2 cache is enabled, `find()` after clear could still read from shared cache. Separate tests are required if the goal is true physical database round-trip and commit visibility.

### 7.3. Test Data Must Be Isolated

A test suite using a fixed SKU `KB-441-01` can collide when running in parallel or if leftover fixtures persist. Use transaction rollbacks, isolated test databases, or controlled unique key generation.

Never run tests that verify DB schemas against a production database.

## 8. Flush Is Not Commit: Two Different Levels of Conclusion

This is the most important distinction in the entire lesson.

### 8.1. Testing Within the Same Transaction

```text
Transaction T1
  persist Product
  flush
  clear
  find Product
  assert state
  rollback
```

T1 can read uncommitted changes it wrote itself. Upon rollback, the row does not exist durably.

### 8.2. Testing After Commit with a Fresh EntityManager

```text
Transaction T1
  persist Product
  flush
  commit
       |
       v
Transaction T2
  new EntityManager
  find Product
  assert state
```

The second approach gives stronger verification of **commit and post-commit readability**.

### 8.3. Java SE Test Across Two EntityManagers

```java
Long id;

// Transaction 1: write and commit.
EntityManager writer = emf.createEntityManager();
EntityTransaction writeTx = writer.getTransaction();

try {
    writeTx.begin();

    Product product = new Product(
        "KB-441-02",
        "Wireless Keyboard"
    );

    writer.persist(product);
    writer.flush();

    id = product.getId();

    writeTx.commit();
} catch (RuntimeException e) {
    if (writeTx.isActive()) {
        writeTx.rollback();
    }
    throw e;
} finally {
    writer.close();
}

// Transaction 2: new persistence context.
EntityManager reader = emf.createEntityManager();

try {
    Product reloaded = reader.find(
        Product.class,
        id
    );

    assertNotNull(reloaded);
    assertEquals(
        "Wireless Keyboard",
        reloaded.getName()
    );
} finally {
    reader.close();
}

// Cleanup should run in a separate controlled transaction.
```

### 8.4. Why Is a Separate Transaction Needed to Verify Visibility?

Another transaction does not necessarily see T1's uncommitted data; isolation semantics dictate this. Only after a successful commit can cross-transaction visibility be tested per the database contract.

### 8.5. Do Not Forget Cleanup

Tests using real commits leave data behind unless cleaned up. Use:

- Temporary test-owned databases.
- Deleting test fixtures in a post-test transaction.
- Resetting schemas between test suites.
- Or using isolated containers/database instances per suite.

Do not indiscriminately put `@Rollback(false)` everywhere just to let tests "see data" and pollute subsequent tests.

## 9. Spring Data JPA: @DataJpaTest and flush/clear

In Spring Boot, `@DataJpaTest` usually provides a JPA test slice with transaction rollback enabled by default. Example:

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.junit.jupiter.api.Assertions.*;

@DataJpaTest
class ProductRepositoryTest {

    @Autowired
    EntityManager em;

    @Test
    void shouldPersistAndReload() {
        Product product = new Product(
            "KB-441-03",
            "Compact Keyboard"
        );

        em.persist(product);
        em.flush();

        Long id = product.getId();

        em.clear();

        Product loaded = em.find(
            Product.class,
            id
        );

        assertNotNull(loaded);
        assertNotSame(product, loaded);
        assertEquals(
            "Compact Keyboard",
            loaded.getName()
        );
    }
}
```

Exact `@DataJpaTest`/test infrastructure imports depend on your Spring Boot version; the example illustrates a common test slice workflow. On other stacks, use the corresponding JPA test configuration.

### 9.1. Why Does @DataJpaTest Easily Produce False Greens?

Tests normally run within a single transaction with an injected EntityManager. Calling only `save()` then `findById()` in the same context lets L1 return the old object.

### 9.2. What Does Default Rollback Mean?

The test transaction rolls back after assertions finish, preventing dirty data on subsequent runs. Because it never commits, however, the test does not prove commit visibility or commit-time deferred constraints.

### 9.3. Does saveAndFlush Replace clear?

No.

```java
Product saved =
    repository.saveAndFlush(product);

Product reloaded =
    repository.findById(saved.getId()).orElseThrow();
```

`saveAndFlush` synchronizes DML, yet `saved` may remain managed, and `findById` may return that exact same instance from L1.

### 9.4. Pattern with Repository and EntityManager

```java
Product saved = repository.save(product);

repository.flush();

Long id = saved.getId();

em.clear();

Product loaded =
    repository.findById(id).orElseThrow();

assertNotSame(saved, loaded);
assertEquals(saved.getSku(), loaded.getSku());
```

The purpose of `flush()` and `clear()` does not change merely because a repository abstraction is used.

### 9.5. Should Every Test Use @Transactional?

Not every test has the same goal. `@DataJpaTest` is transactional by default, yet tests for commit visibility and transaction propagation require a different design, such as `TransactionTemplate` or separate transactions outside an outer test transaction.

Do not casually open a "nested transaction" assuming it commits independently when `REQUIRED` propagation joins the existing test transaction.

## 10. Testing Updates: Dirty Checking Can Also Cause False Greens

A weak test:

```java
Product product = em.find(
    Product.class, productId
);

product.rename("Updated name");

Product loaded = em.find(
    Product.class, productId
);

assertEquals("Updated name", loaded.getName());
```

If `loaded == product`, the assertion only proves the Java field changed.

### 10.1. Proper In-Transaction Pattern

```java
Product product = em.find(
    Product.class, productId
);

product.rename("Updated name");

em.flush();
em.clear();

Product loaded = em.find(
    Product.class, productId
);

assertEquals("Updated name", loaded.getName());
```

### 10.2. What Can Be Caught?

- Wrong UPDATE column name.
- SQL UPDATE not running because state was mapped/persisted incorrectly.
- DB constraint rejecting the new value.
- Broken converter handling.
- Version column not updating as expected.
- Fresh read query returning mismatched data.

### 10.3. Do Not Use the Old Detached Entity as the Oracle

After `clear()`, instead of asserting:

```java
assertEquals("Updated name", product.getName());
```

assert on the **reloaded instance**:

```java
assertEquals("Updated name", loaded.getName());
```

### 10.4. Testing Updates After Commit Is Even Stronger

To prove another client/transaction observes the change, commit and open another persistence context. `flush()/clear()` inside the same transaction does not test post-commit visibility.

## 11. Testing remove and orphanRemoval

A weak test:

```java
em.remove(product);
assertFalse(em.contains(product));
```

This only confirms the entity is no longer considered managed per test intent at that point, not necessarily that a database DELETE succeeded.

### 11.1. Testing Deletion with flush/clear

```java
Product product = em.find(
    Product.class, productId
);

em.remove(product);
em.flush();
em.clear();

Product loaded = em.find(
    Product.class, productId
);

assertNull(loaded);
```

### 11.2. FKs Can Block Deletion

If a Product is referenced by an OrderLine and an FK forbids deletion, an exception may occur at flush or commit. That is an important integrity test result.

### 11.3. orphanRemoval Must Verify Child Rows

Suppose:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines;
```

After removing a line from the collection via a domain method, the test must:

1. `flush()`.
2. `clear()`.
3. Look up the child by ID or query the related table.
4. Confirm the child was deleted per expected mapping/transaction rules.

Checking only `order.getLines().size()` before flush may reflect the Java list without verifying the DB DELETE.

### 11.4. Mind the Owning Side

With `@OneToMany(mappedBy="order")`, `OrderLine.order` is the owning side. If a helper only adds a child to the collection without setting `child.order`, the DB FK may remain null/wrong.

Round-trip testing with `flush()/clear()` exposes relationship mappings and helpers that fail to synchronize both sides.

## 12. Testing Bidirectional Relationships via Round-Trip

Model:

```java
@Entity
class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public void addLine(OrderLine line) {
        lines.add(line);
        line.assignOrder(this);
    }

    public List<OrderLine> getLines() { return lines; }
}
```

Child side:

```java
@Entity
class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {}

    public void assignOrder(PurchaseOrder order) {
        this.order = order;
    }

    public PurchaseOrder getOrder() { return order; }
}
```

Remaining accessors/constructors for fixtures can be added as needed.

### 12.1. Insufficient Test

```java
order.getLines().add(line);

assertEquals(1, order.getLines().size());
```

This only checks the Java collection.

### 12.2. Intentional Test

```java
order.addLine(line);
em.persist(order);

em.flush();

Long orderId = order.getId();
Long lineId = line.getId();

em.clear();

OrderLine loadedLine =
    em.find(OrderLine.class, lineId);

assertNotNull(loadedLine);
assertEquals(
    orderId,
    loadedLine.getOrder().getId()
);
```

If the owning side is unset, `NOT NULL`/FK may cause flush to fail—a valuable signal instead of letting a collection-based test pass falsely.

### 12.3. What If Cascade Is Missing?

Without `CascadeType.PERSIST`, `em.persist(order)` does not automatically persist new lines. Tests must manage lifecycle explicitly; adding `flush()/clear()` surfaces missing cascades or unset references.

### 12.4. Do Not Slap on CascadeType.ALL Just to Fix a Test

Cascade expresses lifecycle ownership, not a "make errors go away" switch. For shared entities like `Product`, cascading `REMOVE` can be dangerous.

## 13. Checking Database Constraints at the Right Time

Suppose `Product.sku` is unique in the database.

Test:

```java
Product first = new Product(
    "DUP-01", "First"
);

Product second = new Product(
    "DUP-01", "Second"
);

em.persist(first);
em.persist(second);

// Insufficient if the test never triggers DML.
```

A negative integration test usually must trigger the DB operation:

```java
assertThrows(
    PersistenceException.class,
    () -> em.flush()
);
```

### 13.1. Why Can't We Assume flush Always Throws?

Certain constraints may be **deferred until commit**, depending on the DBMS and definition. Flush can execute SQL without failing yet.

Hence, tests must align with the constraint's contract:

- **Immediate constraint**: typically detected at SQL/flush.
- **Deferred constraint**: may be detected at commit.
- **Application/Bean Validation**: may throw prior to SQL.
- **Provider-specific behavior**: exception types/wrapping may vary.

### 13.2. Do Not Rely Only on Annotations

`@Column(unique=true)` is metadata; it does not guarantee the production schema actually has a UNIQUE constraint when databases are managed by migrations.

Integration tests should run **real migrations** and verify constraints.

### 13.3. Failed Transactions Must Roll Back

After a `PersistenceException` on flush, do not continue using the transaction to create additional records expecting normal commits. Roll back and close/reinitialize context per framework rules.

### 13.4. Exception Types Are Not Completely Portable

One provider may wrap a constraint error in `PersistenceException` or a subclass; Spring may translate it into `DataIntegrityViolationException`. Tests should pick the appropriate abstraction level while verifying the root error nature when needed.

### 13.5. Keep Negative Tests Independent

Do not reuse the same transaction for multiple constraint failure scenarios and continue asserting after errors. Run each scenario in its own transaction so rollback-only state does not taint outcomes.

## 14. NOT NULL, Length, and Precision/Scale

An entity declares:

```java
@Column(nullable = false, length = 50)
private String sku;
```

Distinguish:

- JPA metadata can be used during schema generation.
- Bean Validation offers annotations such as `@NotNull` and `@Size`.
- Has the database actually deployed `NOT NULL` and `VARCHAR(50)`?
- How does the DBMS handle strings exceeding length?

### 14.1. Testing Storage Mapping

```java
Product p = new Product("SKU-ABC", "Keyboard");

em.persist(p);
em.flush();
Long id = p.getId();
em.clear();

Product loaded = em.find(Product.class, id);

assertEquals("SKU-ABC", loaded.getSku());
```

### 14.2. Testing Constraints

Attempt saving a null or oversized SKU against a migrated database and force SQL/commit. Do not assert only a Java constructor or Bean Validation if the goal is a **database constraint**.

### 14.3. BigDecimal and Scale

Example:

```java
@Column(
    name = "unit_price",
    precision = 14,
    scale = 2
)
private BigDecimal unitPrice;
```

On round-trip, verify the persisted/reloaded value against rounding policies and database types rather than comparing only the in-memory object just assigned.

### 14.4. @Enumerated and Converters

An enum field:

```java
@Enumerated(EnumType.STRING)
private ProductStatus status;
```

must be checked via a fresh load after flush/clear or in a new transaction to confirm proper conversion. Similarly, an `AttributeConverter` can harbor serialize/deserialize bugs missed by tests reading the old managed object.

## 15. Queries Can Auto-Flush: Do Not Rely on Coincidence

JPA provides `FlushModeType.AUTO` and `FlushModeType.COMMIT`.

```java
em.setFlushMode(FlushModeType.AUTO);
```

### 15.1. AUTO

Inside a transaction, the provider is obligated to ensure pending changes potentially affecting a query's results are handled per `AUTO` flush semantics. It may flush prior to the query or use another mechanism to guarantee consistent results.

Thus, occasionally a test like:

```java
em.persist(product);

List<Product> found = em.createQuery(
    "SELECT p FROM Product p",
    Product.class
).getResultList();
```

may trigger an INSERT even without an explicit `flush`.

### 15.2. COMMIT

With `FlushModeType.COMMIT`, the visibility of unflushed changes to queries prior to commit is not guaranteed in the same way as `AUTO`. Do not rely on it to build tests around implicit SQL ordering.

### 15.3. Why Call flush Explicitly in Tests?

Because it:

- Explicitly marks where SQL should synchronize.
- Reduces dependency on which queries auto-flush.
- Surfaces DB constraint errors close to the tested operation.
- Separates mapping tests from flush-mode tests.

### 15.4. Pre-Query Flush Does Not Mean Committed

Even when an `AUTO` query triggers an INSERT, the entire transaction can still roll back.

## 16. IDENTITY, SEQUENCE, and When INSERT Executes

Key-generation timing easily destabilizes tests expecting "`persist` hasn't written to the DB yet."

### 16.1. IDENTITY

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

Some providers must INSERT early to retrieve the database-generated ID. SQL may then run during `persist` without waiting for an explicit `flush`.

### 16.2. SEQUENCE

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
```

The provider can allocate the ID from a sequence prior to INSERT. `getId() != null` does not prove INSERT has run.

### 16.3. UUID / Manual ID Assignment

If an entity receives an ID before `persist`, the key already existed in Java beforehand. A non-null ID is even less usable as a storage assertion.

### 16.4. Testing Advice

Do not assert SQL counts **before flush** unless the test specifically targets documented behavior of a provider/ID strategy. For standard mapping tests, call explicit `flush` and verify round-trip.

## 17. clear Can Discard Unflushed Changes

A test demonstrating the risk:

```java
Product product = em.find(
    Product.class, productId
);

product.rename("Pending name");

em.clear();

Product loaded = em.find(
    Product.class, productId
);
```

There is no explicit flush. If the update was not synchronized by the provider before `clear()`, the `Pending name` change is not saved to the DB.

### 17.1. Do Not Treat clear as "Auto-Save"

`clear()` does not invoke `persist`, `merge`, or `flush` for detached state.

### 17.2. When Does This Cause Real Bugs?

A service doing:

```java
product.rename("New");
em.clear();
tx.commit();
```

can lose changes because the entity detached before dirty-checking flush ran.

### 17.3. State Your Intent Explicitly

- To **test persistence**: `flush(); clear(); reload()`.
- To **test discarding pending changes**: mutate field, `clear()` before flush, verify DB retains the old value (accounting for flush mode/provider assumptions).
- To **clean context after bulk ops**: flush intentional pending changes first, then clear.
- To **detach a single entity**: `detach(entity)` rather than clearing everything.

### 17.4. Do Not Use clear Inside Busy Transactions

`clear()` detaches every entity, not just the test's target object. In application code, calling `clear` carelessly can stop tracking other aggregates.

## 18. clear, detach, refresh, evict, and close

| Mechanism | Scope | Goal |
| --- | --- | --- |
| `em.clear()` | All managed entities in context | Detach entire L1 |
| `em.detach(entity)` | One managed entity and cascade detach per mapping | Selective detach |
| `em.refresh(entity)` | One managed entity and cascade refresh per mapping | Re-sync entity state |
| `em.close()` | EntityManager | End context/lifecycle |
| `emf.getCache().evict(...)` | Shared/L2 cache | Evict state from shared cache if supported |
| Fresh `EntityManager` | New context | Verify via independent L1 |

### 18.1. When a Test Wants to Reload Exactly One Entity

`em.refresh(product)` is useful when the database changed while `product` remains managed. However, it does not test **new entity materialization** the way `clear() + find()` does.

### 18.2. When Detaching Only One Entity

```java
em.detach(product);
Product loaded = em.find(Product.class, productId);
```

May suffice if unrelated managed associations can stay. Still, if related entities remain in L1, part of the object graph may still be reused.

### 18.3. close and Test Transactions

In container-managed environments, do not arbitrarily close an injected `EntityManager` as in Java SE resource-local tests. Follow the framework/test lifecycle.

## 19. L2 Cache: clear Does Not Guarantee a SQL SELECT

After:

```java
em.flush();
em.clear();

Product loaded =
    em.find(Product.class, productId);
```

`find` no longer reads from the old L1, yet the provider can retrieve state from the **shared cache (L2)** and construct a new managed instance without executing a SQL SELECT.

### 19.1. When Does This Matter?

- Testing converter/column mappings actually reading from the DB.
- Testing data modified via SQL outside JPA.
- Testing cache invalidation.
- Testing SQL query counts.
- Testing runtime schema migration compatibility.

### 19.2. Simple Solution: Disable Shared Cache in the Test Persistence Unit

In `persistence.xml`:

```xml
<persistence-unit name="catalogTestPU">
    <shared-cache-mode>NONE</shared-cache-mode>
</persistence-unit>
```

This is an illustrative fragment; production/test persistence units still need complete datasource and mapping definitions.

### 19.3. Bypassing Cache on find

JPA defines standard cache retrieval modes. Example:

```java
Product loaded = em.find(
    Product.class,
    productId,
    Map.of(
        "jakarta.persistence.cache.retrieveMode",
        CacheRetrieveMode.BYPASS
    )
);
```

With matching `Map` and `CacheRetrieveMode` imports, this instructs JPA not to read the shared cache for this `find`. `CacheRetrieveMode.BYPASS` does not automatically clear provider-specific query caches, DB buffer caches, or SQL plan caches.

### 19.4. Evicting Shared Cache

```java
emf.getCache().evict(
    Product.class,
    productId
);
```

or in an **isolated test**:

```java
emf.getCache().evictAll();
```

Evicting the entire factory cache can affect parallel tests or production traffic. Never call `evictAll()` in business requests merely to force a SELECT.

### 19.5. Want to Verify a SQL SELECT Actually Ran?

Use JDBC/DataSource instrumentation, SQL logging, or appropriate DB query observation. `assertNotSame` cannot replace a JDBC counter/trace when physical round-trip measurement is required.

## 20. Testing Mappings with Native SQL and JPA Bulk DML

Another issue arises when the database is modified **outside managed entity dirty checking**.

### 20.1. Native UPDATE

Suppose:

```java
Product product = em.find(
    Product.class, productId
);

em.createNativeQuery(
    """
    UPDATE products
    SET name = :newName
    WHERE id = :id
    """
)
.setParameter("newName", "Changed by SQL")
.setParameter("id", productId)
.executeUpdate();

assertEquals(
    "Changed by SQL",
    product.getName()
);
```

The final assertion may **fail** because `product` still holds the earlier state cached in L1.

### 20.2. Refresh to Verify SQL Update

```java
em.refresh(product);

assertEquals(
    "Changed by SQL",
    product.getName()
);
```

`refresh` re-synchronizes a managed entity's state after compatible DB modifications.

### 20.3. Clear Then Find

```java
em.flush();  // If pending changes must be kept.
em.clear();

Product loaded =
    em.find(Product.class, productId);

assertEquals(
    "Changed by SQL",
    loaded.getName()
);
```

Control the shared cache and transaction if you must ensure reading the latest DB state.

### 20.4. Bulk JPQL Update

```java
int changed = em.createQuery(
    """
    UPDATE Product p
    SET p.name = :newName
    WHERE p.id = :id
    """
)
.setParameter("newName", "Bulk changed")
.setParameter("id", productId)
.executeUpdate();
```

Bulk JPQL DML **does not automatically synchronize existing managed entity instances**. Calling `flush()/clear()` afterward and reading fresh lets tests confirm the SQL outcome.

### 20.5. Why Flush Before Bulk Operations?

If the context holds pending changes when bulk DML runs, update ordering can yield unexpected results. A deliberate pattern:

```java
em.flush();

int count = bulkQuery.executeUpdate();

em.clear();
```

Note that `clear()` detaches all entities; use it only when code/tests account for that lifecycle.

### 20.6. @Version and Bulk Updates

Bulk JPQL UPDATE does not automatically preserve optimistic version behavior like individual managed entity updates in JPA. If testing optimistic locking, distinguish the two update paths clearly.

## 21. Read-Your-Writes in the Same Transaction Is Not Durability

After `flush`, the transaction executing DML can normally read its own uncommitted writes.

```text
T1:
  INSERT Product#101
  FLUSH
  SELECT Product#101 -> sees row
  ROLLBACK
```

A successful SELECT does not prove the row survives rollback.

### 21.1. Distinguishing Two Testing Goals

**Goal A — mapping integration test**

- May roll back after assertions.
- `flush()/clear()` is usually enough for in-transaction round-trip checks.
- Disable/bypass L2 if testing physical SQL reads.

**Goal B — committed data test**

- Must commit T1.
- Read from T2 / a fresh EntityManager.
- Verify the row exists in committed DB state.
- Clean up / reset test DB afterward.

### 21.2. Isolation Levels and Concurrent Readers

Another transaction does not necessarily see uncommitted data. `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`, or DB-specific semantics govern when and what is visible.

Do not conclude "flushed yet another EntityManager didn't see it => persist is broken" when T1 has not committed.

### 21.3. Read Replicas / Async Replication

If production reads from replicas, committing on the primary does not guarantee immediate replica visibility. Testing replication consistency is a separate problem from JPA `flush()/clear()`.

### 21.4. Testing Transaction Boundaries

In Spring, a `@Transactional` test method can wrap service calls; invoking a transaction template with `REQUIRED` typically joins the existing transaction. To test commits between two transactions, keep the test outside an outer rollback transaction or configure proper propagation.

## 22. Deferred Constraints and Commit-Time Checks

In some DBMSs, foreign key / unique constraints can be defined as **deferred**.

```text
T1 begins
  INSERT row potentially violating deferred FK
  flush -> SQL executed; no error yet
  commit -> constraint checked -> transaction fails
```

### 22.1. The Right Conclusion

`flush()` tells you the provider synchronized pending operations—it **does not guarantee all database constraints have been checked**.

### 22.2. When Tests Must Verify Constraints

- Know whether constraints are immediate or deferred.
- Check failures at flush or commit according to DB semantics.
- Use integration tests on the real DBMS.
- Do not restrict assertions to a single point if semantics permit deferred checks.

### 22.3. Beware Trigger Side Effects

Database triggers may fire when DML executes, yet transaction rollback can still revert transactional data written by triggers. Some external side effects from triggers/extensions have different semantics. Never treat `flush` as a "all side effects are durable" milestone.

## 23. Testing Optimistic Locking Requires Two Persistence Contexts

`@Version` is JPA's mechanism for detecting stale managed updates.

```java
@Version
private Long version;
```

### 23.1. One EntityManager Cannot Simulate a True Conflict

If two variables reference the same managed entity in one persistence context:

```java
Product first = em.find(Product.class, id);
Product second = em.find(Product.class, id);

assertSame(first, second);
```

they are not two competing actors.

### 23.2. Two EntityManagers Are Required

Test pattern:

```text
EM A / Transaction A
  load Product#101 version=4

EM B / Transaction B
  load Product#101 version=4
  change name
  flush + commit -> version=5

EM A
  change name from stale version 4
  flush/commit -> optimistic conflict
```

### 23.3. When Does the Error Surface?

Providers may detect optimistic conflicts at `flush` or `commit` depending on behavior. Tests should not hardcode a single throw point if the contract allows either.

### 23.4. Why Clear Is Insufficient

`clear()` inside one context detaches instances, yet **does not simulate two concurrent transactions**. Concurrency tests need two contexts/transactions, commit boundaries, and deliberate read/write interleaving.

### 23.5. DB Isolation Can Affect Tests

A transaction holding an older snapshot can behave differently depending on DBMS isolation, locks, and transaction ordering. Test against a production-equivalent DB to avoid wrong conclusions.

## 24. Flush, Clear, and Entity Lifecycle Testing

Key states:

```text
NEW (transient)
   |
   | persist()
   v
MANAGED
   |
   | flush()
   v
MANAGED (SQL synchronized, still in L1)
   |
   | clear() / detach() / close()
   v
DETACHED
   |
   | merge()
   v
MANAGED COPY
```

With remove:

```text
MANAGED
   |
   | remove()
   v
REMOVED
   |
   | flush()
   v
DELETE synchronized with database
   |
   | rollback?
   v
Transaction decides durability
```

### 24.1. merge Does Not Turn the Old Detached Object into Managed

```java
Product detached = ...;

Product managed = em.merge(detached);

assertNotSame(detached, managed);
```

`merge` returns a managed instance carrying the merged state; the detached object passed in remains detached.

### 24.2. Testing merge with flush/clear

```java
Product managed = em.merge(detached);

em.flush();

Long id = managed.getId();

em.clear();

Product reloaded =
    em.find(Product.class, id);

assertEquals(
    detached.getName(),
    reloaded.getName()
);
```

With detached graphs and partial updates, explicitly test which fields are permitted to merge; avoid arbitrary DTO → entity → merge flows risking data loss.

### 24.3. Cascade and merge

If an entity graph includes children, `CascadeType.MERGE` governs which associations merge per lifecycle. `flush()/clear()` exposes child state not persisted as assumed.

## 25. Testing Bean Validation vs. Database Validation

Suppose:

```java
@NotBlank
@Column(name = "name", nullable = false)
private String name;
```

### 25.1. Bean Validation

`@NotBlank` rejects whitespace-only strings when validated; JPA can automatically integrate validation on lifecycle events under proper settings.

### 25.2. Database Constraint

A migrated `NOT NULL` column does not reject `"   "`. If the database must block such values, an additional constraint/check is required.

### 25.3. Tests Must Know Which Layer They Verify

**Bean Validation test:** invoke a validator or JPA lifecycle validation under controlled settings.

**Database NOT NULL test:** disable/bypass JPA validation per appropriate setup or issue direct JDBC SQL in a dedicated DB test to prove the real constraint.

### 25.4. Flush Can Throw Before JDBC

If JPA-integrated Bean Validation flags an invalid entity prior to SQL execution, `flush` can throw an exception even though the database never processed an INSERT/UPDATE.

Therefore, **`flush` throwing an error does not prove a database constraint exists**.

### 25.5. Test Both Layers When Needed

A mature project includes:

- Domain validation unit tests.
- Bean Validation tests.
- Entity mapping integration tests.
- Database constraint tests on migrated schemas.
- Concurrency tests for uniqueness/versioning.

## 26. Can L1 Cache Still Hide Bugs During Aggregate Queries?

JPQL scalar/aggregate queries normally require the provider to query the database or compute accordingly. For instance:

```jpql
SELECT COUNT(p) FROM Product p
```

may trigger an `AUTO` flush before returning the count.

Still, a test using only a count query does not verify all fields round-trip.

### 26.1. COUNT Tests Do Not Replace Entity Reload

```java
em.persist(product);
em.flush();

Long count = em.createQuery(
    "SELECT COUNT(p) FROM Product p",
    Long.class
).getSingleResult();
```

The count verifies the row is visible to the DB within the transaction, yet does not prove the `name` column mapped right or that converters worked as expected.

### 26.2. Entity Reload Tests Do Not Replace Constraint Tests

Conversely, `flush/clear/find` can return accurate data on a schema missing a unique constraint. Separate tests are needed to prove integrity.

### 26.3. Explicit SQL Queries

When verifying a row exists in the DB:

```java
Object count = em.createNativeQuery(
    "SELECT COUNT(*) FROM products WHERE id = :id"
)
.setParameter("id", productId)
.getSingleResult();
```

A scalar native query inspects the database directly within the same transaction, though handle `Number` types cleanly per DB/provider and do not treat it as commit proof if the transaction remains open.

## 27. Controlling the Schema for Meaningful Tests

A `flush()/clear()` test cannot verify that production schemas match migrations if the test database was created differently.

### 27.1. Two Ways to Create a Test Schema

**Approach A — JPA schema generation on a temporary DB:**

```properties
jakarta.persistence.schema-generation.database.action=drop-and-create
```

Useful for testing whether mappings can generate tables.

**Approach B — running production-like migrations:**

```text
Empty test DB
   |
   v
Flyway/Liquibase migrations
   |
   v
JPA database.action=none
   |
   v
Integration tests flush/clear/reload
```

Approach B demonstrates far better that the JPA runtime matches the actual deployed schema.

### 27.2. Never Run drop-and-create on Shared DBs

`drop-and-create` destroys data. Run it only against databases owned exclusively by the test suite with no valuable data.

### 27.3. Test on a Production-Like DBMS

H2 and PostgreSQL can differ in:

- Identity/sequences.
- Deferred constraints.
- Timestamp/decimal precision.
- SQL dialects.
- Locking.
- FK/unique behavior.
- JSON/array types.
- Case sensitivity.

For critical mappings, use the actual DBMS or matching Testcontainers.

### 27.4. SQL Logging Does Not Replace Assertions

Logged SQL aids diagnosis, yet tests must still assert state and data. Printed SQL does not prove a successful commit.

## 28. Using Testcontainers for Integration Tests

When production-like PostgreSQL is needed, Testcontainers can spin up an ephemeral database for integration tests.

Flow:

```text
JUnit test suite
      |
      v
Start PostgreSQL container
      |
      v
Apply migrations
      |
      v
Create EntityManagerFactory / Spring context
      |
      v
Run flush-clear-reload tests
      |
      v
Rollback/cleanup
      |
      v
Stop container
```

### 28.1. Example JUnit Skeleton with Testcontainers

```java
@Testcontainers
class ProductDatabaseIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    // DataSource/JPA configuration is wired to
    // postgres.getJdbcUrl(), username and password.
    // Apply migrations before running tests.

    @Test
    void persistsThroughDatabase() {
        // Transactional persist/flush/clear/reload test.
    }
}
```

This is an **illustrative skeleton**, not a complete Spring configuration. Add dependencies and URL wiring matching your Spring Boot/test infrastructure version; ensure the DB image complies with project policies.

### 28.2. When Is a Container Needed?

- Entities using DB-specific types/functions.
- Critical foreign key/unique constraints.
- Optimistic/pessimistic locking.
- SQL migration contracts.
- Provider dialect behavior.
- Native SQL.
- Deferred constraints or DB triggers.

### 28.3. Test Speed

Containers are not required for every unit test. Separate fast pure unit tests from DB-backed JPA integration suites for both speed and high confidence.

## 29. Test Isolation: Rollback, Cleanup, and Parallelism

### 29.1. Every Test Needs Independent Data

Two tests creating the same SKU will hit unique conflicts if sharing a DB where earlier commits persist.

### 29.2. Rollback Is Useful but Has Limits

Rollback guarantees test transaction changes are not durable, yet it does not simulate the full transaction commit path.

### 29.3. What Does Rollback Not Always Restore?

- Sequence values may remain consumed (DBMS-dependent).
- Non-transactional external side effects.
- Data written by independent `REQUIRES_NEW` transactions may have committed.
- Out-of-transaction test jobs may not roll back with the test.
- Cache state and some in-memory effects may need separate resets.

### 29.4. Parallel Execution

When using a shared `EntityManagerFactory`/global Hibernate `Statistics`, parallel execution can scramble SQL counters or collide on fixtures.

Use separate databases/schemas or unique data identifiers when running in parallel.

### 29.5. Do Not Depend on Contiguous IDs

Sequences/`IDENTITY` can produce gaps across rollbacks or concurrent inserts. Tests should assert entity identity and relational correctness, never asserting "the new ID must equal old ID + 1" unless specifically required by a controlled generator.

## 30. Measuring SQL to Confirm Tests Actually Hit the Database

`flush()/clear()` only ensures L1 does not return a previously managed instance. If the specific goal is observing a JDBC SELECT, measure it.

### 30.1. Hibernate SQL Logging

With Hibernate 6, test environment settings might look like:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Enable bind value logging only when test data is non-sensitive; avoid logging credentials, PII, or production bind parameters.

### 30.2. Hibernate Statistics

```java
SessionFactory sessionFactory =
    emf.unwrap(SessionFactory.class);

Statistics stats =
    sessionFactory.getStatistics();
```

This is a Hibernate-specific API, not a JPA standard. `getPrepareStatementCount()` is useful for observation, though it does not always equal SQL execute calls when batching/reuse applies.

### 30.3. JDBC DataSource Instrumentation

To count actual `executeQuery/executeUpdate/executeBatch` calls, use a datasource proxy or appropriate JDBC tracing.

### 30.4. Verifying a SQL Round-Trip

A strong test can:

1. Disable/bypass the L2 cache.
2. Persist and flush.
3. Clear L1.
4. Start the SQL execution counter.
5. Invoke find/query.
6. Assert entity data.
7. Assert one SQL SELECT or matching pattern **if SQL count is an explicit test contract**.

Do not hardcode strict query counts in every mapping test; SQL shapes can vary across providers, versions, and fetch plans.

## 31. Inspecting Data from a Separate JDBC Connection

Another way to bypass ORM caches is reading via JDBC within an appropriate transaction.

### 31.1. Reading in the Same Connection/Transaction

If you obtain the JDBC connection participating in the JPA transaction, a scalar SELECT can verify the row JPA just flushed. Still, that result may represent **uncommitted state of the same transaction**, not durability.

### 31.2. Reading via an Independent Connection

To verify committed visibility:

1. Commit the JPA transaction.
2. Acquire an independent connection after commit.
3. Query the database.
4. Assert data.
5. Clean up the test.

### 31.3. Do Not Mix Transaction Managers Carelessly

A separately opened JDBC `Connection` does not automatically join JPA's transaction; reading before commit may miss data or cause lock waits.

### 31.4. When Are JDBC Assertions Appropriate?

- Verifying database-generated columns.
- Checking triggers/defaults.
- Verifying exact physical column names/formats.
- Inspecting join-table rows.
- Verifying DB constraints independently of the JPA entity lifecycle.

Standard mapping tests should still use `em.clear(); em.find()` to verify the JPA read path; JDBC serves as a targeted supplementary check.

## 32. When the Database Mutates Values: Defaults and Triggers

Suppose the database defines:

```sql
updated_at TIMESTAMP
    DEFAULT CURRENT_TIMESTAMP
```

or a trigger updating `updated_at` on UPDATE.

### 32.1. Why Can Java Objects Become Stale?

The provider may not refresh every server-generated column inside managed instances immediately after DML unless mapped/configured accordingly.

### 32.2. Testing Reload

```java
em.persist(entity);
em.flush();
em.clear();

Entity loaded = em.find(
    Entity.class,
    entityId
);
```

With valid mappings and controlled caching, database-generated values become observable.

### 32.3. refresh Is Also Useful

If keeping a managed instance:

```java
em.flush();
em.refresh(entity);
```

updates state from the DB; exact semantics depend on mapping and provider.

### 32.4. Commit Remains a Separate Milestone

A trigger firing during SQL execution does not mean data committed durably. For post-commit requirements, tests must establish proper transaction boundaries.

## 33. Optimization and N+1 Testing Require More Than flush/clear

This lesson focuses on correctness, yet `flush/clear` also helps establish objective conditions for performance measurement.

### 33.1. L1 Hides N+1

If a test preloaded `Customer`, iterating over `Orders` might issue no extra SELECTs; N+1 is masked by L1.

### 33.2. Fresh Persistence Context

Before measuring N+1:

```java
em.flush();
em.clear();
```

Then execute the query and traverse associations within the measured scope.

### 33.3. L2 Can Still Mask Query Counts

With a shared cache, test cold/warm paths separately or bypass/evict cache per a defined strategy.

### 33.4. Do Not Call clear Between Items to Fabricate N+1

Calling `clear()` between every `Order` measures an artificial pattern unrepresentative of normal requests. Benchmarks must reflect realistic workloads.

### 33.5. Additional Metrics

- SQL execution count.
- Entity/collection loads.
- Query/JDBC duration.
- Rows returned.
- Heap allocation.
- Cache hit/miss.

`flush()/clear()` is a context-control tool, not a full performance benchmarking framework.

## 34. Common Mistakes

### Mistake 1 — Persisting then finding in the same EntityManager and calling it a DB round-trip

L1 can return the managed object.

### Mistake 2 — Assuming flush commits

Flush sends DML within the transaction; rollback can still revert changes.

### Mistake 3 — Assuming clear auto-flushes pending changes

Clear detaches managed entities and can discard unflushed pending changes.

### Mistake 4 — Only asserting non-null ID

IDs can be allocated prior to INSERT.

### Mistake 5 — Only asserting Java getters after persist

Does not prove the provider maps columns accurately.

### Mistake 6 — saveAndFlush followed by findById without clear

The entity can still reside in L1.

### Mistake 7 — Using assertNotSame as proof of a JDBC SELECT

An L2 cache can hydrate a new instance.

### Mistake 8 — Reading in another EntityManager before writer commit

Transaction isolation can hide uncommitted writes.

### Mistake 9 — Using rollback tests to assert durable data

Rollback tests do not verify commit success.

### Mistake 10 — Asserting constraint errors only at flush

Deferred constraints may only trigger at commit.

### Mistake 11 — Treating a flush exception as proof of DB NOT NULL

Bean Validation can throw before SQL executes.

### Mistake 12 — Testing an ORM-generated schema when production uses separate migrations

Can mask mapping/schema drift.

### Mistake 13 — Testing on H2 and concluding PostgreSQL constraints behave identically

Dialects, sequences, types, locking, and deferred behavior differ.

### Mistake 14 — Checking collection.size() before flush

May reflect only the Java list, not relationships stored properly in the DB.

### Mistake 15 — Forgetting the owning side of a bidirectional relationship

Adding a child to the inverse collection without setting the FK-owning side may fail to persist the link.

### Mistake 16 — Adding CascadeType.ALL solely to make tests pass

Can introduce dangerous lifecycle semantics, especially with shared entities.

### Mistake 17 — Testing remove via em.contains()

Does not prove a DB DELETE ran.

### Mistake 18 — Calling em.clear() inside a service with other pending changes

Detaches all entities and can drop dirty updates waiting to be saved.

### Mistake 19 — Mutating a detached entity expecting commit to auto-save

Detached state receives no dirty checking like managed state.

### Mistake 20 — Forgetting merge returns a different managed instance

The input passed to `merge` stays detached.

### Mistake 21 — Running bulk JPQL UPDATE and asserting on old managed entities

Bulk DML can leave L1 stale.

### Mistake 22 — Using one EntityManager to test optimistic conflicts

Fails to create two independent actors/versions.

### Mistake 23 — Relying on implicit query AUTO flush to test mappings

Couples tests to query shape and flush mode, making them obscure.

### Mistake 24 — Hardcoding SQL counts in every entity test

Providers, fetch plans, and versions can alter statement counts while preserving semantics.

### Mistake 25 — Enabling L2 cache without documenting cache state

Round-trip tests might never actually hit the DB.

### Mistake 26 — Calling evictAll() in production to "cold test"

Disrupts caching for concurrent requests and degrades latency.

### Mistake 27 — Testing FK/UNIQUE errors and continuing in the failed transaction

The transaction may be rollback-only; subsequent results become unreliable.

### Mistake 28 — Running committing tests without cleanup

Leftover rows cause collisions and flaky tests.

### Mistake 29 — Assuming sequence numbers are always contiguous

Rollbacks, concurrency, and generator allocation introduce gaps.

### Mistake 30 — Executing zero SQL yet claiming JPA mappings are verified

Pure unit tests cannot replace persistence integration tests.

## 35. A Template Workflow for Writing JPA Integration Tests

Before writing a test, define what it verifies.

### 35.1. If the Goal Is Mapping Round-Trip

```text
Arrange:
  create test entity and prerequisite references

Act:
  persist/update/remove
  flush
  clear

Assert:
  find/query again
  compare persisted state
  verify relationships/constraints as needed

Cleanup:
  rollback transaction or reset test DB
```

### 35.2. If the Goal Is Commit Visibility

```text
Arrange:
  start with isolated DB fixture

Transaction T1:
  persist
  flush
  commit

Transaction T2:
  new EntityManager
  find/query
  assert committed state

Cleanup:
  independent cleanup transaction
```

### 35.3. If the Goal Is DB Constraints

```text
Arrange:
  migrate schema with constraint

Act:
  perform invalid DML from JPA/JDBC

Assert:
  failure at SQL/flush/commit according to DB semantics
  transaction rollback
  no invalid committed data
```

### 35.4. If the Goal Is Concurrency

```text
Arrange:
  create committed fixture

T1 and T2:
  load state independently
  coordinate updates in controlled order

Assert:
  expected conflict/atomicity/isolation
  committed final state correct
```

### 35.5. If the Goal Is SQL Round-Trip

```text
Arrange:
  disable/bypass shared cache
  start relevant JDBC SQL observation

Act:
  flush
  clear
  find/query

Assert:
  values
  observed SQL execution if that is test contract
```

## 36. Practice Exercises

### Exercise 1 — Detecting a False-Green Test

```java
Product p = new Product("A", "Mouse");
em.persist(p);

assertEquals(
    "Mouse",
    em.find(Product.class, p.getId()).getName()
);
```

**Question:** Has this test confirmed the database holds the row?

**Answer:** Not necessarily. `find` may return the entity from L1. Add `flush(); clear(); find()` and control L2 if a physical DB SELECT must be forced.

### Exercise 2 — Flush Differs from Commit

```java
tx.begin();
em.persist(product);
em.flush();
tx.rollback();
```

**Question:** Is `product` guaranteed to exist after rollback?

**Answer:** No. Flush synchronizes SQL inside the transaction; it does not commit.

### Exercise 3 — Clear Before Flush

```java
Product p = em.find(Product.class, id);
p.rename("Changed");
em.clear();
tx.commit();
```

**Question:** Will the `Changed` value be saved?

**Answer:** Not guaranteed; pending updates can be discarded when detached before flush. Storage tests must flush prior to clearing.

### Exercise 4 — SaveAndFlush

```java
Product p = repository.saveAndFlush(new Product(...));
Product reloaded = repository.findById(p.getId()).orElseThrow();
```

**Question:** Is `reloaded` guaranteed to be a fresh object?

**Answer:** No. The same persistence context can return the managed instance. Call `clear` or use a fresh context.

### Exercise 5 — L2 Cache

A `flush/clear/find` test passes, yet no SELECT appears in SQL logs.

**Answer:** Shared cache may be serving state. Disable/bypass L2 in the test or apply proper JDBC observation.

### Exercise 6 — Foreign Key

An `OrderLine` references a nonexistent `Order`.

**Question:** What is needed to prove the DB's FK works?

**Answer:** Use a schema migration containing the real FK, execute DML, verify failure at flush/commit and transaction rollback—do not rely solely on Bean Validation.

### Exercise 7 — Relationship Owning Side

`order.getLines().add(line)`, yet `line.order` is left unset.

**Answer:** The Java collection looks right, yet the FK is wrong. Test `flush/clear` and query the child; fix the domain helper to synchronize both sides.

### Exercise 8 — Remove

`em.remove(p)` followed by `assertFalse(em.contains(p))`.

**Answer:** Does not verify DB DELETE; use `flush/clear/find` or a fresh transaction.

### Exercise 9 — @Version

Two object references in the same EM both look up `Product#1`.

**Answer:** They usually point to one managed instance; independent EMs/transactions are needed to test optimistic locking.

### Exercise 10 — Deferred Constraint

`em.flush()` throws no error, yet `tx.commit()` fails.

**Answer:** Likely due to a database constraint evaluated at commit; this does not contradict how flush works.

### Exercise 11 — Bean Validation

`@NotBlank` rejects invalid data before INSERT.

**Question:** Has the DB CHECK constraint been verified?

**Answer:** No. The failure came from the validator; DB constraints need separate tests.

### Exercise 12 — AUTO Flush

A JPQL query causes the provider to emit an INSERT before returning results.

**Answer:** `AUTO` flush may be the cause. Use explicit `flush` when you want clear SQL checkpoints.

### Exercise 13 — Bulk DML

An UPDATE query modifies `Product` name, yet the old managed entity still shows the old name.

**Answer:** Bulk DML does not automatically sync L1; use `refresh` or intentional `flush/clear/reload`.

### Exercise 14 — Fresh Transaction

The writer flushes without committing; another reader EM cannot find the `Product`.

**Answer:** Likely due to isolation. Commit the writer first before checking committed visibility.

### Exercise 15 — Converter

An `AttributeConverter` maps a custom enum/code to a column.

**Answer:** Persist, flush, clear, find, and compare round-trip values; if physical DB representation matters, assert via JDBC/direct SQL.

### Exercise 16 — Duplicate SKU Test Fixtures

Two tests commit Products with a fixed SKU without cleaning up.

**Answer:** Prone to flaky unique failures. Isolate the DB, use planned rollback/cleanup, or assign unique identifiers.

### Exercise 17 — Sequence Gaps

A test expects contiguous IDs `101, 102, 103` across rollbacks.

**Answer:** Do not treat contiguous numbering as a general sequence/identity invariant.

### Exercise 18 — H2 vs. PostgreSQL

H2 tests pass, yet PostgreSQL migrations define a deferred foreign key.

**Answer:** Test against the target DBMS, especially for commit-time constraints.

### Exercise 19 — Preventing SQL SELECT

After `clear`, `assertNotSame(p, loaded)` passes.

**Question:** Does that suffice to assert a SELECT executed?

**Answer:** No. L2 may have been used; cache control and JDBC instrumentation are required.

### Exercise 20 — Choosing the Right Test

A feature must prove data written by transaction one is readable by transaction two after commit.

**Answer:** `flush/clear` inside one transaction is insufficient; use T1 commit, T2/new EntityManager read, then cleanup.

## 37. Self-Check Questions

**1. Why does persisting and finding in the same EntityManager easily produce false-green tests?**

Because the first-level cache can return the exact same managed instance without issuing a SELECT.

**2. What is the persistence context?**

The set of managed entities and state-tracking metadata maintained by an `EntityManager`.

**3. What is the primary effect of flush?**

Synchronizing pending changes to the database within the active transaction.

**4. Does flush commit the transaction?**

No.

**5. What does clear do?**

Detaches all managed entities from the persistence context.

**6. Does clear automatically flush?**

No.

**7. Why is flush typically called before clear in integration tests?**

To push pending DML to the DB before discarding managed state.

**8. What does assertSame inside one persistence context prove?**

Identity map behavior; it does not prove a database round-trip.

**9. Does assertNotSame after clear prove a SQL SELECT happened?**

No; a shared/L2 cache could still supply the state.

**10. To force a DB read, which caches must be considered?**

At least L1 and L2/shared caches, plus provider-specific query caches if relevant.

**11. What does EntityManagerFactory.getCache().evictAll() affect?**

The standard shared entity cache within provider support; not guaranteed to clear DB/driver caches.

**12. When is commit required in testing?**

When testing durability and cross-transaction visibility of committed changes.

**13. Does @DataJpaTest usually roll back after each test?**

Typically yes, with default transactional rollback in standard test slice configurations.

**14. Does saveAndFlush clear the persistence context?**

No.

**15. How many contexts does a @Version test require?**

Typically at least two independent contexts/transactions to simulate a stale update.

**16. Does a Bean Validation failure prove a DB constraint exists?**

No.

**17. Are unique/FK constraints always caught at flush?**

No; deferred constraints may only be checked at commit.

**18. Can Hibernate/JPA INSERT early due to IDENTITY?**

Yes, depending on provider/ID generation.

**19. Does a non-null ID prove a row was INSERTed?**

No.

**20. In @OneToMany(mappedBy=...), which side owns the FK?**

The side holding the owning association attribute, typically `@ManyToOne` with `@JoinColumn` on the child.

**21. Does checking collection.size before flush prove the FK?**

No.

**22. Does bulk JPQL UPDATE automatically update managed entities in L1?**

Do not assume so; re-synchronize state with an appropriate strategy.

**23. How does refresh differ from clear?**

`refresh` reloads one managed entity; `clear` detaches all managed entities.

**24. How does detach differ from clear?**

`detach` targets one entity; `clear` targets every entity in the context.

**25. Can close always be used instead of clear?**

No; `close` terminates the EntityManager lifecycle and is unsuitable for every environment or container-managed EM.

**26. Can a JPQL query trigger an auto-flush?**

Yes, particularly under `AUTO` flush mode inside a transaction per standard semantics.

**27. Does a test running on a JPA-generated schema verify production migrations?**

No.

**28. Why are Testcontainers / target DBMSs needed for certain tests?**

Because SQL dialects, constraints, ID strategies, and locks can differ from in-memory databases.

**29. Can a rolled-back transaction leave sequence gaps?**

Yes, depending on DBMS and generator semantics.

**30. When should JDBC assertions be used outside EntityManager?**

When verifying physical DB values, triggers/defaults, or SQL-visible state independently of ORM caches.

**31. Why shouldn't multiple negative constraint tests run in the same transaction after an error?**

The transaction may be marked rollback-only or the provider state may be corrupted.

**32. When should SQL logs/counters be inspected?**

When proving SQL execution or measuring query counts, not merely checking entity state.

**33. Should flush be considered safe outside a transaction?**

No. Flushing a transaction-scoped EntityManager generally requires an active transaction and may throw `TransactionRequiredException` otherwise.

**34. If a test passes after flush/clear yet rolls back, what is the accurate conclusion?**

In-transaction mapping round-trip was verified at an appropriate level, while post-commit durability remains unproven.

**35. What is the single most important testing formula?**

`Persist/modify → flush → clear → reload → assert`, plus **commit + fresh context** whenever durable persistence must be verified.

## 38. Real-World Scenario: Catching Bugs Before Deployment

A team builds an API to update a Product. Service:

```java
@Transactional
public void renameProduct(
        long productId,
        String newName) {

    Product product =
        em.find(Product.class, productId);

    product.rename(newName);
}
```

Legacy unit test:

```java
product.rename("New");

assertEquals("New", product.getName());
```

The test passes green yet fails to verify:

- `@Column(name="name")` matches the DB.
- Dirty checking emits an UPDATE.
- `@Version` increments.
- DB constraints permit the new name.
- Another transaction observes the new value post-commit.

### 38.1. Upgrading to a Purposeful Integration Test

1. Seed a Product fixture in the test database.
2. Call the service inside a real transaction.
3. Flush to force SQL.
4. Clear the test's persistence context.
5. Reload the Product via JPA.
6. Assert name and version.
7. Where durability matters, finish the committing transaction and read in a fresh EM.
8. Clean up fixtures.

### 38.2. Catching a Mapping Bug

Suppose the entity maps incorrectly:

```java
@Column(name="product_display_name")
private String name;
```

while the migration defines only `name`. When the provider builds UPDATE/SELECT, the integration test fails on SQL; plain-Java unit tests remain green.

### 38.3. Another Bug: Association Mapping

The service adds an `OrderLine` to `order.getLines()` yet forgets to set `line.order`. A collection-size unit test still passes, whereas a `flush` test throws an FK/NOT NULL error and a reload test reveals the broken graph.

### 38.4. A Concurrency Bug

A user updates a Product using a stale version. A single-EM test creates no conflict, whereas a two-EM/transaction test with `@Version` catches the race.

### 38.5. Recording Exact Test Scope

Not merely "JUnit passed," but:

```text
Test purpose: mapping round-trip
Database: PostgreSQL test instance
Schema source: versioned migrations
JPA provider: actual project provider
Transaction: rollback after assertions
L1: cleared before reload
L2: disabled/bypassed for database-read assertions
Assertions: persisted fields + associations + version
Additional commit test: separate EM/transaction when required
```

Recording these details clarifies what was proven and prevents false conclusions when configurations shift.

## 39. Closing Practical Rules

1. **Know clearly whether you are checking a Java object or database state.** They are two different things.
2. **Never treat `persist() → find()` in the same context as proof of a round-trip.**
3. **Call `flush()` to force pending DML synchronization** at the intended test checkpoint.
4. **Call `clear()` after flush** to avoid retrieving the managed instance from L1.
5. **Watch out for L2/shared caches** when verifying actual SQL SELECT execution.
6. **Never confuse flush with commit.** A transaction can still roll back.
7. **Use a fresh transaction after commit** when verifying durable/committed visibility.
8. **Avoid calling `clear()` carelessly while other pending changes exist**, or detached state may be lost.
9. **Test INSERT, UPDATE, DELETE, and relationships**, not just simple persists.
10. **Verify owning side, cascade, and `orphanRemoval` via reload** rather than inspecting Java collections alone.
11. **Remember constraints can fire at flush or commit**—do not hardcode assumptions against DB semantics.
12. **Distinguish Bean Validation errors from DB constraints**, as flush exceptions can arise prior to SQL.
13. **Use real schema migrations when verifying production contracts**, not just JPA-generated DDL.
14. **Run critical tests against a production-like DBMS**, especially for FKs, sequences, precision, and concurrency.
15. **Design test isolation and cleanup**, never relying on sequential IDs or leftover fixtures.
16. **Measure SQL explicitly when proving execution**, rather than using `assertNotSame` as a SQL counter.
17. **Separate JPA mapping tests from transaction/concurrency tests** so each test gives a clear conclusion.
18. **Treat `flush()/clear()` as persistence-context control tools for tests**, not a routine to "always run in production."

## 40. Conclusion

**`flush()` and `clear()` are two small yet vital operations in JPA integration testing.** They separate an assertion reading a managed in-memory object from an assertion exercising persistence storage and entity reload.

The sequence:

```java
em.persist(entity);
em.flush();

ID id = entity.getId();

em.clear();

Entity reloaded = em.find(Entity.class, id);

assertExpectedState(reloaded);
```

is the **mental template** for mapping tests requiring round-trip verification. In real programs, replace `ID`, `Entity`, and `assertExpectedState` with concrete types and assertions.

Remember, however, its three boundaries:

- **`flush()` does not commit**: rollback can still revert every change.
- **`clear()` only clears the persistence context/L1**: it does not necessarily bypass shared/L2 caches.
- **Reloading within the same transaction does not prove commit**: when cross-transaction durability or visibility is required, commit and verify in an independent context/transaction.

Combining these principles with real schema migrations, DB constraint tests, entity lifecycle verification, optimistic locking, and concurrency testing makes JPA test suites far more dependable: rather than merely confirming Java objects "look right," they prove **your metadata truly persists and reloads data accurately in the database your application will run on**.
