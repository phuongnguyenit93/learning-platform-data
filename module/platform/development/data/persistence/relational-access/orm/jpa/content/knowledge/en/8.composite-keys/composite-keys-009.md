# Querying by Components of a Composite Key in JPA

In relational databases, a **composite primary key** consists of two or more columns. For instance, each order line is identified by the pair **(order ID, line sequence number)**. Neither `order_id` nor `line_no` alone uniquely identifies every row, yet applications frequently need to fetch **all lines belonging to an order**—in other words, querying by **one component of the composite key**.

In Jakarta Persistence (JPA), query syntax depends on **how the composite key is mapped**:

- With `@EmbeddedId`, key components live inside an embedded object; queries use paths like `line.id.orderId`.
- With `@IdClass`, `@Id`-annotated fields are declared directly on the entity; queries use `line.orderId`.
- `EntityManager.find(...)` retrieves **exactly one entity by the full key**, not a partial-key lookup mechanism.
- JPQL, the Criteria API, or Spring Data JPA query methods can filter by **one or more components** and return a result collection.

This lesson uses an order example to explain query syntax, SQL translation, result cardinality, indexing, and common pitfalls.

## 1. Sample Data with a Composite Primary Key

Suppose a sales system stores order line items in the `order_lines` table:

~~~sql
CREATE TABLE order_lines (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_code VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT pk_order_lines PRIMARY KEY (order_id, line_no),
    CONSTRAINT ck_order_lines_quantity CHECK (quantity > 0)
);
~~~

Sample data:

| `order_id` | `line_no` | `product_code` | `quantity` |
| ---: | ---: | --- | ---: |
| 1001 | 1 | BOOK-01 | 2 |
| 1001 | 2 | PEN-03 | 5 |
| 1001 | 3 | BAG-10 | 1 |
| 1002 | 1 | BOOK-01 | 1 |
| 1002 | 2 | NOTE-02 | 3 |

The pair `(1001, 1)` identifies one specific line. However, `order_id = 1001` returns **three rows**. `line_no = 1` returns **two rows** because multiple orders have a line number 1.

~~~text
Composite key of OrderLine = (orderId, lineNo)
                             /               \
                            /                 \
                   orderId = 1001           lineNo = 1
                   -> multiple rows         -> multiple rows
                            \                 /
                             \               /
                             (1001, 1)
                         -> one unique row
~~~

Uniqueness is guaranteed across **the entire key combination**, not inferred for any individual component on its own.

### 1.1. Three Distinct Query Requirements

~~~sql
-- Find exactly one line by the full key:
SELECT * FROM order_lines
WHERE order_id = 1001 AND line_no = 2;

-- Find multiple lines by the order_id component:
SELECT * FROM order_lines
WHERE order_id = 1001
ORDER BY line_no;

-- Find the first lines across orders:
SELECT * FROM order_lines
WHERE line_no = 1
ORDER BY order_id;
~~~

JPA supports all three, though Java property paths differ from SQL column names and differ between `@EmbeddedId` and `@IdClass`.

## 2. Representing a Composite Key with @EmbeddedId

### 2.1. Creating the @Embeddable Key Class

Using Jakarta Persistence 3.x with imports from `jakarta.persistence.*`:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {

    private static final long serialVersionUID = 1L;

    @Column(name = "order_id", nullable = false)
    private Long orderId;

    @Column(name = "line_no", nullable = false)
    private Integer lineNo;

    protected OrderLineId() {
        // JPA requires a no-arg constructor.
    }

    public OrderLineId(Long orderId, Integer lineNo) {
        this.orderId = Objects.requireNonNull(orderId);
        this.lineNo = Objects.requireNonNull(lineNo);
    }

    public Long getOrderId() {
        return orderId;
    }

    public Integer getLineNo() {
        return lineNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof OrderLineId that)) {
            return false;
        }
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNo, that.lineNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNo);
    }
}
~~~

`OrderLineId` is a **value type holding both key components**. It is not a standalone entity, needs no `@Entity`, and has no separate table. The key class must satisfy JPA primary key requirements, including an appropriate no-arg constructor, `Serializable`, and `equals/hashCode` consistent with key equality.

While the entity is managed, **never modify its primary key values**. Changing `orderId` or `lineNo` after persisting is not a safe ID update; if identity must change, perform a business delete/recreate or redesign the identifier.

### 2.2. Embedding the Key into the Entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    @Column(name = "product_code", nullable = false, length = 64)
    private String productCode;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {
    }

    public OrderLine(
            OrderLineId id,
            String productCode,
            int quantity) {
        this.id = id;
        this.productCode = productCode;
        this.quantity = quantity;
    }

    public OrderLineId getId() {
        return id;
    }

    public String getProductCode() {
        return productCode;
    }

    public int getQuantity() {
        return quantity;
    }

    public void changeQuantity(int newQuantity) {
        if (newQuantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be greater than 0");
        }
        this.quantity = newQuantity;
    }
}
~~~

Corresponding mapping:

| Java Path | SQL Column | Part of Primary Key? |
| --- | --- | --- |
| `line.id.orderId` | `order_id` | Yes |
| `line.id.lineNo` | `line_no` | Yes |
| `line.productCode` | `product_code` | No |
| `line.quantity` | `quantity` | No |

At the Java layer, `OrderLine` has **one `id` attribute**, which holds **two key fields** inside it. Therefore, JPQL queries traverse through `id` to reach each component.

## 3. Querying @EmbeddedId with JPQL

JPQL operates on **entities and Java attributes**, not directly on SQL table or column names. To filter by order ID `1001`:

~~~java
List<OrderLine> lines = em.createQuery(
    """
    SELECT l
    FROM OrderLine l
    WHERE l.id.orderId = :orderId
    ORDER BY l.id.lineNo
    """,
    OrderLine.class
)
.setParameter("orderId", 1001L)
.getResultList();
~~~

Line by line:

- `FROM OrderLine l`: uses the entity name `OrderLine`, not the table name `order_lines`.
- `l.id`: accesses the `@EmbeddedId` field on the entity.
- `l.id.orderId`: accesses **the `orderId` component of the composite key**.
- `:orderId`: parameter bound via `setParameter`, avoiding string concatenation in queries.
- `ORDER BY l.id.lineNo`: sorts by the `lineNo` key component for deterministic ordering within an order.
- `getResultList()`: returns a **list** because one `orderId` can correspond to multiple `OrderLine` rows.

The provider can generate equivalent SQL:

~~~sql
SELECT order_id, line_no, product_code, quantity
FROM order_lines
WHERE order_id = ?
ORDER BY line_no;
~~~

`l.id.orderId` is the **property path**, while `order_id` is the **physical column name** specified by `@Column(name = "order_id")`.

### 3.1. Querying by the Second Component

~~~java
List<OrderLine> firstLines = em.createQuery(
    """
    SELECT l
    FROM OrderLine l
    WHERE l.id.lineNo = :lineNo
    ORDER BY l.id.orderId
    """,
    OrderLine.class
)
.setParameter("lineNo", 1)
.getResultList();
~~~

Results can include the first line from multiple orders. Never call `getSingleResult()` assuming `lineNo = 1` is unique.

### 3.2. Combining Both Key Components in WHERE

~~~java
List<OrderLine> result = em.createQuery(
    """
    SELECT l
    FROM OrderLine l
    WHERE l.id.orderId = :orderId
      AND l.id.lineNo = :lineNo
    """,
    OrderLine.class
)
.setParameter("orderId", 1001L)
.setParameter("lineNo", 2)
.getResultList();
~~~

With the full combination, the primary key constraint guarantees **at most one row**. Even so, when you already have both key values and simply want the entity, `EntityManager.find` usually expresses intent more clearly (see section 4).

### 3.3. Combining a Key Component with a Regular Attribute

For example, finding item `BOOK-01` within an order:

~~~java
List<OrderLine> books = em.createQuery(
    """
    SELECT l
    FROM OrderLine l
    WHERE l.id.orderId = :orderId
      AND l.productCode = :productCode
    ORDER BY l.id.lineNo
    """,
    OrderLine.class
)
.setParameter("orderId", 1001L)
.setParameter("productCode", "BOOK-01")
.getResultList();
~~~

The key component is accessed via `l.id.orderId`, while the regular field simply uses `l.productCode`. You do not need—and should not construct—a fake `OrderLineId` with `lineNo = null` to filter by order.

### 3.4. Range Query on a Key Component

~~~java
List<OrderLine> range = em.createQuery(
    """
    SELECT l
    FROM OrderLine l
    WHERE l.id.orderId = :orderId
      AND l.id.lineNo BETWEEN :fromLine AND :toLine
    ORDER BY l.id.lineNo
    """,
    OrderLine.class
)
.setParameter("orderId", 1001L)
.setParameter("fromLine", 2)
.setParameter("toLine", 10)
.getResultList();
~~~

The `BETWEEN` predicate applies to the numeric `lineNo` field. This demonstrates using **one or more composite key components as ordinary query properties**, provided paths and data types match.

## 4. Distinguishing EntityManager.find from Partial-Key Queries

`EntityManager.find(Class<T>, Object primaryKey)` looks up an entity using **the entire identifier**. With `@EmbeddedId`:

~~~java
OrderLineId key = new OrderLineId(1001L, 2);
OrderLine line = em.find(OrderLine.class, key);

if (line == null) {
    System.out.println("Line (1001, 2) not found");
}
~~~

JPA may retrieve the entity from the active persistence context or issue SQL if needed. The distinction is that `find` returns **one entity or null**, because the supplied key is complete.

**Flawed mental model**:

~~~java
// Do not use null to mean "do not filter by lineNo":
OrderLineId partialKey = new OrderLineId(1001L, null);
OrderLine line = em.find(OrderLine.class, partialKey);
~~~

Aside from the sample constructor intentionally rejecting null, in the data model `(1001, null)` is not a complete primary key. JPA does not interpret null fields as wildcards.

Use JPQL/Criteria for partial filtering, and `find` when you already possess the **exact full key**:

| Requirement | Appropriate Tool | Expected Result |
| --- | --- | --- |
| Find `(1001, 2)` | `em.find(OrderLine.class, new OrderLineId(1001L, 2))` | Single entity or null |
| Find all lines of order 1001 | JPQL/Criteria `l.id.orderId = :orderId` | List, possibly empty |
| Find all line number 1s | JPQL/Criteria `l.id.lineNo = :lineNo` | List across multiple orders |
| Count lines in an order | JPQL `COUNT(l)` with `l.id.orderId` | A scalar count |
| Return only a few fields to a screen | JPQL projection | List of DTOs, avoiding managed entities unnecessarily |

## 5. Selecting Only Needed Columns from a Composite Key

A screen does not always need the full entity. You can select individual attributes with JPQL:

~~~java
List<Integer> lineNumbers = em.createQuery(
    """
    SELECT l.id.lineNo
    FROM OrderLine l
    WHERE l.id.orderId = :orderId
    ORDER BY l.id.lineNo
    """,
    Integer.class
)
.setParameter("orderId", 1001L)
.getResultList();
~~~

For structured results, use a DTO record:

~~~java
package com.example.shop.dto;

public record OrderLineRow(
    Long orderId,
    Integer lineNo,
    String productCode,
    int quantity
) {
}
~~~

A JPQL constructor expression instantiates the record directly with the selected values:

~~~java
List<OrderLineRow> rows = em.createQuery(
    """
    SELECT new com.example.shop.dto.OrderLineRow(
        l.id.orderId,
        l.id.lineNo,
        l.productCode,
        l.quantity
    )
    FROM OrderLine l
    WHERE l.id.orderId = :orderId
    ORDER BY l.id.lineNo
    """,
    OrderLineRow.class
)
.setParameter("orderId", 1001L)
.getResultList();
~~~

`OrderLineRow` is not a JPA entity. The record itself is not managed by the persistence context and does not synchronize updates back to the database. Key component paths remain `l.id.orderId` and `l.id.lineNo` even when the result is not an entity.

### 5.1. Counting or Aggregating by a Key Component

~~~java
Long count = em.createQuery(
    """
    SELECT COUNT(l)
    FROM OrderLine l
    WHERE l.id.orderId = :orderId
    """,
    Long.class
)
.setParameter("orderId", 1001L)
.getSingleResult();
~~~

Or counting lines per order:

~~~java
List<Object[]> counts = em.createQuery(
    """
    SELECT l.id.orderId, COUNT(l)
    FROM OrderLine l
    GROUP BY l.id.orderId
    ORDER BY l.id.orderId
    """,
    Object[].class
).getResultList();
~~~

`COUNT` returns `Long`. In the grouped query, each `Object[]` holds `orderId` first and the line count second. In larger applications, replace `Object[]` with a DTO constructor projection to avoid manual casting.

## 6. Querying by Key Components with the Criteria API

The Criteria API is helpful when filters are constructed dynamically from user input or inside reusable query builders.

With `@EmbeddedId`, Criteria paths must traverse through `id`:

~~~java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Path;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<OrderLine> query =
    cb.createQuery(OrderLine.class);

Root<OrderLine> line = query.from(OrderLine.class);
Path<Long> orderIdPath = line.get("id").get("orderId");
Path<Integer> lineNoPath = line.get("id").get("lineNo");

query.select(line)
     .where(cb.equal(orderIdPath, 1001L))
     .orderBy(cb.asc(lineNoPath));

List<OrderLine> result =
    em.createQuery(query).getResultList();
~~~

Here, `line.get("id").get("orderId")` corresponds to JPQL `l.id.orderId`. Strings `"id"`, `"orderId"`, and `"lineNo"` are **Java attribute names**, not `"order_id"` or `"line_no"` in the database.

### 6.1. Dynamic Multi-Condition Filters

Example optionally filtering by `orderId`, `lineNo` minimum, or `productCode`:

~~~java
import jakarta.persistence.criteria.Predicate;
import java.util.ArrayList;
import java.util.List;

public List<OrderLine> searchLines(
        EntityManager em,
        Long orderId,
        Integer minLine,
        String productCode) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<OrderLine> query =
        cb.createQuery(OrderLine.class);

    Root<OrderLine> root = query.from(OrderLine.class);
    List<Predicate> filters = new ArrayList<>();

    if (orderId != null) {
        filters.add(cb.equal(
            root.get("id").get("orderId"), orderId));
    }

    if (minLine != null) {
        filters.add(cb.ge(
            root.<OrderLineId>get("id")
                .<Integer>get("lineNo"), minLine));
    }

    if (productCode != null && !productCode.isBlank()) {
        filters.add(cb.equal(
            root.get("productCode"), productCode));
    }

    query.select(root)
         .where(filters.toArray(new Predicate[0]))
         .orderBy(
             cb.asc(root.get("id").get("orderId")),
             cb.asc(root.get("id").get("lineNo"))
         );

    return em.createQuery(query).getResultList();
}
~~~

If no filters are supplied, the example returns every row in the table. Real APIs need **authorization rules, result limits, and pagination**; take special care never to let users query lines of orders outside their authorized scope.

### 6.2. Using the Static Metamodel When Available

If the project generates the JPA static metamodel, such as `OrderLine_` and `OrderLineId_`, paths can be written as:

~~~java
root.get(OrderLine_.id).get(OrderLineId_.orderId)
~~~

This prevents typos in attribute names and gives stronger compile-time type checking in IDEs. Generating the metamodel requires appropriate annotation-processor/build setup and is optional; string-based queries remain valid.

## 7. With @IdClass: How Do Query Paths Differ?

`@IdClass` is JPA's alternative way of mapping composite keys. Instead of an `@EmbeddedId` field, the entity declares **multiple `@Id` attributes directly**.

Suppose inventory stock is identified by `warehouseCode` and `sku`.

### 7.1. Key Class for @IdClass

~~~java
package com.example.shop.domain;

import java.io.Serializable;
import java.util.Objects;

public class InventoryStockId implements Serializable {

    private static final long serialVersionUID = 1L;

    public String warehouseCode;
    public String sku;

    public InventoryStockId() {
    }

    public InventoryStockId(String warehouseCode, String sku) {
        this.warehouseCode = warehouseCode;
        this.sku = sku;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof InventoryStockId that)) {
            return false;
        }
        return Objects.equals(warehouseCode, that.warehouseCode)
            && Objects.equals(sku, that.sku);
    }

    @Override
    public int hashCode() {
        return Objects.hash(warehouseCode, sku);
    }
}
~~~

Key field names and types in `InventoryStockId` must match the entity's `@Id` attributes. In this example, both are `String`.

### 7.2. Entity Using @IdClass

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.Table;

@Entity
@Table(name = "inventory_stock")
@IdClass(InventoryStockId.class)
public class InventoryStock {

    @Id
    @Column(name = "warehouse_code")
    private String warehouseCode;

    @Id
    @Column(name = "sku")
    private String sku;

    @Column(name = "available")
    private int available;

    protected InventoryStock() {
    }

    public String getWarehouseCode() {
        return warehouseCode;
    }

    public String getSku() {
        return sku;
    }

    public int getAvailable() {
        return available;
    }
}
~~~

Corresponding SQL schema:

~~~sql
CREATE TABLE inventory_stock (
    warehouse_code VARCHAR(40) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    available INTEGER NOT NULL,
    PRIMARY KEY (warehouse_code, sku)
);
~~~

### 7.3. JPQL by Individual Fields with @IdClass

Because key fields sit **directly on the entity**, JPQL does not traverse through `id`:

~~~java
List<InventoryStock> stocks = em.createQuery(
    """
    SELECT s
    FROM InventoryStock s
    WHERE s.warehouseCode = :warehouseCode
    ORDER BY s.sku
    """,
    InventoryStock.class
)
.setParameter("warehouseCode", "HCM-01")
.getResultList();
~~~

To look up by `sku` across all warehouses:

~~~java
List<InventoryStock> inWarehouses = em.createQuery(
    """
    SELECT s
    FROM InventoryStock s
    WHERE s.sku = :sku
    ORDER BY s.warehouseCode
    """,
    InventoryStock.class
)
.setParameter("sku", "BOOK-01")
.getResultList();
~~~

With the Criteria API:

~~~java
Root<InventoryStock> root = query.from(InventoryStock.class);
query.where(cb.equal(root.get("warehouseCode"), "HCM-01"));
~~~

With a full key, `find` still takes an **instance of the ID class**:

~~~java
InventoryStockId key =
    new InventoryStockId("HCM-01", "BOOK-01");

InventoryStock stock =
    em.find(InventoryStock.class, key);
~~~

### 7.4. Syntax Comparison Table

| Requirement | `@EmbeddedId`: OrderLine | `@IdClass`: InventoryStock |
| --- | --- | --- |
| Key declaration on entity | `@EmbeddedId private OrderLineId id` | `@Id` placed on each field |
| First component path | `l.id.orderId` | `s.warehouseCode` |
| Second component path | `l.id.lineNo` | `s.sku` |
| Criteria component path | `root.get("id").get("orderId")` | `root.get("warehouseCode")` |
| Query by full key | `find(OrderLine.class, new OrderLineId(...))` | `find(InventoryStock.class, new InventoryStockId(...))` |
| Filter by partial key | JPQL/Criteria returning entity list | JPQL/Criteria returning entity list |

Remember that **attribute names in the Java model govern query paths**, regardless of whether both approaches map to the exact same multi-column SQL primary key.

## 8. Spring Data JPA: Querying by Key Components from Repositories

**Spring Data JPA** is a library built on top of JPA providing repository abstractions and derived query methods. The `findBy...` methods below **are not part of the standard JPA API**.

### 8.1. Repository for @EmbeddedId

~~~java
package com.example.shop.repository;

import com.example.shop.domain.OrderLine;
import com.example.shop.domain.OrderLineId;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderLineRepository
        extends JpaRepository<OrderLine, OrderLineId> {

    // "id.orderId" navigates to the component inside EmbeddedId.
    List<OrderLine> findById_OrderId(Long orderId);

    // Explicit query when clear ordering is desired.
    @Query("""
           SELECT l
           FROM OrderLine l
           WHERE l.id.orderId = :orderId
           ORDER BY l.id.lineNo
           """)
    List<OrderLine> listByOrderId(
        @Param("orderId") Long orderId);
}
~~~

In `findById_OrderId`, the underscore helps Spring Data split the nested property path: `id` → `orderId`. This avoids ambiguity when property names could be parsed multiple ways.

Usage:

~~~java
List<OrderLine> lines =
    orderLineRepository.findById_OrderId(1001L);

// When the full key is known, use standard ID-based repository methods:
Optional<OrderLine> one = orderLineRepository.findById(
    new OrderLineId(1001L, 2)
);
~~~

The second generic argument of `JpaRepository<OrderLine, OrderLineId>` is the **full key type** `OrderLineId`. Do not change it to `Long` simply because you frequently filter by `orderId`.

### 8.2. Repository for @IdClass

~~~java
package com.example.shop.repository;

import com.example.shop.domain.InventoryStock;
import com.example.shop.domain.InventoryStockId;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface InventoryStockRepository
        extends JpaRepository<InventoryStock, InventoryStockId> {

    List<InventoryStock> findByWarehouseCode(String warehouseCode);

    List<InventoryStock> findBySku(String sku);
}
~~~

Because both key components are direct fields on the entity, method names reference `WarehouseCode` and `Sku` directly.

### 8.3. Paginating by One Key Component

For very long lists, use paginated queries:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PagedOrderLineRepository
        extends JpaRepository<OrderLine, OrderLineId> {

    Page<OrderLine> findById_OrderId(Long orderId, Pageable pageable);
}
~~~

Example:

~~~java
Pageable firstPage = PageRequest.of(
    0,
    20,
    Sort.by("id.lineNo").ascending()
);

Page<OrderLine> page =
    repository.findById_OrderId(1001L, firstPage);
~~~

This assumes Spring Data imports for `PageRequest` and `Sort`. When filtering by a single `orderId`, `lineNo` is unique within that order and provides a stable sort order.

When paginating across **multiple orderIds**, sort by both `orderId` and then `lineNo` so multiple rows never tie on sort keys. Offset pagination can shift results if rows are inserted or deleted between page reads; strict consistency requirements may warrant keyset pagination or snapshot isolation.

## 9. Querying When a Key Component Is Also a Foreign Key: @MapsId

In real models, `order_id` is often a foreign key from `order_lines` to `purchase_orders`. When `OrderLine` needs a JPA association to `PurchaseOrder` while keeping its composite key, combine `@EmbeddedId` and `@MapsId`.

Assume `PurchaseOrder` is mapped as an entity with `Long id`. This is an **alternative variant** of `OrderLine` from section 2; do not paste it into the old class without adjusting declarations:

~~~java
@Entity
@Table(name = "order_lines")
public class OrderLineWithOrder {

    @EmbeddedId
    private OrderLineId id;

    @MapsId("orderId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    protected OrderLineWithOrder() {
    }

    // Constructors/getters/other attributes as needed.
}
~~~

`@MapsId("orderId")` states that the `order` association shares the `orderId` component of `OrderLineId` as both foreign key and primary key. The underlying `order_id` column does not need a separate numeric field that could cause duplicate writes.

Two useful query paths exist:

~~~jpql
-- Access composite key component:
SELECT l
FROM OrderLineWithOrder l
WHERE l.id.orderId = :orderId

-- Access association to parent entity:
SELECT l
FROM OrderLineWithOrder l
WHERE l.order.id = :orderId
~~~

Both express filtering on the same order ID in this model. However, they are **different paths**; how the provider generates SQL or joins can vary by query and mapping.

Use `l.id.orderId` when you care only about the key component. Use `l.order` when accessing other parent attributes or joining through the association.

You do not have to declare `@MapsId` merely to query by one key component. If the entity only needs `orderId` as a value, the plain `@EmbeddedId` model in section 2 works fine.

## 10. Performance: Composite Key Indexes and Column Order

SQL `PRIMARY KEY (order_id, line_no)` normally creates or uses an index enforcing uniqueness. For multi-column B-tree indexes, **column order** determines which predicates can leverage the leading prefix of the index effectively.

With a composite key index ordered as:

~~~sql
PRIMARY KEY (order_id, line_no)
~~~

Typical queries:

| Predicate | Ability to Use Index Ordered `(order_id, line_no)` |
| --- | --- |
| `order_id = 1001` | Usually favorable because it filters on the leading column |
| `order_id = 1001 AND line_no = 2` | Usually favorable because both components are given |
| `order_id = 1001 ORDER BY line_no` | Usually favorable for both filtering and ordering |
| `line_no = 1` | Lacks the `order_id` leading prefix; may scan or benefit from a dedicated index |
| `line_no BETWEEN 1 AND 5` | Depends on data/optimizer; do not assume efficient use of `(order_id, line_no)` |

Depending on the database and execution plan, the optimizer may still pick different index strategies. These are **general design principles**, not performance guarantees for every DB.

If the business frequently queries solely by `line_no`, consider adding:

~~~sql
CREATE INDEX idx_order_lines_line_no
    ON order_lines (line_no);
~~~

Before adding indexes, check row volume, data distribution, and query plans. In PostgreSQL:

~~~sql
EXPLAIN ANALYZE
SELECT *
FROM order_lines
WHERE order_id = 1001
ORDER BY line_no;
~~~

`EXPLAIN ANALYZE` actually executes the query to measure the plan, so use caution on production data or heavy queries. Partial-key queries can return large result sets; always consider row limits and pagination.

## 11. Result Cardinality, Ordering, and Empty Results

### 11.1. Why Use getResultList?

~~~java
List<OrderLine> result = em.createQuery(
    """
    SELECT l
    FROM OrderLine l
    WHERE l.id.orderId = :id
    """,
    OrderLine.class
).setParameter("id", 1001L)
 .getResultList();
~~~

Querying by `orderId` can return 0, 1, or many rows. `getResultList()` returns a list (which may be empty). `getSingleResult()` is meant for queries expected to yield exactly one row; it throws an exception if zero or multiple rows match.

### 11.2. Without ORDER BY, Order Is Not Guaranteed

A composite primary key does not automatically guarantee JPQL results arrive in ascending order. Even if the SQL planner happens to scan an index ordered `(order_id, line_no)`, applications must only rely on order when an explicit `ORDER BY` is specified.

For example, listing lines in one order:

~~~jpql
SELECT l
FROM OrderLine l
WHERE l.id.orderId = :orderId
ORDER BY l.id.lineNo ASC
~~~

When filtering by `lineNo` across multiple orders:

~~~jpql
SELECT l
FROM OrderLine l
WHERE l.id.lineNo = :lineNo
ORDER BY l.id.orderId ASC
~~~

### 11.3. Parameters Must Match Expected Types

`OrderLineId.orderId` is `Long` and `lineNo` is `Integer`. When binding:

~~~java
.setParameter("orderId", 1001L) // Long
.setParameter("lineNo", 2)      // Integer
~~~

Passing `"1001"` as a `String` instead of a numeric value can cause binding or conversion errors depending on the provider; never rely on implicit coercion. In HTTP APIs, parse and validate inputs into expected Java types **before** executing the query.

## 12. Authorization Rules When Filtering by Part of a Key

Filtering by a key component is merely a **data predicate**, not an authorization check. In multi-tenant systems, querying with an incomplete key can inadvertently return rows outside a user's permitted scope.

For example, an invoice table with a composite key:

~~~sql
CREATE TABLE tenant_invoices (
    tenant_id VARCHAR(40) NOT NULL,
    invoice_no VARCHAR(40) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    PRIMARY KEY (tenant_id, invoice_no)
);
~~~

Querying only `invoice_no` without filtering `tenant_id` can match duplicate invoice numbers across tenants:

~~~sql
-- Can return data from multiple tenants:
SELECT * FROM tenant_invoices
WHERE invoice_no = 'INV-001';

-- Tenant scope explicitly constrained:
SELECT * FROM tenant_invoices
WHERE tenant_id = :tenantId AND invoice_no = :invoiceNo;
~~~

At the JPA layer, for an entity using `@EmbeddedId InvoiceId(tenantId, invoiceNo)`, the matching query is:

~~~jpql
SELECT i
FROM TenantInvoice i
WHERE i.id.tenantId = :tenantId
  AND i.id.invoiceNo = :invoiceNo
~~~

Entity/ID names here illustrate path structure; define them to match your schema. `tenantId` must come from an **authenticated, authorized user context**, never blindly trusting a client-supplied parameter. Composite identifiers do not replace row-level security or service/database authorization.

## 13. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| JPQL reports "could not resolve property: orderId" | Entity uses `@EmbeddedId` yet query wrote `l.orderId` | Use `l.id.orderId` |
| JPQL reports attribute `id` not found | Entity uses `@IdClass`, which has no `id` field | Use `@Id` fields directly, e.g. `s.warehouseCode` |
| `find(...)` fails to return all lines sharing `orderId` | `find` always requires the complete primary key | Use JPQL/Criteria `WHERE l.id.orderId = ...` |
| `getSingleResult()` reports multiple results | A single key component is not unique | Use `getResultList()` or add predicates |
| JPQL uses `order_id` | Confused SQL column name with Java property name | Use `orderId` in path `l.id.orderId` |
| Spring Data reports property not found | Method name fails to express nested path | Use `findById_OrderId` or an explicit `@Query` |
| JPA does not recognize composite key | Key class missing `Serializable`/`equals/hashCode` or misconfigured mapping | Implement key class per JPA rules |
| Paginated results shuffle order across pages | Missing a deterministic `ORDER BY` | Sort by all key components or a unique sort tuple |
| Queries filtering by `lineNo` are slow | Index `(order_id, line_no)` does not optimize trailing-column filters | Check execution plan; consider a dedicated index per workload |
| Results include other orders or tenants | Query predicates omit access-scope boundaries | Enforce tenant/owner scope in queries and service layers |
| Mutating part of a managed entity's key fails | Modified primary key after persisting | Keep IDs immutable; use proper data workflows when identity must change |
| Query returns empty even though manual SQL sees rows | Wrong parameter type, column/schema mapping, or typoed ID | Verify Java paths, bound parameters, and schema alignment |

## 14. Practice Exercises

### Exercise 1. Writing JPQL for @EmbeddedId

Given an entity with `@EmbeddedId private OrderLineId id`, where `OrderLineId` holds `Long orderId` and `Integer lineNo`, retrieve all lines of order `500L`.

**Answer:**

~~~java
List<OrderLine> lines = em.createQuery(
    """
    SELECT l FROM OrderLine l
    WHERE l.id.orderId = :id
    ORDER BY l.id.lineNo
    """,
    OrderLine.class
).setParameter("id", 500L)
 .getResultList();
~~~

### Exercise 2. Choosing the Right Syntax for @IdClass

`InventoryStock` declares two `@Id` fields: `warehouseCode` and `sku`. Which JPQL query is correct?

~~~jpql
-- A
SELECT s FROM InventoryStock s WHERE s.id.warehouseCode = :warehouse

-- B
SELECT s FROM InventoryStock s WHERE s.warehouseCode = :warehouse
~~~

**Answer:** B. With this `@IdClass` design, the entity has no embedded `id` attribute. `warehouseCode` resides directly on the entity.

### Exercise 3. Using find When Only orderId Is Known?

You know `orderId = 1001L` but not `lineNo`. Should you call `em.find(OrderLine.class, new OrderLineId(1001L, null))`?

**Answer:** No. That is not a complete key; `find` does not support wildcard queries. Use JPQL or Criteria filtering on `l.id.orderId` to receive a list.

### Exercise 4. Sort Criteria for Pagination

An API needs to list order lines across **all orders**, paginated at 20 lines per page, with no filter criteria. If you sort only by `lineNo`, is the ordering deterministic?

**Answer:** No, because many orders share `lineNo = 1`. Sort by both `orderId` and `lineNo` (or a unique sort tuple) to eliminate non-deterministic ordering across tied sort values.

### Exercise 5. Composite Key with a Tenant Column

Invoice keys are `(tenantId, invoiceNo)`. A user types invoice number `INV-001`. Is querying solely by `invoiceNo` safe?

**Answer:** No, when data holds multiple tenants. You must add a tenant filter obtained from an authenticated session and enforce proper authorization checks. Uniqueness of the key pair does not make `invoiceNo` alone globally unique across the system.

### Exercise 6. Writing Criteria for the Second Component

With `@EmbeddedId OrderLineId`, write a predicate fetching lines where `lineNo >= 5`.

**Answer:**

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<OrderLine> cq = cb.createQuery(OrderLine.class);
Root<OrderLine> root = cq.from(OrderLine.class);

cq.select(root)
  .where(cb.ge(
      root.<OrderLineId>get("id").<Integer>get("lineNo"),
      5
  ));

List<OrderLine> result = em.createQuery(cq).getResultList();
~~~

### Exercise 7. Counting Lines of an Order

Write a JPQL query returning the line count for `orderId = 700L`.

**Answer:**

~~~java
Long count = em.createQuery(
    "SELECT COUNT(l) FROM OrderLine l WHERE l.id.orderId = :orderId",
    Long.class
).setParameter("orderId", 700L)
 .getSingleResult();
~~~

`getSingleResult()` is appropriate here because `COUNT` without `GROUP BY` always returns a single aggregate value, even when no rows match (returning 0).

## 15. Key Takeaways

- A **composite key** identifies an entity via a **combination of multiple components**; individual components alone are usually not unique.
- With **`@EmbeddedId`**, query partial keys using **nested paths** such as `l.id.orderId` and `l.id.lineNo`.
- With **`@IdClass`**, key components are **direct attributes** of the entity such as `s.warehouseCode` and `s.sku`.
- **`EntityManager.find` requires the complete key**. To filter by part of a key, use JPQL, the Criteria API, or repository queries.
- **JPQL uses Java property names**; `@Column(name = "...")` dictates the SQL column names the provider emits.
- **Partial-key queries can return multiple records**; pick the right result API, deterministic sorting, and pagination.
- **Column order in a composite index impacts performance**, especially for queries filtering solely on trailing components.
- **Never treat a key component as an authorization check**. In multi-tenant applications, constrain queries to the authenticated tenant/owner.

A brief summary to remember: **a composite key is a multi-field identifier; JPA lets you filter on each field like ordinary properties, while the exact path syntax depends on whether it is mapped with `@EmbeddedId` or `@IdClass`**.
