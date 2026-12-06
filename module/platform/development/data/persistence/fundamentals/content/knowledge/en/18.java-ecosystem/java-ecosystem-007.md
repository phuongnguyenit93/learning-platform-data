# Object–Relational Mapping and the Model Mismatches to Resolve

Java applications typically organize data into **objects**: an order has a customer, line items, status-checking methods, and business rules. Relational databases, by contrast, store data as **tables, rows, columns, primary keys, foreign keys, and constraints**. Both models describe the same domain yet differ in representation, lifecycle, identity, and data access.

**Object–Relational Mapping (ORM)** is the set of techniques bridging these two models: turning table rows into Java objects, turning object mutations into SQL statements, and tracking identity/lifecycles within a unit of work. In the Java ecosystem, **Jakarta Persistence (JPA)** defines a standard mapping API, while **Hibernate ORM** is a widely used implementation. An ORM does not eliminate SQL or database characteristics; it introduces an abstraction layer along with trade-offs that must be understood clearly.

This lesson belongs to the **Java Ecosystem** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Its context is designing a durable persistence layer in Java: understanding data models, queries, indexes, transactions, isolation, concurrency control, schema evolution, and performance. The focus here is not memorizing annotations, but **recognizing mismatches between the object model and the relational model, and choosing verified solutions**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain *object–relational impedance mismatch* — the gap between the object model and the relational model.
2. Map entities, primary keys, foreign keys, one-to-many relationships, and value objects onto relational tables.
3. Distinguish **object identity**, **database row identity**, **business equality**, and **entity lifecycle**.
4. Explain the difference between object graphs and JOIN results, as well as the consequences of lazy loading and N+1 queries.
5. Understand the scope of a persistence context, dirty checking, flush, commit, and cascade boundaries.
6. Use transactions, DB constraints, and optimistic locking to protect data under concurrent access.
7. Recognize issues in mapping data types, nulls, inheritance, collections, migrations, and query predicates.
8. Decide when an ORM fits versus when specialized queries/projections or explicit JDBC/SQL are needed.

## 2. Why Do the Two Models Not Align Perfectly?

### 2.1. The Java Object Model

In Java, an order can be modeled as a graph of objects referencing one another:

~~~text
PurchaseOrder object
  id: Long
  customer: Customer object
  status: OrderStatus
  items: List<OrderItem object>
  totalAmount: BigDecimal

Customer object
  id: Long
  displayName: String

OrderItem object
  sku: String
  quantity: int
  unitPrice: BigDecimal
  order: PurchaseOrder object
~~~

In memory:

- An object has **reference identity**, such as `a == b`.
- Reference graphs can contain cycles: `order.items[0].order == order`.
- Collections can be `List`, `Set`, or `Map`, with distinct ordering and uniqueness semantics.
- Object methods can enforce invariants and encapsulate internal state.
- An object can be instantiated with `new` before existing in the database.

### 2.2. The Relational Model

In a relational database, data is typically stored as:

~~~text
customers
+----+--------------+
| id | display_name |
+----+--------------+
|  7 | Minh         |
+----+--------------+

purchase_orders
+----+-------------+---------+--------------+---------+
| id | customer_id | status  | total_amount | version |
+----+-------------+---------+--------------+---------+
| 42 |           7 | CREATED |       250.00 |       0 |
+----+-------------+---------+--------------+---------+

order_items
+-----+----------+---------+----------+------------+
| id  | order_id | sku     | quantity | unit_price |
+-----+----------+---------+----------+------------+
| 101 |       42 | BOOK-01 |        2 |     125.00 |
+-----+----------+---------+----------+------------+
~~~

Links between rows are not object pointers: `purchase_orders.customer_id` holds a **foreign key value** pointing to `customers.id`; `order_items.order_id` points to `purchase_orders.id`. Retrieving combined information across tables may require `JOIN`s or multiple `SELECT` statements.

Comparison table:

| Characteristic | Java Objects | Relational Database |
|---|---|---|
| Identity | Object reference, or domain ID | Primary key / unique key value |
| Relationships | References and collections | Foreign keys, JOINs, join tables |
| Unit of operation | Objects and methods | Rows/row sets, SQL statements |
| Lifecycle | Created via `new`, GC, state mutation | `INSERT`, `UPDATE`, `DELETE`, transactions |
| Uniqueness | App logic, `equals/hashCode` | `PRIMARY KEY`, `UNIQUE` |
| Missing values | `null`, `Optional`, domain states | `NULL` and SQL three-valued logic |
| Inheritance | Classes/interfaces, polymorphism | No native Java-like inheritance; needs table strategies |
| Data loading | Traversing references already in memory | SQL queries, network I/O, caches |
| Concurrency | Multiple threads and objects in JVM | Multiple transactions/connections, locks, and MVCC |
| Querying | Traversal across an object graph | Filtering, JOIN, aggregation, sorting over row sets |

**Impedance mismatch** is the gap between the natural assumptions in these two columns. ORMs assist with mapping, yet the designer must decide which semantics to preserve and which costs are acceptable.

## 3. Self-Contained Example: An Order Across Tables and Entities

### 3.1. Design the Schema First

PostgreSQL example:

~~~sql
CREATE TABLE customers (
    id           BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE purchase_orders (
    id           BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT NOT NULL REFERENCES customers(id),
    status       VARCHAR(24) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0),
    version      BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE order_items (
    id         BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id   BIGINT NOT NULL REFERENCES purchase_orders(id),
    sku        VARCHAR(64) NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),
    CONSTRAINT uq_order_item_sku UNIQUE (order_id, sku)
);

CREATE INDEX idx_purchase_orders_customer
    ON purchase_orders (customer_id);

CREATE INDEX idx_order_items_order
    ON order_items (order_id);
~~~

Intentional characteristics:

- `PRIMARY KEY` and `FOREIGN KEY` protect identity and referential integrity even when data is written outside the ORM.
- `CHECK` and `NOT NULL` enforce single-row rules.
- `UNIQUE (order_id, sku)` states an order cannot contain two separate lines for the same SKU; adjust if the business permits duplicates.
- Indexes on foreign keys support JOINs and child lookups by parent, though whether a DBMS auto-creates foreign-key indexes depends on the engine. In PostgreSQL, creating a foreign key does not automatically create an index on the referencing child column.
- `total_amount` is stored as a total value; the application must keep it synchronized with line items, or omit the total column if computed on read. Never rely solely on annotations thinking the DBMS enforces this cross-table invariant automatically.

### 3.2. Representation in Jakarta Persistence

The Java snippets below show a **minimal set of entities**. A real project needs full imports, persistence provider configuration, repositories, dependencies, and tests; `jakarta.persistence.*` follows modern Jakarta Persistence.

~~~java
import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;
import java.math.BigDecimal;

@Entity
@Table(name = "customers")
public class CustomerEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    protected CustomerEntity() {}

    public CustomerEntity(String displayName) {
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public String getDisplayName() { return displayName; }
}
~~~

~~~java
public enum OrderStatus {
    CREATED, CONFIRMED, CANCELLED
}
~~~

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrderEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private CustomerEntity customer;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private OrderStatus status = OrderStatus.CREATED;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount = BigDecimal.ZERO;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    @OneToMany(mappedBy = "order",
               cascade = CascadeType.ALL,
               orphanRemoval = true)
    private List<OrderItemEntity> items = new ArrayList<>();

    protected PurchaseOrderEntity() {}

    public PurchaseOrderEntity(CustomerEntity customer) {
        this.customer = customer;
    }

    public void addItem(String sku, int quantity, BigDecimal unitPrice) {
        if (quantity <= 0 || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid order item");
        }
        OrderItemEntity item =
            new OrderItemEntity(this, sku, quantity, unitPrice);
        items.add(item);
        totalAmount = totalAmount.add(
            unitPrice.multiply(BigDecimal.valueOf(quantity))
        );
    }

    public Long getId() { return id; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public List<OrderItemEntity> getItems() {
        return List.copyOf(items);
    }
}
~~~

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(
    name = "order_items",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_order_item_sku",
        columnNames = {"order_id", "sku"}
    )
)
public class OrderItemEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrderEntity order;

    @Column(name = "sku", nullable = false, length = 64)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Column(name = "unit_price", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal unitPrice;

    protected OrderItemEntity() {}

    OrderItemEntity(
            PurchaseOrderEntity order,
            String sku,
            int quantity,
            BigDecimal unitPrice) {
        this.order = order;
        this.sku = sku;
        this.quantity = quantity;
        this.unitPrice = unitPrice;
    }
}
~~~

**What to understand from this example:**

1. `@Entity` marks a class managed by the persistence provider; `@Table` specifies the table name.
2. `@Id` marks the persistent identifier; `@GeneratedValue(IDENTITY)` illustrates DB-assigned identity keys.
3. `@ManyToOne` and `@JoinColumn` map the `customer` reference to column `customer_id`.
4. `@OneToMany(mappedBy = "order")` maps the item collection; `OrderItemEntity.order` is the **owning side** holding the foreign key.
5. `cascade = ALL` propagates persist/merge/remove operations from an order to its items, not to the customer.
6. `orphanRemoval = true` expresses the policy to delete a line item when removed from the managed collection; choose this only when the item's lifecycle truly belongs to the order.
7. `@Version` is a version field enabling optimistic locking, **not a DB lock or transaction manager**.
8. `@Column` describes mapping and can guide schema generation, yet in production real constraints must be created/maintained via controlled schema migrations.
9. `addItem` updates the collection, back-reference, and total amount together; if item edit/remove methods are added, they must maintain that consistency too.

This illustrates one design choice, not the only valid structure. Large systems may separate domain models from persistence entities to keep ORM annotations and lifecycles out of the business domain.

## 4. Identity: `==`, `equals()`, and Primary Keys Are Not Synonyms

One of the most error-prone differences is **identity**.

### 4.1. In-Memory Object Identity

In Java:

~~~java
CustomerEntity a = new CustomerEntity("Minh");
CustomerEntity b = new CustomerEntity("Minh");

System.out.println(a == b); // false: two distinct instances
~~~

Two objects have identical content yet distinct references. Without overriding `equals()`, standard object equality also treats them as unequal.

### 4.2. Database Identity

In the relational model, `customers.id = 7` identifies a row. Within **one persistence context**, JPA maintains an identity map per entity type and ID: reloading the same entity normally returns the same managed instance within that scope.

Across **two different persistence contexts**:

~~~text
Context A: CustomerEntity(id=7) -> Java object A
Context B: CustomerEntity(id=7) -> Java object B

Same DB row; can be two different Java instances.
~~~

Hence `a == b` is unreliable when comparing entities from different sessions/transactions.

### 4.3. `equals()` and `hashCode()` Pitfalls with Generated IDs

A newly constructed unpersisted entity may have `id == null`. After insert, the DB assigns an ID. If `hashCode()` depends directly on the ID, the object's hash code changes while sitting in a `HashSet`/`HashMap`, breaking key lookup.

Common choices and trade-offs:

- Use a **truly unique, immutable business key** to define equality when the domain has one.
- Use persistent ID equality with careful handling for unpersisted instances and consistent hash codes, verified against provider proxies and lifecycles.
- Avoid overriding `equals/hashCode` on entities that never require equality across persistence contexts; compare by ID at service/DTO boundaries.

Never copy-paste one `equals/hashCode` recipe blindly for every entity. Consider **when IDs are assigned**, provider proxies, inheritance, collection usage, and domain semantics.

## 5. Relationships: References and Collections vs. Foreign Keys and JOINs

### 5.1. Foreign Keys Define Persistent Relationships

In the example, the DB stores `order_items.order_id`. `OrderItemEntity.order` is the owning side of the foreign key mapping. `PurchaseOrderEntity.items` is the inverse view declared with `mappedBy`.

When maintaining a bidirectional association in memory, both sides must stay aligned:

~~~java
// addItem method in PurchaseOrderEntity:
OrderItemEntity item =
    new OrderItemEntity(this, sku, quantity, unitPrice);
items.add(item);
~~~

Adding an item to the collection without setting the foreign-key owner leaves in-memory state inconsistent with what gets persisted. Helper methods on the aggregate root prevent this bug.

**Bidirectional relationships are not mandatory.** If the app only navigates from item to order, a unidirectional mapping is simpler and has less state to keep synchronized.

### 5.2. Does `List` Guarantee Stored Order?

A Java `List<OrderItemEntity>` has an observable element order; a SQL table has **no default row order** when queried without `ORDER BY`. In an ORM:

- `@OrderBy` typically requests sorting by an entity attribute when loading the collection.
- `@OrderColumn` can map an element's **index** to a dedicated column to persist list order.
- Without an explicit ordering strategy, never rely on DB row order on read.

If ordering is a business requirement (e.g., line position on an invoice), model it with an explicit column and appropriate constraints/queries rather than expecting the DB to preserve insert order.

### 5.3. Many-to-Many May Need the Join Table as an Entity

A `Student ↔ Course` relationship can be modeled with a join table `enrollments(student_id, course_id)`. Once the relationship gains `enrolled_at`, `grade`, or `status`, however, it is no longer an anonymous link.

When a join table carries **its own data or domain logic**, model it as an `Enrollment` entity with explicit keys and fields instead of struggling with plain `@ManyToMany`.

Also: examine **cascade remove** on many-to-many carefully. Deleting an enrollment must not delete a course still attended by other students.

### 5.4. Aggregates and Lifecycle Ownership

Not every entity linked by a foreign key should be deleted by cascade. In our example:

- `OrderItem` has a lifecycle dependent on `PurchaseOrder`, making cascade and orphan removal reasonable.
- `Customer` exists independently of orders and must **not** be deleted when an order is deleted.

Aggregate boundaries in Domain-Driven Design are a domain decision; they do **not automatically equate** to tables, foreign keys, or cascade annotations. The ORM merely executes declared mapping rules without knowing business ownership semantics.

## 6. Entity Lifecycle and Persistence Context

ORMs introduce a state layer not directly visible in the table schema: the **entity lifecycle**.

| State (JPA) | Meaning | Consequence |
|---|---|---|
| **New / transient** | Created via `new`, not managed by a persistence context | No corresponding DB row yet from this instantiation |
| **Managed** | Managed by an `EntityManager` | Changes to persistent attributes can be detected and synchronized |
| **Detached** | Previously managed, now outside the context | Mutating the object does not write to the DB |
| **Removed** | Marked for deletion in the context | `DELETE` may be emitted at flush per provider rules |

Example:

~~~java
PurchaseOrderEntity order = new PurchaseOrderEntity(customer);
// Newly created; not yet a managed entity.

entityManager.persist(order);
// Entity is managed; INSERT may not run immediately.

entityManager.flush();
// Synchronizes needed changes to the DB via SQL.
// Not synonymous with COMMIT.
~~~

### 6.1. Dirty Checking

When a **managed** entity is mutated:

~~~java
PurchaseOrderEntity order =
    entityManager.find(PurchaseOrderEntity.class, orderId);

// Example domain method mutating state:
order.confirm();
~~~

the persistence provider can track changes (*dirty checking*) and emit `UPDATE` at flush instead of forcing explicit `repository.update` calls for every field. `confirm()` is just an example domain method; real code must define it on the entity.

**Do not assume the `UPDATE` runs immediately when a setter runs.** Flush timing depends on flush mode, provider, subsequent queries, and transaction boundaries.

### 6.2. Flush Is Not Commit

Distinguish clearly:

- **Flush:** the provider syncs persistence context changes to the database via SQL statements.
- **Commit:** the transaction finishes and changes become durably accepted per the DBMS transaction contract.

~~~text
BEGIN transaction
  entityManager.persist(order)
  entityManager.flush()       -> SQL INSERT may already have run
  business error occurs
ROLLBACK                      -> INSERT is rolled back
~~~

Seeing SQL in logs therefore **does not prove** the business operation committed. Conversely, unique or foreign-key violations may surface only at flush or commit, not on the line calling `persist()`.

### 6.3. Detached Entities and `merge()`

An entity loaded in an earlier transaction and carried outside its persistence context is **detached**. Editing it does not automatically persist.

`EntityManager.merge(detached)` finds or creates a corresponding **managed instance** and copies mergeable state per JPA rules; the **return value** is the managed instance, whereas the passed-in object remains detached.

This is a common source of bugs when applications edit an entity outside a transaction and merge stale state, silently overwriting concurrent updates. Design explicit update APIs, optimistic locking, and field-level edit permissions.

### 6.4. Persistence Context vs. Database Transaction

A persistence context manages an identity map and entity set; a transaction manages atomicity/consistency with the DBMS. In common transaction-scoped models, the two scopes closely align yet **are not identical concepts**.

Never keep a non-thread-safe `EntityManager` and share it across requests. `EntityManagerFactory` is designed to be shared, whereas `EntityManager` must follow the lifecycle and concurrency model managed by the framework/container.

## 7. Lazy Loading, Eager Loading, and the N+1 Problem

In an object model, code can navigate:

~~~java
for (PurchaseOrderEntity order : orders) {
    System.out.println(order.getCustomer().getDisplayName());
}
~~~

However, `order.getCustomer()` is not necessarily just an in-memory pointer dereference. If the association is unloaded, the provider may issue an extra SQL query.

### 7.1. N+1 Example

Suppose a service loads 100 orders in one SQL query, then loops to print each order's customer name.

~~~text
1 query:  SELECT ... FROM purchase_orders
N queries: SELECT ... FROM customers WHERE id = ?

Total can approach 101 queries for 100 orders.
~~~

If many orders share one customer, the first-level cache can reduce query counts; thus the number illustrates the pattern rather than a mandatory count.

N+1 typically inflates network round trips, latency, and DB load. Inspecting a Java method or entity count in memory cannot expose it; measure **actual SQL queries**.

### 7.2. Controlling Fetch Strategy by Use Case

Options depending on need:

- **Fetch join** to load an entity and related associations in a single query.
- **Entity graph** to ask the provider to load specific associations for a given access path.
- **DTO projection** when an API needs only a few fields, avoiding materializing full entity graphs.
- **Batch fetching** when the provider supports grouping multiple association loads into fewer queries.
- **Dedicated queries** via SQL/JPQL/DSL when reports need aggregations or tuned JOINs.

JPQL example fetching an order with its line items:

~~~java
PurchaseOrderEntity order = entityManager.createQuery(
    """
    select distinct o
    from PurchaseOrderEntity o
    left join fetch o.items
    where o.id = :orderId
    """,
    PurchaseOrderEntity.class
).setParameter("orderId", orderId)
 .getSingleResult();
~~~

Here `fetch join` loads `items` in the same query; `distinct` expresses the intent not to duplicate the parent entity in JPQL results. Deduplication behavior, emitted SQL, and returned row counts depend on provider/version; inspect real SQL.

### 7.3. Collection Fetch Join and Pagination

An order with multiple items spans **multiple SQL result rows** after a JOIN. Applying `LIMIT/OFFSET` directly to those joined rows can truncate a collection or return the wrong number of parent orders.

Thus **paginating parent entities alongside collection fetch joins** requires extra care. A common strategy:

1. Query a page of **order IDs** with the required filter and deterministic sort.
2. Load details for that ID set in a second query with the needed fetches.
3. Re-establish page order matching step one's results.

Providers may warn or fall back to in-memory pagination in some situations; never rely on that behavior as a default optimization.

### 7.4. Lazy Loading Outside the Persistence Context

Suppose a controller receives an entity and accesses `order.getItems()` after the transaction/persistence context has closed. If the collection is uninitialized, the provider may throw a lazy initialization exception.

More sustainable approaches:

- Build response DTOs **inside a valid application service/transaction**.
- Preload only needed associations via queries, projections, or entity graphs.
- Avoid keeping the persistence context open through the HTTP view layer solely to make lazy loading work.

Some applications enable *Open Session in View*, which can mask N+1 queries in views/controllers and stretch persistence coupling past business boundaries. If used, understand its trade-offs clearly.

## 8. Data Type Mapping: More Than Picking a Matching Class

Java types and DBMS types do not map one-to-one without subtleties.

### 8.1. Money: `BigDecimal` and `NUMERIC`

Java `double` is binary floating-point and cannot represent decimal fractions like `0.1` exactly. For monetary values, use `BigDecimal` paired with `NUMERIC(p, s)`/`DECIMAL(p, s)`.

~~~java
BigDecimal price = new BigDecimal("125.00");
BigDecimal quantity = BigDecimal.valueOf(2);
BigDecimal total = price.multiply(quantity);
~~~

Avoid `new BigDecimal(0.1)` when exact decimal `0.1` is intended. Also define **currency, scale, rounding**, and column precision explicitly. `BigDecimal.equals` compares scale as well (`1.0` does not equal `1.00`), whereas `compareTo` compares numerical value; pick according to semantics.

### 8.2. Time and Timezones

Java provides `LocalDate`, `LocalDateTime`, `Instant`, `OffsetDateTime`, and more. Databases offer `DATE`, `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, or similar types whose exact semantics vary across DBMSs.

Examples:

- **Date of birth** is typically `LocalDate` and `DATE`, needing no UTC instant.
- **Order creation timestamp** needs point-in-time semantics; `Instant` fits well if provider/driver/DBMS map it properly.
- **Local appointment time** may require a timezone ID and DST rules, not just an `Instant`.

In PostgreSQL, `timestamptz` stores an instant in time rather than preserving the caller's original timezone name. Standardize timezone handling across API and DB, and verify driver/provider mappings, especially when switching DBMSs.

### 8.3. `NULL`, Primitives, and `Optional`

SQL `NULL` represents missing/unknown values under three-valued logic; `WHERE col = NULL` does not work like Java equality and requires `IS NULL`.

In Java:

- `int`/`long` cannot represent null; `Integer`/`Long` can.
- `@Column(nullable = false)` expresses mapping/schema intent, yet does not replace an actual `NOT NULL` constraint in the DB.
- `Optional<T>` is useful at API/service boundaries for potentially absent results; never assume every provider supports `Optional` as a persistent field identically.
- Empty strings and `NULL` differ; define semantics clearly in the domain.

### 8.4. Enums, JSON, and Value Objects

`@Enumerated(EnumType.STRING)` stores readable enum names rather than ordinals. Still, **renaming an enum constant** can break mapping of existing rows; plan migrations or map stable explicit codes deliberately.

With `EnumType.ORDINAL`, reordering enum declarations silently corrupts the meaning of stored rows. That is why ordinal enum storage demands extreme caution.

For *value objects* such as an address, `@Embeddable` and `@Embedded` map fields directly into columns of the owning table:

~~~java
@Embeddable
public class AddressValue {
    @Column(name = "street")
    private String street;

    @Column(name = "city")
    private String city;

    protected AddressValue() {}

    public AddressValue(String street, String city) {
        this.street = street;
        this.city = city;
    }
}
~~~

~~~java
@Embedded
private AddressValue shippingAddress;
~~~

This is a local illustration. When an entity embeds two addresses (shipping/billing), `@AttributeOverrides` or another mapping design is needed to avoid column-name collisions.

JSON/JSONB works well for flexible attributes, yet is not a blanket answer for every relationship. When attributes require querying, JOINs, constraints, analytics, and clean schema evolution, evaluate normal relational modeling first.

## 9. Java Inheritance Does Not Equal Table Inheritance

Java supports:

~~~text
Payment
  |- CardPayment
  |- BankTransfer
~~~

Relational databases lack a universal built-in class-hierarchy polymorphism model. ORMs typically provide strategies:

| Strategy | High-Level Storage | Trade-Offs |
|---|---|---|
| `SINGLE_TABLE` | All subtypes share one table with a discriminator | Simpler polymorphic queries, yet many subtype-specific columns and `NULL`s |
| `JOINED` | Parent table + table per subtype | More normalized, yet queries often need JOINs |
| `TABLE_PER_CLASS` | Each concrete subclass gets its own table | Polymorphic queries may require UNIONs and be harder to tune per provider |

Never pick a strategy purely because a class diagram looks neat. Evaluate core queries, data constraints, migration impact, subtype count, and real traffic.

In many systems, **composition or a status enum + value objects** is simpler than inheritance. When subtypes genuinely differ in behavior and invariants, inheritance can make sense. Let domain needs and queries drive the choice, not the ORM itself.

## 10. Transactions, Dirty Checking, and Concurrency Control

### 10.1. ORMs Do Not Replace Transactions

If a service runs:

~~~text
Read order -> change status -> update inventory -> write audit
~~~

and each repository uses a separate transaction, failure on the last step can leave partial data committed. An ORM maps objects to SQL; it **does not automatically define business atomicity boundaries**.

In Spring, transactions normally belong on the application service:

~~~java
@Service
public class ConfirmOrderService {
    private final OrderRepository orders;
    private final InventoryRepository inventory;

    public ConfirmOrderService(
            OrderRepository orders, InventoryRepository inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void confirm(long orderId) {
        PurchaseOrderEntity order = orders.loadForBusinessOperation(orderId);
        int reserved = inventory.reserveFor(order);
        if (reserved != 1) {
            throw new IllegalStateException("Insufficient inventory");
        }
        order.confirm();
        // Managed entity: provider flushes changes when appropriate.
    }
}
~~~

This is a **design skeleton** requiring repository definitions, `confirm()`, and domain invariants. To commit/roll back together, all operations must join one transaction manager and compatible transactional resources. An annotation cannot span two independent databases or a message broker in one local transaction.

### 10.2. Optimistic Locking with `@Version`

Two transactions may load `purchase_orders.id = 42` at `version = 7`:

~~~text
T1 reads (status=CREATED, version=7)
T2 reads (status=CREATED, version=7)
T1 sets status=CONFIRMED, commits -> version becomes 8
T2 sets status=CANCELLED, tries to commit with version=7 -> conflict
~~~

With `@Version`, the provider typically emits a version-checked UPDATE similar to:

~~~sql
UPDATE purchase_orders
SET status = 'CONFIRMED',
    version = 8
WHERE id = 42
  AND version = 7;
~~~

This SQL only **illustrates the concept**; exact SQL, update counts, and increment timing depend on the provider. If no row matches the old version, JPA throws `OptimisticLockException` or the framework translates it accordingly. The transaction must roll back; if business rules allow retries, re-read fresh data and re-evaluate decisions.

`@Version` protects entity updates executed through provider version checks; it **does not automatically solve** cross-row invariants or external SQL updates running outside the ORM.

### 10.3. Bulk Updates and Native SQL Need Separate Care

JPQL bulk updates/deletes or native SQL modify rows directly without going through dirty checking and entity lifecycles. The persistence context may still hold **stale** objects, and bulk operations may not automatically increment/check versions like standard entity updates.

Around bulk updates, you may need `flush` beforehand and `clear`/`refresh` afterward per provider rules, plus explicit version/concurrency clauses in the SQL. Never cite `@Version` as proof that non-ORM write paths are guarded automatically.

### 10.4. Cascades Do Not Create New Transactions

`CascadeType.PERSIST` or `ALL` defines **propagation of entity operations**. It does not give each child its own transaction or replace `commit/rollback`.

For example, `persist(order)` with cascade inserts `order_items` within **one transaction**; if one line violates `UNIQUE (order_id, sku)`, the transaction fails and earlier writes roll back per DB rules. Cascade **never overrides DB constraints**.

## 11. Query by Use Case, Not by Object Graph Shape

### 11.1. Entities Are Not Always API DTOs

If a screen only needs order ID, customer name, and total amount, loading the full order entity and all collections can be wasteful. Use DTO projections:

~~~java
public record OrderSummary(
    Long orderId,
    String customerName,
    BigDecimal totalAmount
) {}
~~~

~~~java
List<OrderSummary> summaries = entityManager.createQuery(
    """
    select new com.example.OrderSummary(
        o.id, c.displayName, o.totalAmount
    )
    from PurchaseOrderEntity o
    join o.customer c
    where o.status = :status
    """,
    OrderSummary.class
).setParameter("status", OrderStatus.CONFIRMED)
 .getResultList();
~~~

The package name `com.example.OrderSummary` is illustrative; JPQL constructor expressions require the project's actual class/constructor name. Projections clarify read contracts and decouple API shapes from entity lifecycles.

### 11.2. Generated SQL Still Has Costs and Needs Indexes

ORM-generated SQL is not free. A query with `WHERE customer_id = ? ORDER BY id DESC LIMIT 20` still requires proper indexes, selectivity awareness, row limits, JOIN care, and execution plan review.

Practical workflow:

1. Capture real SQL/JPQL for an underperforming API.
2. Check query counts and returned rows for N+1 or over-fetching.
3. Inspect plans via DB tools like `EXPLAIN (ANALYZE, BUFFERS)` on PostgreSQL in an appropriate environment.
4. Adjust fetch plans, projections, indexes, or break work down by priority.
5. Re-verify p95/p99 latency, DB CPU/I/O, connection hold times, and correctness.

**Never fix N+1 simply by turning every association EAGER**: that can pull huge graphs, add unnecessary JOINs, or trigger N+1 elsewhere. Fetch strategy should be a per-use-case decision.

## 12. Schema Migrations and Data Contracts

### 12.1. Annotations Do Not Replace Schema Management

ORMs can auto-generate or validate schemas in development, yet production demands controlled migrations. Example:

~~~text
Version 1:
  purchase_orders.status VARCHAR(24)

Version 2:
  add purchase_orders.currency CHAR(3) NOT NULL
~~~

Adding a `NOT NULL` column directly onto a populated table can fail or require defaults/backfills. A safer workflow is typically:

1. **Expand:** add the column in a form compatible with old application code where possible.
2. **Backfill:** populate existing rows in bounded batches and verify quality.
3. **Deploy:** roll out new app code reading/writing cleanly across the transition.
4. **Contract:** once data and all app instances are ready, tighten `NOT NULL` and remove old mappings/columns.

DDL details, locking, and online execution capabilities depend on the DBMS. Never rely on ORM `schema auto-update` to choose safe migration ordering.

### 12.2. Database Constraints Remain the Final Guardrail

Java code can check `quantity > 0`, yet batch imports, migrations, ad-hoc SQL, or other services may also write data. Rules enforceable in the DB should be declared using:

- `PRIMARY KEY` and `UNIQUE` for identity/uniqueness.
- `FOREIGN KEY` for referential integrity.
- `NOT NULL` and `CHECK` for column/row predicates.
- Appropriate transaction/locking policies for concurrent invariants.

The ORM and database **protect correctness together** at different layers. When a DB constraint rejects a write, the service must classify the exception per DBMS/driver and roll back properly instead of treating every failure as a transient error to retry.

### 12.3. Object Models Can Evolve Faster Than Schemas

Renaming a Java field does not require renaming a DB column; `@Column(name=...)` keeps the mapping intact. Conversely, changing a SQL column name, length, or type affects multiple clients and stored data.

Maintain explicit mapping contracts, test migrations against legacy data, and avoid tight coupling between Java class names and table/column names. This is part of sustainable schema evolution, not merely Java refactoring.

## 13. When Does ORM Fit, and When Is Explicit SQL Needed?

| Need | When ORM/JPA Fits | When to Consider Alternatives |
|---|---|---|
| CRUD with domain entities and lifecycle rules | Identity map, change tracking, association mapping | Very simple domain or minimal abstraction preferred |
| Many associations with aggregate management | Cascades and tailored lazy/eager fetching | Huge object graphs or specialized query tuning needed |
| API lists reading few columns | DTO projections via JPQL/Criteria | Dedicated SQL/DSL offers tighter control |
| Multi-table aggregate reports | JPQL/Criteria covers straightforward cases | Plain SQL/DSL with CTEs, window functions, or vendor features |
| Bulk updates across millions of rows | Bulk operations if context is managed carefully | JDBC batch / bulk SQL to avoid instantiating millions of objects |
| Cross-DBMS portability | JPA gives a common abstraction layer | DB differences remain in isolation, locking, SQL, and types |
| Tuning unusual query plans | Native queries are available | JDBC, jOOQ, or SQL-centric libraries can be clearer |
| Complex multi-resource transactions | Transaction manager paired with ORM | Multiple resources require dedicated coordination strategies |

**JDBC** offers direct control over SQL and connection lifecycles at the cost of manual mapping, transactions, and plumbing. **MyBatis** or SQL-centric mappers keep SQL explicit with mapping convenience; **jOOQ** provides a strong SQL DSL (per config/edition). **Jakarta Persistence/Hibernate** fits when identity management, object mapping, and unit-of-work benefits outweigh abstraction costs.

You do not have to pick one tool for every use case. An ORM can handle business writes while projections or direct SQL handle reporting, as long as transaction boundaries, first-level caches, and concurrent write paths stay consistent.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating a Java entity as an exact mirror of a DB row | Ignores lifecycles, proxies, caches, and transactions | Distinguish domain models, persistence entities, and schemas |
| Mixing object references with foreign keys | Bidirectional relationships go out of sync | Designate owning side and use helper methods |
| Basing `equals/hashCode` on unassigned IDs | Hash collections break after persist | Design identity/equality with lifecycle in mind |
| Making every association `EAGER` | Over-fetching, bloated JOINs, or hidden N+1 | Fetch per use case via projections/entity graphs |
| Returning entities straight to JSON APIs | Lazy loading outside transaction, circular references | Use DTOs with clear data contracts |
| Calling `persist()` and assuming DB committed | Broken atomicity expectations | Separate persist, flush, and commit |
| Editing detached entities expecting auto-save | Changes silently lost | Manage persistence contexts and `merge()` explicitly |
| Putting cascade remove on every relationship | Accidentally deleting independent entities | Align ownership with business lifecycles |
| Using `double` for money | Representation and rounding errors | `BigDecimal` + NUMERIC, explicit scale/rounding |
| Using `EnumType.ORDINAL` and reordering enums | Existing rows silently change meaning | Use stable codes and controlled migrations |
| Trusting `@Version` to guard all SQL writes | Bulk SQL can bypass version checks | Enforce concurrency across every write path |
| Running ORM schema auto-update in production | Uncontrolled migrations and risky rollbacks | Versioned migrations with expand/backfill/contract |

## 15. Self-Check Exercises

### Exercise 1. Identity Differences

Two separate transactions load `CustomerEntity` with `id = 7`: object `a` in transaction A and `b` in B. Why can `a == b` be false even though both represent the same DB row?

**Hint:** `==` checks Java reference identity, not primary keys. JPA's identity map is scoped to a persistence context, not the whole JVM.

### Exercise 2. Owning Side of an Association

`OrderItemEntity` has `@ManyToOne` with `@JoinColumn(name = "order_id")`; `PurchaseOrderEntity` has `@OneToMany(mappedBy = "order")`. Adding an item to the collection without setting `item.order` causes what issue?

**Hint:** The owning side lacks the foreign key reference. Update both sides in memory or use a simpler unidirectional mapping.

### Exercise 3. N+1 Queries

A service loads 100 orders and loops over each to read customer names. SQL logs show 1 query for orders and nearly 100 queries for customers. What solution fits best if the API only returns order ID, customer name, and total amount?

**Hint:** A DTO projection with a JOIN fetching just those three columns; fetch joins or entity graphs are also options if entities are genuinely needed. Measure real SQL afterward.

### Exercise 4. Flush vs. Commit

`entityManager.persist(order)` followed by `flush()` emits an SQL INSERT, then the service throws an exception and rolls back. Does the order persist durably?

**Hint:** No. Flush syncs SQL within the transaction; only a successful commit finalizes changes per the DBMS contract.

### Exercise 5. Concurrently Updated Order

T1 and T2 both load an order at version 3. T1 confirms and commits, incrementing version. T2 tries to cancel using the stale version. How does `@Version` help?

**Hint:** The provider detects the version mismatch and reports an optimistic locking conflict; the service must roll back and re-read before deciding whether to retry.

### Exercise 6. Ordered Collections

The UI must display line items in user drag-and-drop order. Java uses a `List`, while the DB table `order_items` has no position column. Do queries guarantee order?

**Hint:** No. Add a position column with an explicit `ORDER BY` rule, or `@OrderColumn` when appropriate.

### Exercise 7. Changing an Enum

A table stores `status = 'CONFIRMED'` via `EnumType.STRING`. A developer renames enum `CONFIRMED` to `APPROVED` without migrating data. What is the risk?

**Hint:** Existing rows can no longer map to the enum. Plan compatibility/migrations or stable code mappings.

### Exercise 8. Bulk Update Outside the ORM

An app loads an entity into the persistence context, then runs native SQL updating that table. Re-reading the managed object in the same context: will it reflect the native update?

**Hint:** Not necessarily. Persistence context caching may hold stale data; use flush/clear/refresh appropriately and coordinate versioning/concurrency across mixed write paths.

### Exercise 9. Domain Inheritance

Java has three subclasses of `Payment`. Must you create one table per subclass?

**Hint:** No. Options include single-table, joined, table-per-class, or composition; choose based on queries, constraints, and schema evolution.

### Exercise 10. ORM Responsibilities

A service puts all ORM annotations in place, yet two repositories commit separately during a funds transfer. Are debit and credit guaranteed to commit together?

**Hint:** No. An ORM handles mapping, not guessing business transaction boundaries. The application service/transaction manager must coordinate one properly scoped transaction.

## 16. Takeaways

- **Objects and relations are distinct models.** ORMs bridge them via IDs, foreign keys, mappings, and persistence contexts without erasing differences in identity, collections, nulls, inheritance, data types, and lifecycles.
- **Entities are not just auto-saved POJOs.** Managed/detached states, dirty checking, flush, commit, and proxy/lazy loading govern when SQL runs and when changes become durable.
- **Relationships require explicit ownership.** Foreign keys, `mappedBy`, cascades, and orphan removal must align with business lifecycles to prevent missing or accidental deletes.
- **Fetching is a performance decision.** Measure N+1, select projections or fetch plans per use case, and avoid exposing unbounded entity graphs via APIs.
- **Never ignore the DBMS.** Constraints, indexes, transactions, isolation, optimistic locking, query plans, and schema migrations still require dedicated design and measurement.
- **ORM is a tool, not a mandatory template for every SQL query.** Combine JPA with SQL-centric access where helpful while keeping transactions and concurrency consistent across all write paths.

A resilient Java persistence layer starts not with annotation counts, but with clear understanding of **objects in memory, rows in tables, transaction boundaries, and actual query costs**. Once model mismatches are addressed intentionally, an ORM reduces boilerplate without obscuring database correctness and performance.
