# Identifying N+1 from Object Graph Traversal Behavior in JPA

## 1. From one simple query to hundreds of queries invisible in the repository

When using JPA, Java code normally works with an **object graph** rather than tables and foreign keys. One entity references another entity via `@ManyToOne` or `@OneToOne`, or references a collection of entities via `@OneToMany` or `@ManyToMany`.

Example:

```text
PurchaseOrder
   |
   +-- customer ------------------> Customer
   |
   +-- lines ---------------------> List<OrderLine>
                                         |
                                         +-- product --> Product
```

A very concise query:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o ORDER BY o.id",
    PurchaseOrder.class
).getResultList();
```

Yet behind the repository, the service builds the response like this:

```java
for (PurchaseOrder order : orders) {
    System.out.println("Order: " + order.getId());

    for (OrderLine line : order.getLines()) {
        System.out.println(
            line.getProduct().getName()
        );
    }
}
```

If `lines` and `product` are loaded lazily, each traversal across an uninitialized edge of the graph can lead to an extra SQL query.

With 100 orders, the repository may execute only **1 SELECT** to fetch the orders, yet the loop can cause the system to execute hundreds of other SELECTs. This phenomenon is commonly known as the **N+1 query problem**.

Core point of this lesson:

> **N+1 does not live inside the initial JPQL statement alone. It emerges from the interaction between the fetch plan, the state of already-loaded objects, and the paths code actually traverses on the object graph.**

To identify N+1 effectively, you need to know **at which line of code** a LAZY attribute is read, **in which loop** it is read, **which SQL statements** fire per entity, and **how many identities/collections are actually unloaded**.

---

## 2. The N+1 concept: one query for N roots, many queries for related data

A common pattern:

```text
Repository:
    SELECT PurchaseOrders                   -> 1 query

Service:
    for (each PurchaseOrder):
        order.getLines()                    -> ~N queries

Total: 1 + N
```

With N = 5:

```sql
-- Q1: root query
SELECT id, status, customer_id, ordered_at
FROM purchase_orders
ORDER BY id;

-- Q2: accessing order 101.lines
SELECT * FROM order_lines WHERE order_id = 101;

-- Q3: accessing order 102.lines
SELECT * FROM order_lines WHERE order_id = 102;

-- Q4: accessing order 103.lines
SELECT * FROM order_lines WHERE order_id = 103;

-- Q5: accessing order 104.lines
SELECT * FROM order_lines WHERE order_id = 104;

-- Q6: accessing order 105.lines
SELECT * FROM order_lines WHERE order_id = 105;
```

Total **6 SELECTs = 1 + 5**.

N+1 does not mean "the first query always immediately precedes the remaining N queries." In practice, they can be separated by many method calls, mappers, templates, serializers, or business logic.

### 2.1. Quantitative indicators

If the number of root entities grows, the number of SQL statements issued for an endpoint also grows roughly linearly with the root count:

| Number of orders N | Root queries | Secondary SELECTs (illustrative) | Total |
|---:|---:|---:|---:|
| 1 | 1 | 1 | 2 |
| 5 | 1 | 5 | 6 |
| 20 | 1 | 20 | 21 |
| 100 | 1 | 100 | 101 |
| 500 | 1 | 500 | 501 |

Table assumptions: each order has an unloaded LAZY collection; the provider runs a separate SELECT per collection, with no batching, no cache hits, and no other fetch plan. **This is an illustrative scenario, not an SQL count JPA must produce.**

### 2.2. Indicators in code

The most suspicious form:

```java
List<Parent> parents = repository.findParents();

for (Parent parent : parents) {
    parent.getChildren().size();
}
```

Yet N+1 can also hide inside:

```java
return parents.stream()
    .map(mapper::toDto)
    .toList();
```

if `mapper.toDto` reads `parent.getChildren()` or `parent.getCustomer().getName()`.

### 2.3. Many SQL statements do not automatically mean N+1

An application might intentionally run 5 queries:

- One query for orders.
- One query for totals.
- One query for payment ratios.
- One query for configuration.
- One query for access permissions.

This is **not automatically** N+1. N+1 requires a characteristic causal pattern: **a set of root objects is loaded, and then repeated operations across the roots/related objects trigger additional similar SELECTs, typically differing only in bind parameters (ID/FK)**.

To diagnose it, connect **SQL patterns** with **object graph traversal paths**.

---

## 3. N+1 is an object-graph issue, not just a `LAZY` issue

JPA supports these fetch types:

- `FetchType.LAZY`: permits deferring association/attribute loading until needed, depending on mapping/provider.
- `FetchType.EAGER`: requires data to be available per eager fetch semantics, **without guaranteeing** a single SQL JOIN.

Common defaults:

| Mapping kind | Default fetch value |
|---|---|
| `@ManyToOne` | `EAGER` |
| `@OneToOne` | `EAGER` |
| `@OneToMany` | `LAZY` |
| `@ManyToMany` | `LAZY` |
| `@ElementCollection` | `LAZY` |
| `@Basic` | `EAGER` |

**LAZY does not mean guaranteed to cause N+1**, because associations can be prefetched by queries or loaded via batching/caching.

**EAGER does not mean immune to N+1**, because the provider can load EAGER associations using secondary SELECTs.

### 3.1. Two factors creating N+1

```text
     Fetch plan does not combine/optimize needed relationships
                           +
       Code accesses relationships across many root objects
                           |
                           v
                   N+1 query pattern
```

A query fetching 100 orders and reading only `order.getId()` does not necessarily cause N+1 on `lines`. Only when code starts needing `lines` data that the provider has not loaded can extra SQL appear.

### 3.2. Access timing is part of the diagnosis

```text
T0  Repository returns 100 PurchaseOrders
T1  Service loops over 100 orders and calls getLines()
T2  Mapper loops over lines and calls getProduct()
T3  JSON serializer reads customer.fullName
```

Each milestone can raise the SQL count. Looking only at the query at T0 may leave you unaware of why the endpoint is slow.

---

## 4. Running data model throughout the lesson

To observe access paths accurately, we use an e-commerce model:

```text
customers
  id
  full_name

purchase_orders
  id
  customer_id  -> customers.id
  order_code
  status

order_lines
  id
  order_id     -> purchase_orders.id
  product_id   -> products.id
  quantity

products
  id
  name
  unit_price
```

An order belongs to one customer, each order has many order lines, and each line references one product.

### 4.1. Illustrative DDL

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    unit_price DECIMAL(15, 2) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_code VARCHAR(40) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_lines_order
        FOREIGN KEY (order_id)
        REFERENCES purchase_orders(id),
    CONSTRAINT fk_lines_product
        FOREIGN KEY (product_id)
        REFERENCES products(id)
);

CREATE INDEX ix_lines_order ON order_lines(order_id);
CREATE INDEX ix_lines_product ON order_lines(product_id);
CREATE INDEX ix_orders_customer ON purchase_orders(customer_id);
```

`GENERATED BY DEFAULT AS IDENTITY` is an example syntax; real production migrations must fit the SQL dialect.

### 4.2. Sample data

**Customers**

| ID | Name |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |

**Products**

| ID | Product |
|---:|---|
| 10 | Keyboard |
| 20 | Mouse |
| 30 | Monitor |

**Orders**

| ID | Code | Customer | Status |
|---:|---|---:|---|
| 101 | SO-101 | 1 | NEW |
| 102 | SO-102 | 1 | PAID |
| 103 | SO-103 | 2 | NEW |
| 104 | SO-104 | 3 | PAID |
| 105 | SO-105 | 3 | NEW |

**Order lines**

| Line ID | Order ID | Product ID | Quantity |
|---:|---:|---:|---:|
| 1001 | 101 | 10 | 1 |
| 1002 | 101 | 20 | 2 |
| 1003 | 102 | 20 | 1 |
| 1004 | 104 | 30 | 1 |
| 1005 | 105 | 10 | 1 |

Order#103 has **no order lines**. Two orders share Customer#1 or Customer#3; multiple lines share Product#10 or Product#20.

This helps distinguish:

- Queries per **collection parent**.
- Queries per **distinct to-one target identity**.
- The effect of the first-level cache when related entities are reused.

---

## 5. Entities and fetch settings used to reproduce N+1

### 5.1. `Customer`

```java
package com.example.nplusone;

import jakarta.persistence.*;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    protected Customer() {}

    public Customer(String fullName) {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Empty name");
        }
        this.fullName = fullName;
    }

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
}
```

### 5.2. `Product`

```java
package com.example.nplusone;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 160)
    private String name;

    @Column(name = "unit_price", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal unitPrice;

    protected Product() {}

    public Product(String name, BigDecimal unitPrice) {
        this.name = Objects.requireNonNull(name);
        this.unitPrice = Objects.requireNonNull(unitPrice);
        if (name.isBlank() || unitPrice.signum() < 0) {
            throw new IllegalArgumentException("Invalid product");
        }
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getUnitPrice() { return unitPrice; }
}
```

### 5.3. `PurchaseOrder`

```java
package com.example.nplusone;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false,
            unique = true, length = 40)
    private String code;

    @Column(name = "status", nullable = false, length = 20)
    private String status;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.PERSIST,
        fetch = FetchType.LAZY
    )
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(
            String code,
            String status,
            Customer customer
    ) {
        this.code = Objects.requireNonNull(code);
        this.status = Objects.requireNonNull(status);
        this.customer = Objects.requireNonNull(customer);
    }

    public void addLine(Product product, int quantity) {
        lines.add(new OrderLine(this, product, quantity));
    }

    public Long getId() { return id; }
    public String getCode() { return code; }
    public String getStatus() { return status; }
    public Customer getCustomer() { return customer; }

    public List<OrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }
}
```

### 5.4. `OrderLine`

```java
package com.example.nplusone;

import jakarta.persistence.*;
import java.util.Objects;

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

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    OrderLine(
            PurchaseOrder order,
            Product product,
            int quantity
    ) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be > 0");
        }
        this.order = Objects.requireNonNull(order);
        this.product = Objects.requireNonNull(product);
        this.quantity = quantity;
    }

    public Long getId() { return id; }
    public Product getProduct() { return product; }
    public int getQuantity() { return quantity; }
}
```

### 5.5. Why set `@ManyToOne` to `LAZY`?

`@ManyToOne` defaults to `EAGER` in JPA. In the example, we explicitly set `LAZY` to illustrate when code actually needs customer and product.

However, `LAZY` is a hint and can depend on proxies/bytecode enhancement/provider. **Do not treat the SQL traces in this lesson as a mandatory SQL sequence across every provider.** The goal is to recognize the pattern and verify on your actual stack.

### 5.6. Why doesn't a collection automatically contain Product?

`PurchaseOrder.lines` only says "I need the OrderLine objects." Each `OrderLine.product` is another edge in the graph.

```text
Order#101                       Product#10
   |                                ^
   +-- Line#1001 -------------------+
   |
   +-- Line#1002 ----------------------> Product#20
```

Even when `lines` are loaded, Products may still be unloaded. This is the cause of **multi-level N+1**.

---

## 6. Identifying Type A N+1: one-to-many collection

Query:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    ORDER BY o.id
    """,
    PurchaseOrder.class
).getResultList();
```

Following code:

```java
for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCode() + ": " + order.getLines().size()
    );
}
```

When collections have not been loaded, the provider may execute:

```sql
-- At getResultList():
SELECT id, order_code, status, customer_id
FROM purchase_orders
ORDER BY id;

-- While iterating the loop:
SELECT ... FROM order_lines WHERE order_id = 101;
SELECT ... FROM order_lines WHERE order_id = 102;
SELECT ... FROM order_lines WHERE order_id = 103;
SELECT ... FROM order_lines WHERE order_id = 104;
SELECT ... FROM order_lines WHERE order_id = 105;
```

Even though Order#103 has **no lines**, the provider may still need to query to learn the collection is empty if that fact is not yet known.

### 6.1. First access vs. subsequent access

```java
int first = order.getLines().size();
int second = order.getLines().size();
```

If the first call initialized the collection, the second call usually uses the data in the managed collection without issuing another SELECT.

However, some providers have an **extra-lazy** extension allowing `size()` to run `COUNT(*)` without initializing the entire collection. Do not make an absolute assertion that **"calling size once means all lines are loaded."**

### 6.2. Iterating elements is usually clearer than just asking size

```java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        System.out.println(line.getQuantity());
    }
}
```

This snippet genuinely needs the OrderLine elements, so on an unloaded collection it normally triggers the provider to load collection data unless already fetched or cached.

### 6.3. Signs in the SQL log

```text
select ... from purchase_orders ...          -- 1 time
select ... from order_lines where order_id=? -- many times
select ... from order_lines where order_id=?
select ... from order_lines where order_id=?
...
```

Repeated queries have the **same SQL structure** with **different `order_id` bind parameters**.

If the log prints only `?` without bind values, use safe and measured logging in dev/test to see the differing IDs. Do not enable unbounded logging containing sensitive info in production.

---

## 7. Identifying Type B N+1: many-to-one / per Customer

One root SELECT:

```java
List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();
```

Loop:

```java
for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getFullName()
    );
}
```

If the `customer` association is LAZY and not yet in the persistence context, accessing `getFullName()` can trigger a SELECT for Customer.

### 7.1. 5 orders yet only 3 distinct customers

Sample data:

```text
Order#101 -> Customer#1
Order#102 -> Customer#1
Order#103 -> Customer#2
Order#104 -> Customer#3
Order#105 -> Customer#3
```

Possible SQL:

```sql
SELECT ... FROM purchase_orders;

SELECT ... FROM customers WHERE id = 1;
SELECT ... FROM customers WHERE id = 2;
SELECT ... FROM customers WHERE id = 3;
```

Within the same persistence context, Customer#1 and Customer#3 can be reused across multiple orders.

**Total in this example is 1 + 3**, not 1 + 5.

Hence a more accurate operational definition:

> With LAZY to-one, the number of secondary SELECTs typically tracks the number of **unloaded distinct related entity identities**, not necessarily the number of root objects.

### 7.2. N+1 can also happen with `EAGER`

If changed to:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Customer customer;
```

the provider must satisfy eager-load semantics, yet may use:

```sql
SELECT ... FROM purchase_orders;
SELECT ... FROM customers WHERE id = 1;
SELECT ... FROM customers WHERE id = 2;
SELECT ... FROM customers WHERE id = 3;
```

right when the root query executes, rather than waiting for the getter.

**Switching LAZY to EAGER does not guarantee eliminating N+1**; it may only shift query timing to root fetch time.

### 7.3. Observing log timing matters

If secondary SELECTs occur before the repository returns, the cause may be EAGER fetching via secondary selects.

If they occur when the mapper calls `getCustomer().getFullName()`, the cause may be LAZY to-one.

Same pattern ("many SELECTs on customers by ID"), yet the location and fix can differ.

---

## 8. Identifying Type C N+1: two- or three-level graph traversal

Consider:

```java
List<PurchaseOrder> orders = repository.findRecentOrders();

for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        System.out.println(line.getProduct().getName());
    }
}
```

There are three levels:

```text
Root query: PurchaseOrder                       1
    |
    +-- each PurchaseOrder.lines                +N_order
           |
           +-- each OrderLine.product           +N_unloaded_product
```

Total queries may approach:

\[
Q \approx 1 + N_{\text{orders}} + N_{\text{unloaded products}}
\]

If `order.getCustomer().getFullName()` is also accessed:

\[
Q \approx 1 + N_{\text{orders}} +
N_{\text{unloaded products}} +
N_{\text{unloaded customers}}
\]

This is a conceptual model. These numbers can be lower thanks to caching, batch fetching, or fetch plans, or higher due to EAGER associations/other queries.

### 8.1. With sample data

We have:

- 5 PurchaseOrders.
- 5 OrderLines across 4 orders, one empty order.
- 3 distinct Products.
- 3 distinct Customers.

An illustrative trace **without batch fetching**, cold persistence context, all relationships LAZY:

```text
Q1:  SELECT purchase_orders
Q2:  SELECT order_lines WHERE order_id = 101
Q3:  SELECT product WHERE id = 10
Q4:  SELECT product WHERE id = 20
Q5:  SELECT order_lines WHERE order_id = 102
     Product#20 already managed -> no new Q needed
Q6:  SELECT order_lines WHERE order_id = 103
Q7:  SELECT order_lines WHERE order_id = 104
Q8:  SELECT product WHERE id = 30
Q9:  SELECT order_lines WHERE order_id = 105
     Product#10 already managed -> no new Q needed
```

In this trace there are **9 SELECTs = 1 root + 5 collections + 3 distinct products**.

If code also reads customers, up to 3 more SELECTs can be added, totaling **12 SELECTs**.

### 8.2. Why not "one extra query per line" in every case?

Because 5 lines reference only 3 products; within the same persistence context already-loaded products can be reused.

If real data has 10,000 lines, each using a different product, secondary SQL counts can be huge. If 10,000 lines share 5 products with good caching, product query counts can be much lower.

**N+1 is a risk that scales with the number of distinct lazy-loading units**, not necessarily the number of getter invocations.

### 8.3. Nested N+1 can be more severe than single-level N+1

If multi-level collections are all LAZY, query counts can grow with:

- Number of orders needing to load lines.
- Number of lines needing to load discounts/taxes.
- Number of related products/customers needing to load.

In real applications, this can be **1 + N + M** or deeper; do not force every case into literally the number "N+1".

---

## 9. Identifying hidden N+1 in MapStruct, ModelMapper, or manual mappers

Many services have innocent-looking code:

```java
List<PurchaseOrder> entities =
    orderRepository.findRecentOrders();

return entities.stream()
    .map(orderMapper::toDto)
    .toList();
```

Mapper:

```java
public OrderDto toDto(PurchaseOrder order) {
    return new OrderDto(
        order.getId(),
        order.getCode(),
        order.getCustomer().getFullName(),
        order.getLines().stream()
            .map(line -> new LineDto(
                line.getProduct().getName(),
                line.getQuantity()
            ))
            .toList()
    );
}
```

`stream().map(...)` does not execute SQL itself because of the Java Stream API. **The getters invoked by the mapper** can make the provider fetch associations.

### 9.1. Actual access path

```text
OrderService.listOrders
    |
    +-- repository.findRecentOrders
    |      |
    |      +-- SELECT orders (Q1)
    |
    +-- mapper.toDto(order #101)
    |      +-- getCustomer().getFullName()  -> SELECT Customer#1?
    |      +-- getLines()                   -> SELECT Lines#101?
    |             +-- getProduct().getName()-> SELECT Product#10?
    |
    +-- mapper.toDto(order #102)
           +-- getCustomer().getFullName()  -> cache?
           +-- getLines()                   -> SELECT Lines#102?
                  +-- getProduct().getName()-> cache?
```

The **question marks** remind us that actual behavior still depends on loaded state/cache/provider.

### 9.2. Compile-time MapStruct does not make queries "free"

MapStruct generates Java code that calls getters. Mapping has type safety and compile-time generated code, yet does not inform JPA to batch/fetch those associations.

Similarly, reflection-based mappers like ModelMapper can traverse nested paths without developers immediately noticing.

### 9.3. How to detect

When seeing SQL counts rise in an API:

1. Locate the query fetching root entities.
2. Locate the mapper invoked for each entity.
3. List all property paths the mapper reads.
4. Match those paths against fetch mappings.
5. Observe SQL emitted right while the mapper runs.
6. Design appropriate queries/DTOs.

Do not fix only the root query without understanding what the mapper actually needs.

---

## 10. N+1 from JSON serialization, GraphQL resolvers, and view rendering

A controller returning JPA entities directly:

```java
@GetMapping("/orders")
public List<PurchaseOrder> list() {
    return service.findOrders();
}
```

The JSON serializer may access getters:

```text
getId()
getCode()
getStatus()
getCustomer()
  getFullName()
getLines()
  for each line:
    getProduct()
      getName()
```

If the persistence context remains open (e.g., via Open Session in View), the serializer can trigger bursts of SQL in the web layer.

If the context has closed, the serializer can fail on uninitialized associations; with Hibernate, the common error is `LazyInitializationException`.

### 10.1. Enabling OSIV does not cure N+1

OSIV (*Open Session/EntityManager in View*) allows the context to survive through part of the response rendering cycle.

It may make lazy initialization errors rarer, yet if the serializer still traverses 100 unloaded associations, **those secondary SELECTs still run**.

Worse, the SQL now sits outside the desired service transaction boundary, making performance and data-read timing hard to predict.

### 10.2. GraphQL easily hits similar cases

A GraphQL query:

```graphql
{
  orders {
    id
    customer {
      fullName
    }
    lines {
      product {
        name
      }
    }
  }
}
```

Resolvers can be invoked per order and per line. If each resolver performs an individual repository lookup or lazy-loads a relation, the N+1 pattern can appear even without using `@OneToMany` directly.

GraphQL DataLoader/batching can solve it at the resolver layer; JPA fetch joins/entity graphs/DTOs can solve it at the persistence layer. Inspect the exact access path rather than assuming one tool fixes every layer.

### 10.3. Template engines can also trigger queries

Example HTML view:

```text
for order in orders:
    order.customer.fullName
    order.lines.size
```

If view access traverses getters of managed JPA objects, it can also generate secondary queries.

**N+1 is a problem wherever graphs are read**, not exclusive to Java controllers or Hibernate.

---

## 11. Logging, `toString`, `equals`, and debuggers can accidentally cause N+1

### 11.1. Logging whole entities

```java
for (PurchaseOrder order : orders) {
    log.debug("Order: {}", order);
}
```

If `toString` is implemented across the whole graph:

```java
@Override
public String toString() {
    return "Order[" + code + ", customer="
        + customer.getFullName()
        + ", lines=" + lines + "]";
}
```

then debug logging alone can read `customer` and `lines`.

Safer:

```java
log.debug(
    "Order id={}, code={}, status={}",
    order.getId(),
    order.getCode(),
    order.getStatus()
);
```

### 11.2. Lombok `@Data` and relation fields

Lombok `@Data` can generate `toString`, `equals`, and `hashCode` based on fields depending on config/defaults. For entities with bidirectional relationships, this can:

- Traverse LAZY associations.
- Cause N+1 when logging/comparing collections.
- Create infinite recursion (`order.lines -> line.order -> order.lines`).
- Make equality depend on mutable state.

For JPA entities, design `toString`/`equals`/`hashCode` intentionally, normally avoiding recursing into associations.

### 11.3. Debugger watch/evaluate

IDE debuggers may call getters/`toString` when displaying objects, depending on settings. With auto-evaluation enabled, inspecting an object can sometimes emit SQL.

Do not conclude a line of code actively triggers SQL from a single step-debug session showing extra SELECTs. Re-run without auto-evaluation or use query counts in integration tests.

---

## 12. `@PostLoad` and entity listeners: hidden work on entity load

JPA has a lifecycle callback:

```java
@PostLoad
private void afterLoad() {
    // Light processing after entity is loaded.
}
```

If the callback accesses an association:

```java
@PostLoad
private void afterLoad() {
    int count = lines.size(); // May trigger loading the collection.
}
```

then a query loading hundreds of orders can trigger extra lazy reads right during loading. N+1 can appear **before the service even receives the result**.

### 12.1. Distinguish the causes

- N+1 from **EAGER secondary selects**.
- N+1 from **`@PostLoad` / listener code**.
- N+1 from **mappers/services**.
- N+1 from **serializers/rendering**.

All four can produce similar SQL patterns. The right fix depends on the access source.

### 12.2. Callbacks are not fetch-plan configuration tools

`@PostLoad` does not mean all nested relationships are loaded. Do not abuse callbacks to traverse graphs or issue network requests. If related data is needed for a use case, declare it in a query/graph or projection.

---

## 13. A practical workflow to diagnose N+1

You can investigate in **six steps**.

### Step 1 — Identify the slow use case

Example:

```text
GET /api/orders?status=NEW&page=0
```

First determine how many total DB statements the whole request executed, not just the repository method.

### Step 2 — Isolate the root query

Find the SQL statement fetching the orders list:

```sql
SELECT ... FROM purchase_orders
WHERE status = 'NEW'
ORDER BY id
LIMIT ...
```

Record: number of root rows, number of root entities actually received, and query duration.

### Step 3 — Group SQL statements with the same structure

Example:

```text
SELECT ... FROM order_lines WHERE order_id = ?    x 50
SELECT ... FROM products WHERE id = ?             x 37
SELECT ... FROM customers WHERE id = ?            x 22
```

Group by **normalized SQL shape** and bind parameters.

### Step 4 — Map back to association mappings

`order_lines WHERE order_id=?` → `PurchaseOrder.lines`.

`products WHERE id=?` → `OrderLine.product`.

`customers WHERE id=?` → `PurchaseOrder.customer`.

This connects SQL tables/FKs back to graph paths.

### Step 5 — Find where the path is accessed

```text
OrderController
  -> OrderService.list
     -> repository.findAll
     -> mapper.toDto
        -> order.getLines()
        -> line.getProduct().getName()
```

The line of code reading the association is where the fetch plan needs inspection.

### Step 6 — Confirm with an isolated experiment

- Use a fixture with many roots.
- Create a fresh persistence context.
- Control second-level/query caches.
- Enable SQL logging/query counter.
- Run a baseline.
- Remove one access path or add an intentional fetch path.
- Observe whether the corresponding secondary SQL drops.

This builds **causal evidence** instead of merely guessing from annotation names.

---

## 14. Reading SQL logs properly: signs and "false positives"

### 14.1. Strong signs of N+1

```text
12:00:00.101 SELECT ... FROM purchase_orders ...
12:00:00.130 SELECT ... FROM order_lines WHERE order_id=?
12:00:00.132 SELECT ... FROM order_lines WHERE order_id=?
12:00:00.134 SELECT ... FROM order_lines WHERE order_id=?
...
```

There is a root query followed by a series of secondary SQL statements with the same structure by related ID.

### 14.2. Do not look only at the number of `?` placeholders

If the provider batches collection reads:

```sql
SELECT ...
FROM order_lines
WHERE order_id IN (?, ?, ?, ?, ?)
```

that can be **one batch SQL** for five parents, not five separate SELECTs.

One `IN` query with multiple parameters differs from five sequential SQL statements.

### 14.3. N+1 can still occur with fast queries

Each secondary SELECT takes only 1–2 ms, yet 500 queries can delay a request significantly due to:

- Network round-trips.
- Connection/pool scheduling.
- JDBC statement overhead.
- Database CPU and lock contention.
- Increased serialization/transaction duration.

Do not ignore N+1 merely because each SELECT's query plan uses an index and runs quickly.

### 14.4. Yet a high SELECT count is not necessarily the main culprit

A single query returning 2 million rows can be worse than 100 small SELECTs. N+1 is an issue that must be evaluated across total queries, rows/bytes, memory, and latency.

### 14.5. Repeated queries can be intentional

If a service calls an audit API/database 50 times for 50 distinct inputs, that may be a different suboptimal design, not necessarily **JPA graph traversal N+1**. This lesson focuses on secondary selects arising from **unloaded related data in an object graph**.

---

## 15. Distinguishing N+1 from intentional fetching, collection initialization, and query cache

To avoid applying the wrong fix:

| Phenomenon | Is it N+1? | Question to ask |
|---|---|---|
| One SELECT orders, then SELECT lines per order in a loop | Very likely. | Can we batch/fetch/project? |
| One SELECT orders, then one SELECT fetching lines for all order IDs | Not the classic 1+N pattern. | Does this query load the right amount of data? |
| One SELECT orders JOIN FETCH lines returning many rows | Not N+1 on lines; possible row explosion. | Are there too many rows/duplicate roots? |
| One root SELECT, several SELECT customers due to EAGER secondary fetch | Possible N+1 variant. | Do SELECTs scale with distinct customers? |
| Cache hit yields 0 extra SELECTs yet initializes the graph | No observed DB N+1 in that run. | Does a cold cache behave differently? |
| One separate COUNT query to compute order-line counts for the whole page | No. | Does the query aggregate accurately? |
| Calling `getLines().size()` on each order, provider runs COUNT per collection | Possibly still N+1. | Are there N COUNT queries by `order_id`? |
| Batch job intentionally processing each ID with different SQL | May be a different per-item query anti-pattern. | Is it tied to lazy graph access? |
| Fetch graph runs multiple secondary SELECTs yet batched | Needs measurement. | Does it scale nearly linearly with roots? |

---

## 16. Measurement method 1: SQL logging and bind parameters

In development/test, enable the provider's SQL logging.

With Hibernate, depending on version, you can configure:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
hibernate.highlight_sql=false
```

When using a logging framework, it is usually better to configure Hibernate's SQL logger categories rather than just `show_sql`. For example, with Hibernate 6 you can set:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Logger/setting names are **provider/version-specific**, not standard JPA configuration. With Hibernate 5, the bind-parameter category typically differs.

### 16.1. Do not log bind values carelessly in production

Bind parameters can contain PII/secrets. Enable TRACE bind logging intentionally in local/test or controlled environments; avoid accidentally writing sensitive info to logs.

### 16.2. Mark T0/T1/T2 milestones

```java
log.info("T0 before repository query");

List<PurchaseOrder> orders =
    repository.findRecentOrders();

log.info("T1 after repository query");

for (PurchaseOrder order : orders) {
    log.info("T2 before access lines of {}", order.getId());
    int size = order.getLines().size();
    log.info("T3 after access lines: {}", size);
}
```

Compare SQL order in the log with T0/T1/T2/T3 to see whether queries run during root fetch or when the caller uses the association.

Note that logging entire entities/collections itself can trigger lazy loading; log only IDs/basic fields to avoid altering the behavior being measured.

---

## 17. Measurement method 2: Hibernate Statistics

If the project uses Hibernate, enable statistics:

```properties
hibernate.generate_statistics=true
```

Then:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    emf.unwrap(SessionFactory.class);

Statistics statistics =
    sessionFactory.getStatistics();

statistics.clear();

long before = statistics.getPrepareStatementCount();

List<PurchaseOrder> orders = em.createQuery(
    "SELECT o FROM PurchaseOrder o",
    PurchaseOrder.class
).getResultList();

long afterRoot = statistics.getPrepareStatementCount();

for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        line.getQuantity();
    }
}

long afterGraph = statistics.getPrepareStatementCount();

System.out.println(
    "root statements = " + (afterRoot - before)
);

System.out.println(
    "graph access statements = " + (afterGraph - afterRoot)
);
```

If the root query uses one statement and graph access uses roughly N statements, that is evidence of N+1 collection loads.

### 17.1. Why not claim the count is always exact?

- Statistics are usually scoped to `SessionFactory` and can be affected by concurrent tests/requests.
- JDBC batching, L2 cache, EAGER secondary selects, and fetch graphs change the numbers.
- `getPrepareStatementCount()` counts prepared statements, not "domain entities loaded."
- The provider may issue extra queries for ID generation/flush if the test is not isolated.

Separate fixture setup from measurement and measure in stable scenarios.

### 17.2. The API above is not part of Jakarta Persistence

`SessionFactory` and `Statistics` are **Hibernate extensions**. If portability between Hibernate and EclipseLink is needed, use SQL logging/JDBC instrumentation or project metrics abstractions.

---

## 18. Measurement method 3: JDBC instrumentation and query fingerprints

An approach not tied to Hibernate is placing instrumentation at the DataSource/JDBC layer to count SQL executions.

A query-metrics summary might record:

```text
Request: GET /orders
Total SELECTs: 86

Fingerprint                                     Count
---------------------------------------------------
SELECT ... FROM purchase_orders ...              1
SELECT ... FROM order_lines WHERE order_id=?     50
SELECT ... FROM customers WHERE id=?             20
SELECT ... FROM products WHERE id=?              15
```

From this table you can deduce to investigate:

- `PurchaseOrder.lines`.
- `PurchaseOrder.customer`.
- `OrderLine.product`.

### 18.1. Do not rely on unnormalized verbatim SQL strings

SQL with different whitespace/aliases can represent the same query shape. Instrumentation should normalize or fingerprint SQL before grouping, as appropriate.

### 18.2. Spans/call stacks connect SQL back to code

If tracing links DB spans with request/service calls, a trace like this is very helpful:

```text
HTTP GET /orders
  OrderService.list()
    Repository.findAll() -> Q1
    OrderMapper.toDto()
      PurchaseOrder.getLines() -> Q2..Q51
      Product.getName()        -> Q52..Q86
```

In production, pick safe sampling rates and log fields; measure at least in staging/test with data large enough to surface the issue.

---

## 19. Observing loaded state: `PersistenceUnitUtil.isLoaded`

JPA provides a standard API:

```java
import jakarta.persistence.PersistenceUnitUtil;

PersistenceUnitUtil util =
    em.getEntityManagerFactory()
      .getPersistenceUnitUtil();

PurchaseOrder order = em.find(PurchaseOrder.class, orderId);

boolean linesLoaded =
    util.isLoaded(order, "lines");

boolean customerLoaded =
    util.isLoaded(order, "customer");
```

It reports whether the provider considers the association loaded. This is a clue helping explain SQL emitted when callers access it.

### 19.1. Observing before/after using a collection

```java
PurchaseOrder order = em.find(
    PurchaseOrder.class, orderId
);

boolean before = util.isLoaded(order, "lines");

for (OrderLine line : order.getLines()) {
    System.out.println(line.getQuantity());
}

boolean after = util.isLoaded(order, "lines");

System.out.println("Before: " + before);
System.out.println("After: " + after);
```

If the provider performs actual LAZY collection loading, you may see `before = false` and `after = true`.

### 19.2. A loaded check is not an SQL measurement

`isLoaded` does not say whether data came from SQL or cache. Nor does it assert that nested `line.product` is loaded when `order.lines` is loaded.

Do not write a portable assertion:

```java
assertFalse(util.isLoaded(order, "lines"));
```

for all LAZY mappings/providers before access, because LAZY can validly be loaded early.

### 19.3. Distinguishing root and nested associations

```text
isLoaded(order, "lines") == true
```

does not imply:

```text
isLoaded(line, "product") == true
```

If the response needs nested paths, inspect each association level or design an appropriate query graph.

---

## 20. Reproducing N+1 in a reliable integration test

A unit test mocking a repository can verify DTO mapping, yet **cannot prove how many SQL queries Hibernate/EclipseLink emits**.

An integration test should have:

1. A real JPA provider.
2. A compatible database (preferring the same kind as production for critical tests).
3. A fixture with sufficiently many root entities and children.
4. A fresh persistence context per measurement.
5. A query counter/SQL logging.
6. No setup inserts/flushes polluting the SELECT count under test.
7. Controlled cache policy.
8. Query measurements both before and after graph traversal.

### 20.1. Pseudocode integrating Hibernate Statistics

```java
@Test
void accessingLazyLinesShowsSecondaryQueries() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        SessionFactory sf =
            emf.unwrap(SessionFactory.class);

        Statistics stats = sf.getStatistics();
        stats.clear();

        List<PurchaseOrder> orders = em.createQuery(
            """
            SELECT o FROM PurchaseOrder o
            WHERE o.status = :status
            ORDER BY o.id
            """,
            PurchaseOrder.class
        )
        .setParameter("status", "NEW")
        .getResultList();

        long afterRoot = stats.getPrepareStatementCount();

        for (PurchaseOrder order : orders) {
            for (OrderLine line : order.getLines()) {
                line.getQuantity();
            }
        }

        long afterTraversal =
            stats.getPrepareStatementCount();

        assertTrue(afterRoot >= 1);
        assertTrue(afterTraversal >= afterRoot);

        tx.rollback();
    } finally {
        if (tx.isActive()) tx.rollback();
        em.close();
    }
}
```

Appropriate JUnit 5/JPA/Hibernate imports must be added to the test class. `emf` is a configured `EntityManagerFactory` and fixtures are seeded before statistics begin.

**Why doesn't the test above assert N+1 with a hard number?** Because N+1 is something to observe and the provider is allowed to use batching/caching/early fetching. To write a specific performance regression test, pin the stack/config, disable or fix caching, and set a **query budget** matching the chosen design.

### 20.2. Testing the improvement after fixing

If the detail repository uses a fetch join:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    WHERE o.status = :status
    """,
    PurchaseOrder.class
)
.setParameter("status", "NEW")
.getResultList();
```

When iterating `lines` in the same context, there should no longer be a separate collection SELECT per order like in the baseline.

A test on a specific provider can assert that query counts when traversing `lines` after a fetch join **do not grow linearly with N**.

### 20.3. Running with varying root counts

Try N = 1, 10, 50, 100. If increasing N by 10x increases SQL count by nearly 10x even though the use case is just a list page, that is a strong signal.

With a proper fix, the SQL count can remain nearly constant or grow with the number of **batches** rather than per parent.

### 20.4. Do not let the second-level cache invalidate test conclusions

If the cache is warm from seeding/setup, tests may show no N+1 even when a production cold cache has problems.

You can:

- Use a dedicated DB/test schema.
- Use a fresh persistence context.
- Actively control the L2 cache in the test environment.
- Intentionally evict caches when measuring cold-load scenarios.
- Distinguish query counts from entity/collection cache hits.

Do not turn off caching in production just to make N+1 testing easier.

---

## 21. Fix 1: `JOIN FETCH` for to-one relationships

If the order-list API always needs customer names:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    JOIN FETCH o.customer
    ORDER BY o.id
    """,
    PurchaseOrder.class
).getResultList();
```

With a mandatory `customer` relationship, INNER JOIN FETCH is appropriate. If the association is optional and orders lacking a customer must still be kept, use `LEFT JOIN FETCH`.

### 21.1. Why does this avoid N+1?

The query asks the provider to fetch `customer` alongside root results, so afterward:

```java
for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getFullName()
    );
}
```

no longer needs a separate lazy SELECT loop for every unloaded Customer per the query's fetch directive.

### 21.2. JOIN FETCH differs from regular JOIN

```sql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.fullName LIKE :pattern
```

Regular JOIN helps filter/access Customer fields inside the query. It **does not guarantee** `o.customer` is initialized when the application iterates results.

```sql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
```

JOIN FETCH requests loading the association.

### 21.3. To-one fetch join and pagination

Fetch-joining a to-one relationship normally **does not multiply parent rows like a collection** (each order has at most one customer), so it usually plays much better with pagination than a one-to-many fetch join. Still check specific joins, filters, and query plans.

---

## 22. Fix 2: `LEFT JOIN FETCH` for collections

If an endpoint needs orders along with all their lines:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    WHERE o.status = :status
    ORDER BY o.id
    """,
    PurchaseOrder.class
)
.setParameter("status", "NEW")
.getResultList();
```

### 22.1. Why LEFT?

Order#103 has no lines. If using:

```sql
JOIN FETCH o.lines
```

that is an INNER join and Order#103 can be excluded from the result.

`LEFT JOIN FETCH` preserves parents with empty collections too.

### 22.2. Why `DISTINCT`?

When Order#101 has two lines, the SQL join produces two rows for the same order.

`SELECT DISTINCT o` expresses the intent for a deduplicated root entity list at the JPA query level. How providers deduplicate references in specific versions can vary; modern Hibernate has optimizations, yet you should not assume all providers/versions handle duplicates identically.

**Important:** even though only one Java `PurchaseOrder#101` is returned, SQL may still carry multiple rows to populate the collection. `DISTINCT` is not an automatic cure for row explosion.

### 22.3. N+1 is fixed, yet with trade-offs

If an order has 10,000 lines, a fetch join can return massive data. If a query fetches two one-to-many collections, SQL rows can grow as the product of collection sizes.

Hence, "reducing 101 SELECTs to 1 SELECT" is not always the end goal. Check rows, bytes, and memory.

---

## 23. Fix 3: Entity graph matched to actual needs

When multiple endpoints need different fetch paths, **Entity Graph** lets you declare load plans per use case.

### 23.1. Graph containing only Customer

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o FROM PurchaseOrder o
    ORDER BY o.id
    """,
    PurchaseOrder.class
)
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
```

This is the Jakarta Persistence API. Older JPA 2.x stacks use `javax.persistence.fetchgraph`; do not copy hints across the wrong namespace.

### 23.2. Graph with nested path `lines.product`

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

Subgraph<OrderLine> linesGraph =
    graph.addSubgraph("lines", OrderLine.class);

linesGraph.addAttributeNodes("product");
```

Graph represents:

```text
PurchaseOrder
  +-- customer
  +-- lines
        +-- product
```

If the use case genuinely reads `order.lines[*].product.name`, the graph asks the provider to load those paths per graph semantics.

### 23.3. Do not equate a graph with a single SQL statement

An entity graph specifies **which attributes must be fetched**, without forcing the provider to turn everything into a single SQL JOIN. The provider can use JOINs, secondary selects, or batching per its implementation strategy.

Therefore, after adding an entity graph you still must **observe SQL**; a graph is not a magical "turn off N+1" button.

### 23.4. `fetchgraph` vs. `loadgraph`

- `fetchgraph`: attributes in the graph are EAGER; attributes outside the graph are treated as LAZY per graph semantics, though the provider can still load extra state.
- `loadgraph`: attributes in the graph are EAGER; other attributes follow their static fetch settings.

Both have their own use cases; choose according to data actually needed and check provider behavior.

### 23.5. Named entity graph

Can be placed on `PurchaseOrder`:

```java
@NamedEntityGraph(
    name = "Order.withCustomer",
    attributeNodes = @NamedAttributeNode("customer")
)
```

Then:

```java
EntityGraph<?> graph =
    em.getEntityGraph("Order.withCustomer");
```

When declaring it, keep the mapping on the entity class recognized by the persistence unit; do not create a duplicate entity just to hold the graph.

---

## 24. Fix 4: DTO projection eliminates lazy traversal altogether

Many use cases do not need managed entities.

For example, an order list screen displays only:

- Code.
- Status.
- Customer name.

DTO:

```java
package com.example.nplusone;

public record OrderListRow(
    Long id,
    String code,
    String status,
    String customerName
) {}
```

JPQL:

```java
List<OrderListRow> rows = em.createQuery(
    """
    SELECT NEW com.example.nplusone.OrderListRow(
        o.id,
        o.code,
        o.status,
        c.fullName
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    ORDER BY o.id
    """,
    OrderListRow.class
).getResultList();
```

### 24.1. Why is there no lazy Customer traversal at the caller?

The DTO already contains `customerName`. The caller does not need:

```java
order.getCustomer().getFullName()
```

so there is no access path to a managed Customer from the list response.

### 24.2. Projection vs. fetch join

- `JOIN FETCH`: returns managed entities and loads associations.
- `SELECT NEW`: constructs DTOs from scalar expressions.

When only reading display data, projections are usually simpler, easier to serialize, and less coupled to the persistence context.

### 24.3. Count children with aggregates, do not load collections just to count

If line counts per order are needed:

```java
public record OrderCountRow(
    Long orderId,
    String code,
    Long lineCount
) {}
```

```java
List<OrderCountRow> rows = em.createQuery(
    """
    SELECT NEW com.example.nplusone.OrderCountRow(
        o.id,
        o.code,
        COUNT(l)
    )
    FROM PurchaseOrder o
    LEFT JOIN o.lines l
    GROUP BY o.id, o.code
    ORDER BY o.id
    """,
    OrderCountRow.class
).getResultList();
```

`COUNT(l)` for Order#103 equals 0 because it has no children.

Instead of:

```java
orders.stream()
    .map(o -> new OrderCountRow(
        o.getId(), o.getCode(),
        (long) o.getLines().size()
    ))
    .toList();
```

If `lines` are unloaded, the second approach can trigger N collection loads.

---

## 25. Fix 5: provider-level batch fetching

When fetch joins are inconvenient or graphs are large, a provider may support **batch fetching**.

### 25.1. The idea

Without batching:

```sql
SELECT * FROM order_lines WHERE order_id = 101;
SELECT * FROM order_lines WHERE order_id = 102;
SELECT * FROM order_lines WHERE order_id = 103;
SELECT * FROM order_lines WHERE order_id = 104;
```

With batching:

```sql
SELECT *
FROM order_lines
WHERE order_id IN (101,102,103,104);
```

In terms of SQL executions, 4 collections can be loaded with fewer than 4 SELECTs.

### 25.2. Hibernate `@BatchSize`

**Provider-specific** example:

```java
@org.hibernate.annotations.BatchSize(size = 32)
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

When one collection is accessed, Hibernate can batch-load other uninitialized collections of eligible parents.

Global batch fetch size settings may also exist depending on the Hibernate version.

### 25.3. Do not treat batch fetching as a standard JPA feature

`@BatchSize` belongs to Hibernate, not core Jakarta Persistence. EclipseLink has its own fetch optimizations.

If the application must run across multiple JPA providers, consider fetch joins, entity graphs, or DTO projections with targeted tests.

### 25.4. Batch size should not be chosen arbitrarily

Large batches:

- Reduce round-trips.
- Can increase `IN`-list sizes and SQL results.
- Can hit DB bind-parameter limits.
- Can load more related entities than needed.
- Do not guarantee always batching the full number of parents.

Base the decision on root/child counts, page size, and DB performance.

### 25.5. Subselect fetching

Some providers, like Hibernate, support subselect fetching for collections.

Hibernate-specific example:

```java
@org.hibernate.annotations.Fetch(
    org.hibernate.annotations.FetchMode.SUBSELECT
)
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;
```

The provider can use a secondary query to fetch collections for the group of already-queried parents.

This is also an extension; test actual SQL and memory footprint. Do not assume it is the best fix for every query.

---

## 26. Fix 6: two steps when paginating parents with collections

A very common requirement:

> The API needs a page of 20 orders, each with its lines.

Query:

```java
List<PurchaseOrder> page = em.createQuery(
    """
    SELECT DISTINCT o
    FROM PurchaseOrder o
    LEFT JOIN FETCH o.lines
    ORDER BY o.id
    """,
    PurchaseOrder.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

**Risks incorrect pagination or excessive memory** because one root can produce multiple SQL rows. Depending on the provider, it may paginate in memory, log a warning, or apply special strategies.

### 26.1. Step 1: paginate root IDs

```java
List<Long> pageIds = em.createQuery(
    """
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.status = :status
    ORDER BY o.id
    """,
    Long.class
)
.setParameter("status", "NEW")
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
```

### 26.2. Step 2: fetch collections for the page roots

```java
List<PurchaseOrder> pageOrders;

if (pageIds.isEmpty()) {
    pageOrders = List.of();
} else {
    pageOrders = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        LEFT JOIN FETCH o.lines
        WHERE o.id IN :ids
        """,
        PurchaseOrder.class
    )
    .setParameter("ids", pageIds)
    .getResultList();
}
```

Result:

- Step 1 limits the **number of parent IDs**.
- Step 2 loads collections for those parents.
- Avoids placing `setMaxResults` directly on a collection fetch-join query.

### 26.3. Important caveats

- `WHERE id IN :ids` **does not guarantee the same order as `pageIds`**. Re-sort by the ID order or use an explicit ORDER BY.
- If the DB limits parameter lists, split IDs into suitable batches.
- The two statements may observe different data if another transaction commits changes in between; transaction isolation must match business requirements.
- The step-2 SQL can still multiply rows by the number of lines per order.
- If nested `line.product.name` is needed, choose an additional fetch strategy; fetching `lines` alone is insufficient.

### 26.4. When the list page needs only line counts

Do not fetch all lines. An aggregate DTO query for the page IDs can be far more economical.

This selects a solution based on **read needs** rather than merely minimizing SQL counts.

---

## 27. N+1 when JOINing two collections: avoiding Cartesian explosion

Suppose entity `PurchaseOrder` has:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderComment> comments;
```

A query:

```sql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
LEFT JOIN FETCH o.comments
```

can produce a huge number of SQL rows:

```text
1 order with 10 lines and 20 comments
    -> up to 10 x 20 = 200 joined rows
       to represent 1 order
```

N+1 across two collections may be reduced, yet at the cost of very expensive **row multiplication**.

In Hibernate, fetching multiple bag collections can also hit provider-specific restrictions like `MultipleBagFetchException`, depending on mapping and version.

### 27.1. Do not chase "1 query" blindly

It can be better to:

- Fetch root + one collection in query 1.
- Fetch the other collection via batch/query 2.
- Or build DTO projections/aggregates.
- Or load via two-step/page IDs.

The right metrics are **total latency, row counts, bytes, memory, and SQL count**, not simply the smallest possible SELECT count.

### 27.2. Do not switch to `Set` merely to dodge an exception

Changing a collection from `List` to `Set` affects domain semantics, ordering, and equality. Do not alter collection types just so the provider allows a multi-association fetch query; inspect the fetch plan design and domain data model itself.

---

## 28. Why can caching make N+1 hard to reproduce?

### 28.1. First-level cache

Within the same EntityManager/persistence context, an entity with the same type + ID normally corresponds to one managed identity. Once `Product#10` is loaded, accessing it from another line may need no further SQL.

Thus:

```text
5 lines referencing 3 products
    -> not necessarily 5 SELECT products
```

### 28.2. Second-level cache

If the provider enables a shared cache for `Product`, loading `Product#10` can be served from cache across different persistence contexts.

N+1 **in terms of lazy object initializations** may still exist in logic, while observed SELECTs drop due to cache hits.

### 28.3. Query cache differs from entity cache

A query cache may retain query ID lists/results per provider, while entity/collection caches hold object state. Do not assume query caching solves N+1 for every LAZY association.

### 28.4. Cold cache vs. warm cache

A test run immediately after a pass that already initialized associations may no longer show secondary SQL.

When measuring N+1, specify clearly:

- Fresh or reused context?
- Second-level cache enabled or disabled?
- Were related entities already loaded in the context?
- Which fetch plan is the query using?
- Did test setup warm associations before measuring?

### 28.5. Do not "fix" N+1 solely with caching

If the true pattern is 1 + 100 lazy loads, caching can cut round-trips on repeated data; yet with a cold cache or many unique IDs, the risk remains.

Caching is a separate optimization layer, not a substitute for proper fetch plan design.

---

## 29. Access timing, persistence context, and detached entities

### 29.1. Inside an open EntityManager

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    List<PurchaseOrder> orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    ).getResultList();

    for (PurchaseOrder order : orders) {
        // If unloaded, may emit SELECT here.
        order.getLines().size();
    }

    tx.commit();
} finally {
    if (tx.isActive()) tx.rollback();
    em.close();
}
```

N+1 can occur **inside a transaction** if the fetch plan is inadequate.

### 29.2. After closing the EntityManager

```java
List<PurchaseOrder> orders;

EntityManager em = emf.createEntityManager();

try {
    orders = em.createQuery(
        "SELECT o FROM PurchaseOrder o",
        PurchaseOrder.class
    ).getResultList();
} finally {
    em.close();
}

// Entities are detached; collections may be unloaded.
for (PurchaseOrder order : orders) {
    order.getLines().size();
}
```

In Hibernate, an uninitialized lazy collection can throw `LazyInitializationException` because the old session/context is gone.

**N+1 and lazy initialization errors can share the same root cause—missing required data in the fetch plan**, yet manifest differently depending on whether the context remains open.

### 29.3. Do not fix by making everything EAGER

If only opening an order list screen that does not need lines, making `lines` EAGER can force every list to load lines. That may reduce exceptions while worsening overall performance.

The solution is usually **loading the exact paths needed while a valid context exists or returning DTOs**, not unconditionally widening fetching.

### 29.4. A new persistence context does not always mean a new transaction in all configs

JPA has resource-local/JTA and various persistence context types; close/commit/transaction visibility timings vary by environment. When diagnosing, record the timeline:

```text
EntityManager opened
Transaction started
Root query executed
Mapper executed
Transaction committed
EntityManager closed
Serializer executed
```

This timeline clarifies whether the issue is N+1, detached LAZY, or both.

---

## 30. Spring Data JPA: `findAll`, derived queries, and `@EntityGraph`

A simple repository:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByStatus(String status);
}
```

This method does not automatically promise `customer` or `lines` are fetched for DTO needs. If the service loops and reads associations, N+1 can occur.

### 30.1. Declaring an entity graph on a repository method

Spring Data JPA-specific example:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer", "lines"})
    List<PurchaseOrder> findByStatus(String status);
}
```

The `@EntityGraph` annotation in this example belongs to **Spring Data JPA**, built on JPA entity graph semantics. Actual SQL depends on the provider.

### 30.2. Adding nested paths when needed

```java
@EntityGraph(attributePaths = {
    "customer",
    "lines",
    "lines.product"
})
List<PurchaseOrder> findByStatus(String status);
```

Do not apply this graph to every endpoint if many places only need order code/status.

### 30.3. Spring projection interfaces/records

Spring Data supports projections via its own mechanisms. They can reduce loaded data when queries/closed projections fit, yet **nested projections** can still generate suboptimal joins/fetches depending on implementation.

Do not infer solely from a return type named `OrderDto` that the SQL definitely has no N+1. Inspect the actual query and getters invoked by projection/materialization.

### 30.4. `@Transactional(readOnly = true)` does not optimize graphs automatically

Read-only transactions do not make `@OneToMany` automatically batch-fetch or JOIN FETCH. They address transaction boundaries/intent, not fetch shapes directly.

---

## 31. Analyzing N+1 in the Criteria API

A Criteria query:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

cq.select(order).where(
    cb.equal(order.get("status"), "NEW")
);

List<PurchaseOrder> orders =
    em.createQuery(cq).getResultList();
```

If code subsequently calls `getLines()` on each order, N+1 can occur just like with JPQL.

### 31.1. Criteria `join` is not automatically `fetch`

```java
Join<PurchaseOrder, Customer> customer =
    order.join("customer", JoinType.INNER);
```

`join` serves predicates/projections. It does not mean requesting to fetch the association.

### 31.2. Criteria `fetch`

```java
Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);

order.fetch("customer", JoinType.INNER);
order.fetch("lines", JoinType.LEFT);

cq.select(order).distinct(true);
```

`fetch` expresses association fetching in the Criteria API.

However, a Criteria query fetching to-many still carries the same **row multiplication** and **pagination caveats** as JPQL fetch joins.

### 31.3. Type-safe query builders do not automatically prevent N+1

The Criteria API helps build dynamic queries without knowing which paths callers will access afterward. A Criteria query returning entities whose LAZY associations are traversed by a mapper can still cause N+1.

---

## 32. Using JPQL SELECT JOIN yet returning entities: a very common trap

Query:

```sql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.fullName LIKE :pattern
```

You joined `customer` in SQL, yet after the query:

```java
for (PurchaseOrder order : orders) {
    System.out.println(
        order.getCustomer().getFullName()
    );
}
```

the provider may still need to load `Customer` if the association is uninitialized. **Regular JOIN is only for filtering conditions and projections**, not a promise to load the association into the resulting entities.

If the caller needs managed Customer:

```sql
SELECT o
FROM PurchaseOrder o
JOIN FETCH o.customer
WHERE o.status = :status
```

If the caller only needs Customer's name:

```sql
SELECT NEW com.example.nplusone.OrderListRow(
    o.id, o.code, o.status, c.fullName
)
FROM PurchaseOrder o
JOIN o.customer c
```

The two paths serve different goals. Do not mechanically convert JOIN into JOIN FETCH if the query only needs a scalar DTO.

---

## 33. LAZY `@OneToOne` and extra queries even before calling a getter

An easily misunderstood case:

```java
@Entity
public class Account {

    @Id
    private Long id;

    @OneToOne(
        mappedBy = "account",
        fetch = FetchType.LAZY
    )
    private AccountProfile profile;
}
```

On the inverse `mappedBy` side, the Account table may lack a foreign key to tell whether a Profile exists.

Depending on the provider, `optional`, shared primary keys, and bytecode enhancement, the provider may need to check the Profile table or fetch early. When retrieving N accounts, there may be N secondary SELECTs **before any `getProfile()` is ever called**.

### 33.1. Diagnostic signs

- Query root Accounts.
- Logs right after the query already show many SELECTs against AccountProfile.
- The mapper has not run yet.
- Mapping has an inverse one-to-one LAZY/EAGER depending on provider.

In this case, the cause is not a `getProfile()` loop in the service, but the **provider's association loading behavior**.

### 33.2. Evaluation steps

- Identify owning/inverse sides and FK location.
- Consider shared primary key / `@MapsId` mapping if it fits the domain.
- Check provider enhancement support.
- Use projections or appropriate graphs/queries if the use case does not need profile.
- Test SQL on the real provider/version.

Do not try to fix based on the assumption that `fetch=LAZY` always defers every query.

---

## 34. N+1 with `@ElementCollection` and Map collections

Not every collection holds entities.

```java
@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "product_tags",
    joinColumns = @JoinColumn(name = "product_id")
)
@Column(name = "tag")
private Set<String> tags = new HashSet<>();
```

If code does:

```java
for (Product product : products) {
    if (product.getTags().contains("sale")) {
        ...
    }
}
```

each unloaded `product.tags` can trigger SQL against `product_tags`, just like N+1.

### 34.1. Query by condition instead of iterating in Java

To find products with a tag:

```sql
SELECT DISTINCT p
FROM Product p
JOIN p.tags t
WHERE t = :tag
```

This is valid JPQL when `Product` has `tags` as assumed in the mapping. It filters in the DB, avoiding loading `tags` for every Product just to check `contains`.

### 34.2. Map associations

```java
@ElementCollection
@CollectionTable(...)
@MapKeyColumn(name = "locale")
@Column(name = "description")
private Map<String, String> descriptions;
```

Accessing:

```java
for (Product product : products) {
    String desc = product.getDescriptions().get("vi");
}
```

can also issue a query per product depending on the provider and loaded state.

Do not assume Java's `Map.get` is always O(1) and untouched by the database: the object here may be a **persistent collection wrapper**.

---

## 35. Does getter vs. field access change N+1?

JPA allows **field access** or **property access** based on where mapping annotations are placed. That differs from **application code reading data**.

Example:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
private List<OrderLine> lines;

public List<OrderLine> getLines() {
    return lines;
}
```

With providers using persistent collection wrappers or bytecode enhancement, iterating the list can trigger SQL even though the getter does not call a repository itself.

### 35.1. Do not use getter names as proof

`getLines()` may return a wrapper, while `iterator()`/`size()` is what needs data. Another provider may load the collection at an earlier step.

When diagnosing, note:

- Which method did the caller invoke?
- Did that method actually read elements?
- Was the collection already initialized?
- Is there provider-specific extra-lazy optimization?

### 35.2. Domain methods can hide association traversal

```java
public boolean containsExpensiveProduct() {
    return lines.stream()
        .anyMatch(line ->
            line.getProduct()
                .getUnitPrice()
                .compareTo(new BigDecimal("1000000")) > 0
        );
}
```

A call like:

```java
for (PurchaseOrder order : orders) {
    if (order.containsExpensiveProduct()) {
        ...
    }
}
```

does not look like a getter yet can cause N+1 on both `lines` and `product`.

Investigate along the **actual deep access path**, not merely searching for `getLines`.

---

## 36. N+1 and transaction isolation: LAZY queries may read a different point in time

Suppose:

```text
T0: SELECT PurchaseOrder#101
T1: Another transaction adds an OrderLine for #101, commits
T2: First access to order.getLines()
      -> SELECT order_lines WHERE order_id=101
```

If transaction isolation allows statements to read committed state at different timestamps, the collection loaded at T2 can include a row added after the root entity was read at T0.

### 36.1. Not just performance

Multiple SELECTs occurring at different times can affect:

- Snapshot consistency.
- Business logic validation spanning multiple entities.
- Lock duration.
- Consistency between displayed header and lines.

### 36.2. JOIN FETCH does not guarantee all consistency issues disappear

When a query loads order + lines in one statement, the DB can provide a consistent snapshot for that data per isolation/DB semantics. Yet unfetched products/customers may still be loaded later.

For strong business invariants, rely on transaction isolation/locking/versioning policies rather than just reducing query counts.

---

## 37. Moving work to the right boundary: repository, service, response

A flow prone to N+1:

```text
Repository.findAllOrders()
   -> returns List<PurchaseOrder>

Controller
   -> JSON serializer traverses entire graph

Lazy-loading SQL fires after repository call
```

A cleaner design:

```text
OrderService.listOrderSummaries()
   -> Repository projection query
   -> List<OrderListRow>
   -> Controller returns DTO

No JPA graph left for the serializer to traverse inadvertently
```

Or if entities + lines are truly needed:

```text
OrderService.getOrderDetails(id)
   -> Repository query with detailed fetch plan
   -> Mapper builds OrderDetailsDto inside transaction
   -> Controller returns DTO
```

### 37.1. DTO example

```java
public record OrderDetailsDto(
    Long id,
    String code,
    String status,
    String customerName,
    List<LineDto> lines
) {}

public record LineDto(
    String productName,
    int quantity
) {}
```

Service mapping:

```java
OrderDetailsDto toDto(PurchaseOrder order) {
    List<LineDto> lines = order.getLines().stream()
        .map(line -> new LineDto(
            line.getProduct().getName(),
            line.getQuantity()
        ))
        .toList();

    return new OrderDetailsDto(
        order.getId(),
        order.getCode(),
        order.getStatus(),
        order.getCustomer().getFullName(),
        lines
    );
}
```

This mapper snippet **does not solve N+1 on its own**. The repository must efficiently fetch/provide the `customer`, `lines`, and `lines.product` paths **before the mapper runs**.

### 37.2. Avoid using an "all-purpose entity" as an API contract

An entity may have dozens of associations. The API should expose only data belonging to the response contract, rather than letting the serializer traverse every getter it sees.

---

## 38. Performance diagnosis: query count, row count, and graph width

Endpoint A:

```text
1 SELECT orders
100 SELECT lines
Total: 101 SELECTs
~500 lines retrieved
```

Endpoint B after fetch join:

```text
1 SELECT orders LEFT JOIN lines
Total: 1 SELECT
~500 joined rows retrieved
```

Endpoint C with batching:

```text
1 SELECT orders
4 SELECT batched lines (25 parents/batch)
Total: 5 SELECTs
~500 lines retrieved
```

Endpoint D needing only line counts:

```text
1 SELECT orders + grouped COUNT(lines)
Total: 1 SELECT
~100 aggregate rows
```

No single choice is optimal for all use cases. If only counts are needed, D usually outperforms loading 500 line entities. If managed `OrderLine` objects need modification, C or B may fit better. For a single small order detail, B is simple.

### 38.1. Cost is not just SQL count

Useful metrics:

- Prepared statement count.
- Network round-trips.
- Database execution time.
- Rows returned.
- Total bytes received.
- Entity hydration time.
- Heap memory/GC.
- Transaction/connection duration.
- Cache hit ratio.
- Request p95/p99 latency.

A "1 query" fetch join returning hundreds of thousands of SQL rows can be slower than 5 batch queries returning only the needed rows.

---

## 39. Workflow for choosing a fix by N+1 shape

| Detected pattern | Access path causing it | Typically considered fixes | What to avoid |
|---|---|---|---|
| 1 + N SELECT lines | `order.getLines()` in loop | `LEFT JOIN FETCH o.lines`, entity graph, batch fetch | `@OneToMany(EAGER)` everywhere |
| 1 + D SELECT customers | `order.getCustomer().getName()` | To-one fetch join, DTO projection | Thinking EAGER guarantees JOIN |
| 1 + N + M across lines/products | `order.lines[*].product.name` | Nested graph, targeted fetch, DTO/batch | Fetching only lines and assuming it suffices |
| COUNT per order | `order.getLines().size()` | `COUNT(l) GROUP BY`, DTO aggregate | Loading entire collection just to count |
| SQL from serializer | Returning entity directly | DTO, bounded fetch plan | Treating OSIV as the sole solution |
| SQL from `toString` | Logging entity/collection | Log ID/basic fields | Lombok/stringifying entire graph |
| EAGER secondary SELECTs | Provider loads associations before getters | Query-level fetch plan, projection | Switching even more things to EAGER |
| Inverse `@OneToOne` probes | Provider checks existence | Check mapping/bytecode enhancement, projection | Trusting `LAZY` always runs zero SQL |
| Collection fetch + pagination | To-many JOIN multiplies rows | Page root IDs first, fetch afterward | Direct `setMaxResults` without verification |
| Fetching two collections causes row explosion | Two to-many joins | Staged fetches, batch/subselect | Chasing "strictly one SQL" |
| N+1 visible only on cold cache | Cache hides secondary SQL | Cold-load integration tests, fetch fix | Benchmarking only warm caches |

---

## 40. Common misconceptions

### 40.1. "The repository runs one query, so N+1 is impossible"

Wrong. The repository may run one root query; the N secondary queries occur afterward when the mapper/service/serializer traverses the graph.

### 40.2. "Since JPQL has `JOIN`, the relationship is always loaded"

Wrong. Regular `JOIN` differs from `JOIN FETCH`.

### 40.3. "All `LAZY` mappings cause N+1"

Wrong. LAZY merely defers when possible; if the caller does not read the relation or a query prefetched it, no secondary load occurs on that path.

### 40.4. "Using `EAGER` is the solution"

Not guaranteed. The provider may use secondary queries and trigger N+1 earlier.

### 40.5. "If N = 100, there are strictly 101 SQLs"

No. Secondary query counts depend on unloaded distinct associations, caching, batching, graph depth, and provider.

### 40.6. "Data loaded in Hibernate last time means no fix is needed"

A cold cache or different persistence context can still reproduce it. Cache hits do not prove a fetch plan is sound.

### 40.7. "`isLoaded` can count SQL statements"

No. It checks loaded state per provider, not JDBC execution counts.

### 40.8. "Just reduce the query count to one"

No. A wide JOIN can return massive row counts, consume memory, and break pagination.

### 40.9. "Just set a huge batch size"

No. Overly large batches can hit parameter limits and over-fetch data; measure performance on your workload.

### 40.10. "`@Transactional(readOnly=true)` prevents N+1"

No. Transaction mode does not alter the fetch plan.

### 40.11. "OSIV solves lazy loading so performance is fine"

No. OSIV can cause hidden SQL in the web layer.

### 40.12. "If the controller does not call getters, there cannot be N+1"

Wrong. Mappers, serializers, loggers, domain methods, `@PostLoad`, and debuggers can all read associations.

### 40.13. "Loading one level of an object graph loads the whole graph"

Wrong. `order.lines` being loaded does not mean `line.product` is loaded.

### 40.14. "`@ElementCollection` is not an entity so it cannot have N+1"

Wrong. Reading a separate collection table per owner can produce N+1.

### 40.15. "Collection JOIN FETCH + pagination is safe by default"

No. To-many fetch joins multiply rows and can make pagination inaccurate/inefficient depending on the provider.

---

## 41. Practice exercises

### Exercise 1 — Predicting collection SQL

There are 20 orders, each with an unloaded LAZY `lines` collection, no cache/batching. Code:

```java
List<PurchaseOrder> orders = repo.findAllOrders();

for (PurchaseOrder order : orders) {
    order.getLines().size();
}
```

**Question:** What is the typical SQL pattern?

**Solution:** One root SELECT and up to roughly 20 secondary SELECT/count queries for the collection; the **1 + N** pattern. Extra-lazy or provider-specific optimizations can change the SQL shape, yet the risk of one query per parent remains.

### Exercise 2 — Counting distinct Customers

There are 20 orders belonging to only 3 customers. Within the same persistence context, each order accesses `customer.fullName` for the first time; Customers are LAZY and not fetched initially.

**Solution:** Potentially one root SELECT and around 3 SELECTs for the 3 Customer identities, not necessarily 20 queries.

### Exercise 3 — Identifying nested N+1

Code:

```java
for (PurchaseOrder order : orders) {
    for (OrderLine line : order.getLines()) {
        line.getProduct().getName();
    }
}
```

**Solution:** Potentially N secondary collection queries by orders and M secondary product queries for unloaded products; conceptual formula `1 + N + M`.

### Exercise 4 — Is regular JOIN enough?

```sql
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.fullName = :name
```

Will calling `o.getCustomer().getFullName()` after this query require SQL?

**Solution:** Potentially yes; regular JOIN does not promise the association is initialized. Use `JOIN FETCH` if managed Customer is needed, or a DTO projection if only the name is needed.

### Exercise 5 — Why `LEFT JOIN FETCH`?

Order #103 has no lines. The query needs all orders along with lines.

**Solution:**

```sql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
```

LEFT JOIN keeps orders without children; INNER JOIN FETCH can exclude them.

### Exercise 6 — Only count needed

```java
for (PurchaseOrder order : orders) {
    dto.setLineCount(order.getLines().size());
}
```

**Solution:** Consider an aggregate query `COUNT(l) GROUP BY o.id` or a DTO projection; do not load all lines when only counts are needed.

### Exercise 7 — Mapper suspected of causing N+1

Service:

```java
return orders.stream().map(mapper::toDto).toList();
```

Inside the mapper are `order.getCustomer().getFullName()` and `order.getLines()`.

**Solution:** Observe SQL before/after the mapper and list fetch paths; a plain root query is insufficient to satisfy the mapper. Choose an entity graph/fetch join/projection matching requirements.

### Exercise 8 — Why do Hibernate statistics still show many SQLs with `EAGER`?

**Solution:** EAGER can be satisfied by the provider via secondary SELECTs, not necessarily a JOIN. Evaluate a query-level fetch plan.

### Exercise 9 — SQL count dropped yet request became slower

After fetch-joining two collections, query count dropped from 200 to 1, yet rows spiked sharply.

**Solution:** Likely Cartesian multiplication. Measure SQL rows/bytes/heap and consider staged/batched/projected fetching.

### Exercise 10 — Lazy initialization error in REST controller

Service returns an entity; the JSON serializer reads `lines` after the EntityManager closes.

**Solution:** Design a response DTO or fetch needed data inside a controlled boundary. Do not turn on EAGER on every relationship as a knee-jerk reaction.

### Exercise 11 — Test fails to reproduce N+1

A test reuses the same EntityManager right after seeding data; Orders/Products are already managed.

**Solution:** Use a fresh persistence context, control L2 cache, separate seeding from measurement, and use a multi-root fixture.

### Exercise 12 — Can `isLoaded(order,"lines") == true` conclude no new SQL occurred?

**Solution:** No. It reports loaded state, not prior SQL counts or data source (SQL vs. cache).

### Exercise 13 — Inverse one-to-one emits SELECT right when loading the root

**Solution:** Check association existence detection, ownership/FK, optionality/enhancement; N+1 can happen before any getter is called.

### Exercise 14 — Paginating 20 orders with lines

**Solution:** Paginate IDs first; a second query fetches the collection for that ID set; handle ordering and consistency appropriately.

### Exercise 15 — N+1 from logging

Logging `order.toString()` in a loop; `toString` reads `customer` and `lines`.

**Solution:** Log IDs/basic fields instead and avoid letting entity methods traverse associations inadvertently.

---

## 42. An end-to-end N+1 fix scenario

**Requirement:** An API returning `OrderSummary` items containing order code, status, customer name, and number of lines.

### 42.1. Initial version causing N+1

```java
public List<OrderSummaryDto> list() {
    List<PurchaseOrder> orders =
        em.createQuery(
            "SELECT o FROM PurchaseOrder o",
            PurchaseOrder.class
        ).getResultList();

    return orders.stream()
        .map(o -> new OrderSummaryDto(
            o.getCode(),
            o.getStatus(),
            o.getCustomer().getFullName(),
            o.getLines().size()
        ))
        .toList();
}
```

Access paths:

```text
o.customer.fullName
o.lines.size
```

Can generate:

```text
1 SELECT orders
D SELECT customers
N SELECT/count lines
```

where D is the number of unloaded distinct customers and N is the number of unloaded order collections.

### 42.2. Fixing with a DTO aggregate

DTO:

```java
package com.example.nplusone;

public record OrderSummaryDto(
    String code,
    String status,
    String customerName,
    Long lineCount
) {}
```

JPQL:

```java
List<OrderSummaryDto> rows = em.createQuery(
    """
    SELECT NEW com.example.nplusone.OrderSummaryDto(
        o.code,
        o.status,
        c.fullName,
        COUNT(l)
    )
    FROM PurchaseOrder o
    JOIN o.customer c
    LEFT JOIN o.lines l
    GROUP BY o.id, o.code, o.status, c.fullName
    ORDER BY o.id
    """,
    OrderSummaryDto.class
).getResultList();
```

Meaning:

- Gets customer name via JOIN.
- Computes count in the DB.
- Avoids building an entity graph just to map to a DTO.
- Avoids accessing LAZY associations in the caller.

### 42.3. Notes on SQL and GROUP BY

Some RDBMSs differ in expressions allowed in `ORDER BY`/`GROUP BY` of aggregate projections and functional-dependency optimizations.

The JPQL query above lists explicit fields in `GROUP BY`. If portability across providers/DBs is required, integration-test the generated SQL syntax and ordering on the target stack.

If the response needs **stable pagination by order ID**, verify pagination semantics on the aggregate query; when joining multiple collections, account for row multiplication and appropriate distinct counting.

### 42.4. Fix when managed entities are still needed

If the use case needs to mutate `PurchaseOrder` via domain methods after querying, a DTO may not fit. Choose:

- A query intentionally fetching `customer` and `lines`.
- Potentially an entity graph.
- Or to-one join fetch + batched collections.

Design around **how the result is used**, rather than applying DTOs as an absolute rule.

---

## 43. Self-check questions

**1. What is the single strongest sign confirming N+1?**

One root query yields N objects, and accessing their associations triggers many secondary queries repeating the same structure by IDs.

**2. Can N+1 occur outside the repository method?**

Yes. Mappers, services, serializers, loggers, callbacks, views, and GraphQL resolvers can all access associations.

**3. Does `@ManyToOne` default to LAZY or EAGER?**

EAGER.

**4. Does `@OneToMany` default to LAZY or EAGER?**

LAZY.

**5. Why does EAGER not guarantee avoiding N+1?**

The provider can fulfill EAGER via secondary selects rather than a JOIN.

**6. Why does LAZY not always cause N+1?**

The caller might not read the association, or data may already be fetched/cached/batched.

**7. Does the number of to-one secondary SELECTs always equal the number of orders?**

No. It tends to track the number of distinct unloaded related entity IDs.

**8. An order has 5 lines; how many product queries occur?**

Depends on distinct products, loaded state, batching/caching, and fetch plan; not necessarily 5.

**9. How does `JOIN` differ from `JOIN FETCH`?**

JOIN normally serves filtering/projection; JOIN FETCH requests loading the association.

**10. What advantage does `LEFT JOIN FETCH` have over INNER JOIN FETCH for collections?**

It retains parents that have empty collections.

**11. Does `SELECT DISTINCT` eliminate all SQL row multiplication?**

Not necessarily. It expresses root uniqueness, yet SQL may still transfer multiple joined rows to build the collection.

**12. Why not fetch-join two to-many collections by default?**

Risk of Cartesian products, memory overhead, difficult pagination, and provider restrictions.

**13. When only child count is needed, should you load the collection or compute an aggregate?**

Usually use `COUNT`/projection in the DB.

**14. Does an Entity graph promise strictly one SQL statement?**

No. It is a fetch plan, not a mandate that the provider use a single SQL shape.

**15. Is `@BatchSize` a JPA standard?**

No; it is a Hibernate extension.

**16. What does `PersistenceUnitUtil` help inspect?**

Loaded state of entities/attributes, not SQL counts.

**17. Why do SQL logs differ between cold cache and warm cache?**

Related entities/collections may already be loaded in the context or shared cache.

**18. Why does compile-time mapper code not guarantee avoiding N+1?**

It can still invoke LAZY getters on each entity.

**19. What risks arise from returning entities directly in a REST controller?**

Lazy queries in the serializer, detached errors, graph cycles, and oversized responses.

**20. What must you watch out for when combining collection fetch joins with pagination?**

SQL rows multiply by children; row limits do not equal root entity limits; consider two-step pagination (page IDs then fetch).

**21. Can N+1 affect data consistency?**

Yes. Late secondary SELECTs may see different state depending on transaction isolation.

**22. Should N+1 be fixed merely by enabling OSIV?**

No. That can allow hidden SQL in the web layer and mask the problem.

**23. Does every getter call always produce SQL?**

No; only when the provider needs missing data under its fetch strategy at that moment, or when a getter actively queries.

**24. When there are 101 SELECTs instead of 1, what should you determine before fixing?**

Confirm which graph traversal, SQL pattern, and related data produced the 100 extra SELECTs; then choose an appropriate fetch/DTO/batch fix.

**25. What should a good benchmark measure besides SQL count?**

Rows/bytes, SQL latency, total request latency, memory, caching, transaction duration, and behavior on real workloads.

---

## 44. Summary: investigating N+1 via object graph paths

N+1 cannot be accurately identified merely by looking at a `@OneToMany(fetch = LAZY)` annotation or seeing one `SELECT` in a repository.

Start with **data access behavior**:

```text
1. Query returns list of root entities.
   |
2. Code continues traversing:
   order.customer.fullName
   order.lines[*].product.name
   |
3. Each unloaded LAZY edge may require SQL.
   |
4. Similar SELECTs repeat by parent ID or target ID.
   |
5. Total queries grow roughly with the size of the traversed graph.
   |
6. Diagnose and pick fetch plan / projection / batching.
```

**Quick mental model:**

\[
Q \approx Q_{\text{root}} +
Q_{\text{lazy collections}} +
Q_{\text{lazy to-one}} +
Q_{\text{nested associations}}
\]

This is a reasoning model, not an exact formula for every provider/cache/workload.

To address it:

- Use **`JOIN FETCH`** when an entity with a specific association is needed.
- Use **Entity Graph** to declare fetch paths per use case.
- Use **DTO projections/aggregates** when only a few fields or counts are needed.
- Use **batch/subselect fetching** when appropriate and supported by the provider.
- Use **two-step pagination (root IDs first, then fetch children)** for large collections.
- Measure **SQL statements, rows, and latency** rather than query counts alone.
- Avoid letting **mappers, serializers, logging, or callbacks** accidentally dictate the fetch plan.

**The most practical review question:**

> **After the query returns root entities, which attribute paths will code read sequentially—and has each path been loaded according to plan, or will it trigger a new query per object?**

When you can answer that question and verify it with an SQL trace, you can spot N+1 directly from code structure, even before the system raises obvious performance alerts.

### Official and in-depth references

- [Jakarta Persistence — specification versions](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence 3.1 — specification, Fetching and Fetch Joins sections](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)
- [Jakarta Persistence 3.2 — specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html)
- [Jakarta Persistence API — `FetchType`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/fetchtype)
- [Jakarta Persistence API — `PersistenceUnitUtil`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/persistenceunitutil)
- [Jakarta Persistence API — `EntityGraph`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entitygraph)
- [Jakarta Persistence API — `EntityManager`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/entitymanager)
- [Hibernate ORM User Guide — Fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching)
# Identifying N+1 from Object Graph Traversal Behavior

A JPA query can return accurate data, be written very concisely, and still cause hundreds or thousands of database round-trips. This issue is commonly called the **N+1 query problem**. The root cause lies not only in the initial JPQL statement, but also in **how the application traverses associations in the object graph after receiving the results**.

Example:

```java
List<Book> books = em.createQuery(
    "SELECT b FROM Book b ORDER BY b.id",
    Book.class
).getResultList();

for (Book book : books) {
    System.out.println(book.getAuthor().getName());
}
```

If the first query loads 100 books without loading authors, the loop may trigger many additional SQL `SELECT`s to fetch authors. When each book links to a different author, this can produce:

```text
1 SELECT fetching 100 books
100 SELECTs fetching each book's author
----------------------------------
101 SELECTs
```

That is one manifestation of N+1: **one initial query plus many additional queries triggered while iterating results and accessing relationships**.

However, **do not assume every loop accessing relationships generates strictly 1+N SQL statements**. Persistence context identity maps, caches, batch fetching, fetch joins, entity graphs, shared data, and provider-specific optimizations can make SQL counts lower or different. What matters in this lesson is learning how to **accurately observe object graph traversal behavior**, isolate where queries originate, measure, and fix selectively.

The lesson **"Identifying N+1 from Object Graph Traversal Behavior"** belongs to the **Fetch Plans** chapter of the *Data Persistence Relational Access ORM JPA* module. We analyze the relationship between fetch strategies and access patterns, reading SQL logs, to-one/to-many scenarios, EAGER/LAZY mapping effects, serializers, transactions, solutions via fetch joins, entity graphs, projections, batch fetching, and writing integration tests to catch regressions.

Examples use Jakarta Persistence (`jakarta.persistence`) and Java 17+. Some SQL measurement tools and optimization annotations are explicitly noted as Hibernate or Spring Data JPA features, not standard JPA APIs.

---

## 1. N+1 is a data access path problem

Consider these entities:

```text
Author 1 ──┐
           ├─ Book 1
           └─ Book 2

Author 2 ──┐
           ├─ Book 3
           └─ Book 4

Author 3 ───── Book 5
```

A business operation:

```java
List<Book> books = repository.findAllBooks();

for (Book book : books) {
    String authorName = book.getAuthor().getName();
    render(book.getTitle(), authorName);
}
```

The application appears to operate on Java objects. Yet the `book.author` property may be an uninitialized lazy association. Calling `getName()` requires the provider to load Author data if not already in the persistence context/cache.

What can occur:

```text
T0: SELECT * FROM books
T1: SELECT * FROM authors WHERE id = 1
T2: SELECT * FROM authors WHERE id = 2
T3: SELECT * FROM authors WHERE id = 3
```

Here 5 Books have only 3 distinct Authors, so secondary SELECTs may be 3 rather than 5. This is still a **query pattern scaling with the number of associations needing initialization**, instead of an intentional fetch plan.

**N+1 is identified by database trips growing with graph size and traversal behavior**, not solely by matching literally 101 statements.

### Why is it called N+1?

In the idealized example:

- `1`: query fetching N root entities.
- `N`: each root triggers a secondary query fetching its association.

In practice, however, you can see:

- `1 + K`, where `K` is the number of distinct targets.
- `1 + ceil(K / batchSize)` if the provider batch-fetches.
- `1 + N + M` when code traverses multiple relationship levels.
- Hundreds of queries due to collections, to-one links, nested traversal, and varying cache states.

Thus the N+1 formula is the **name of a poor-performance pattern**, not a promise of an exact SQL count.

## 2. Illustrative entity model

We use `Author`, `Book`, and `Review`.

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "authors")
public class Author {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Author() {}

    public Author(String name) {
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private BigDecimal price;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "author_id", nullable = false)
    private Author author;

    @OneToMany(mappedBy = "book", fetch = FetchType.LAZY)
    private List<Review> reviews = new ArrayList<>();

    protected Book() {}

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public BigDecimal getPrice() { return price; }
    public Author getAuthor() { return author; }
    public List<Review> getReviews() { return reviews; }
}

@Entity
@Table(name = "reviews")
public class Review {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "book_id", nullable = false)
    private Book book;

    @Column(nullable = false)
    private int rating;

    protected Review() {}

    public int getRating() { return rating; }
}
```

The code omits constructors and seeding helpers on Book/Review to focus on fetch plans. Real running projects need business constructors, bidirectional sync when updating associations, transactions, and compatible schemas.

Conceptual schema:

```sql
CREATE TABLE authors (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    price DECIMAL(14, 2) NOT NULL,
    author_id BIGINT NOT NULL REFERENCES authors(id)
);

CREATE TABLE reviews (
    id BIGINT PRIMARY KEY,
    book_id BIGINT NOT NULL REFERENCES books(id),
    rating INTEGER NOT NULL
);
```

In this diagram, a Book has one Author and many Reviews. When querying Book, `author` and `reviews` are two traversal directions that can trigger extra data loading.

## 3. FetchType.LAZY and EAGER are not SQL counts

JPA defines:

```java
FetchType.LAZY
FetchType.EAGER
```

Overview:

- **LAZY**: the provider may defer loading the association until the application needs it; in many cases it is a hint whose execution depends on mapping/provider, especially with to-one enhancement/proxies.
- **EAGER**: the provider must ensure the association is loaded per eager semantics, yet **is not required to use a single SQL JOIN**.

Therefore:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Author author;
```

**does not guarantee** that JPQL:

```java
SELECT b FROM Book b
```

runs a single SQL statement with a JOIN. The provider may execute one SELECT for Books and then secondary SELECTs for Authors to satisfy the eager requirement. With long lists, N+1 risk remains.

### Easily overlooked defaults

| Annotation | JPA default fetch |
| --- | --- |
| `@ManyToOne` | EAGER |
| `@OneToOne` | EAGER |
| `@OneToMany` | LAZY |
| `@ManyToMany` | LAZY |

The EAGER default for to-one is one reason applications that appear not to touch relationships still see SQL counts grow when loading root entities.

Example:

```java
@ManyToOne
private Author author; // EAGER by default.
```

If a query loads 50 Books and the provider chooses secondary selects to load Authors, N+1 can occur right when `getResultList()` finishes, even before any `getAuthor().getName()` loop.

**Identifying N+1 always relies on actual SQL, not mechanical deduction from annotations.**

## 4. Root query can be fast, while association access is expensive

This is the lazy-loading N+1 pattern:

```java
List<Book> books = em.createQuery(
    "SELECT b FROM Book b ORDER BY b.id",
    Book.class
).getResultList();

System.out.println("Loaded " + books.size() + " books");

// Secondary queries may only start here:
for (Book book : books) {
    System.out.println(book.getAuthor().getName());
}
```

Log pattern:

```sql
SELECT b.id, b.title, b.price, b.author_id
FROM books b
ORDER BY b.id;

SELECT a.id, a.name FROM authors a WHERE a.id = ?;
SELECT a.id, a.name FROM authors a WHERE a.id = ?;
SELECT a.id, a.name FROM authors a WHERE a.id = ?;
-- Similar SELECTs...
```

Do not time only `getResultList()`:

```java
long start = System.nanoTime();
List<Book> books = query.getResultList();
long queryMillis = ...;
```

If the business loop running afterward triggers lazy loading, timing only the initial query misses most of the cost. Measure **the entire use case** from loading through rendering/DTO conversion/serialization.

## 5. N+1 on collections: one SELECT per parent

Another example:

```java
List<Book> books = em.createQuery(
    "SELECT b FROM Book b ORDER BY b.id",
    Book.class
).getResultList();

for (Book book : books) {
    System.out.println(
        book.getTitle() + ": " + book.getReviews().size()
    );
}
```

If the `reviews` collection is uninitialized, the provider may send:

```sql
SELECT * FROM books ORDER BY id;

SELECT * FROM reviews WHERE book_id = ?;  -- Book 1
SELECT * FROM reviews WHERE book_id = ?;  -- Book 2
SELECT * FROM reviews WHERE book_id = ?;  -- Book 3
-- ...
```

Why does merely calling `size()` still query?

For a lazy persistent collection, the provider must know the element count. It may:

- Load the collection and take its size.
- Run a separate count query under certain modes/provider extensions.
- Already have the data in cache/context and need no query.

Do not assume `size()` always just reads a number already on the heap, nor assume it always loads the entire collection. Check mappings and SQL logs.

### Hidden traversal in business logic

N+1 can hide behind:

```java
book.getReviews().stream()
    .filter(review -> review.getRating() >= 4)
    .count();
```

It looks like a Java Stream, yet it can force initializing the Reviews collection for every Book, generating hundreds of SELECTs.

## 6. Multi-level N+1 (nested graph traversal)

A service displays a list of Books, Authors, and Review Users:

```java
for (Book book : books) {
    String author = book.getAuthor().getName();

    for (Review review : book.getReviews()) {
        String reviewer = review.getUser().getDisplayName();
        render(book, author, reviewer);
    }
}
```

If associations are unloaded and each step fires separate queries:

```text
1 query fetching Books
+ queries loading Authors
+ queries loading Reviews per Book
+ queries loading Users per Review
--------------------------------
Can grow sharply with multi-level graph size.
```

That is not just a single N+1. There can be **multiple nested N+1 chains**.

For example, 100 Books, each with 10 Reviews:

- 1 query fetching Books.
- Up to 100 queries fetching Reviews without batching.
- Up to 1,000 queries fetching Users if each Review has a distinct uncached User.
- Plus Author queries if unloaded.

SQL counts can reach the thousands. When spotting one N+1, keep looking at **which associations are accessed inside the second/third loops** rather than fixing one join and stopping.

## 7. N+1 does not necessarily reside in repository code

Common places causing lazy traversal:

- Service mapping entities to DTOs.
- Controller building responses.
- JSON serializer invoking getters.
- Template engine rendering views.
- Application-written `toString()`, `equals()`, `hashCode()`.
- Debug-logging entire object graphs.
- Validation or business rules iterating collections.
- GraphQL resolvers reading individual fields.
- Mapping libraries automatically accessing nested properties.
- Unit-of-work logic summing totals/checking state after queries.
- Debugger/IDE displaying properties by calling getters (config-dependent).

Example:

```java
public record BookDto(Long id, String title, String authorName) {}

public BookDto map(Book book) {
    return new BookDto(
        book.getId(),
        book.getTitle(),
        book.getAuthor().getName()
    );
}
```

The repository may run only one SELECT for Books. Yet:

```java
books.stream().map(this::map).toList();
```

triggers extra SELECTs to Authors. Measuring only the repository method without measuring DTO mapping misses the N+1.

## 8. Persistence context and caching can mask N+1

Suppose 100 Books point to the same Author:

```text
Book 1 ─┐
Book 2 ─┤
...     ├── Author A
Book100 ┘
```

When Book 1 is accessed, Author A is loaded. Subsequent Books can use the same managed instance of Author A in the persistence context, needing no 99 extra SQL SELECTs.

Result can be:

```text
1 SELECT Books + 1 SELECT Author
```

Lazy access still happened, yet did not become a heavy N+1 on this fixture.

If a test has only one shared Author, it easily **passes falsely**.

### A better fixture

Create at least:

- N Books with **N distinct Authors**.
- A few Books sharing an Author to observe the identity map.
- Books with varying numbers of Reviews.
- A few Books with zero Reviews.
- Associations unloaded in the test persistence context.

After seeding data, **commit and close the EntityManager**, then run the test with a fresh persistence context so it does not reuse state loaded during seeding.

### Second-level cache

A shared cache can reduce queries on the second run without proving the issue is solved. If SQL logs differ between initial and repeat runs, check:

- Does the first-level context still hold data?
- Is the second-level cache already warm?
- Is query cache enabled?
- Did the test intentionally reset/evict caches?
- Does it match the production cache policy?

**A tiny fixture, a warm context, and a single run are usually insufficient to detect N+1.**

## 9. How to observe SQL in practice?

The simplest way is enabling SQL logging on the JPA provider/ORM and running a use case.

With Hibernate, familiar settings include:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
hibernate.generate_statistics=true
```

In a Spring Boot app using Hibernate, configure SQL and binding loggers for your framework/provider version—for instance, Hibernate 6 typically uses:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

These settings are **provider/version-specific**, not standard properties across all JPA implementations. Do not enable tracing bind values containing sensitive data in production.

### Typical symptoms

1. One primary SELECT fetching the root list.
2. Many near-identical SELECTs differing only in `WHERE author_id = ?` or `WHERE book_id = ?`.
3. SELECT count grows as page size or root record count grows.
4. Secondary SELECTs appear after code begins invoking association getters.
5. Each DB query is individually fast, yet total round-trips are large.

Example:

```sql
SELECT b.id, b.title, b.author_id FROM books b LIMIT 100;

SELECT a.id, a.name FROM authors a WHERE a.id = 11;
SELECT a.id, a.name FROM authors a WHERE a.id = 12;
SELECT a.id, a.name FROM authors a WHERE a.id = 13;
...
```

Also note: N+1 causes much steeper latency when the DB sits on a separate host/network zone, even if each query takes only a few milliseconds. Network latency, connection usage, and ORM hydration accumulate substantially.

## 10. Counting statements with statistics instead of eyeballing

If the project uses Hibernate, you can use JDBC access statistics such as:

```java
SessionFactory sessionFactory = emf.unwrap(SessionFactory.class);
Statistics statistics = sessionFactory.getStatistics();

statistics.setStatisticsEnabled(true);
statistics.clear();

runBusinessUseCase();

long statements = statistics.getPrepareStatementCount();
System.out.println("Prepared statements: " + statements);
```

This is a **Hibernate API extension** (`org.hibernate.SessionFactory` and `org.hibernate.stat.Statistics`), not part of standard `jakarta.persistence`. Examples require matching Hibernate imports and properly managed transactions/contexts.

Notes:

- `getPrepareStatementCount()` is Hibernate's prepared-statement counter, not an automatic classifier of "N+1 SELECTs."
- Other operations in the same session/factory can affect the number.
- Running parallel tests on the same `SessionFactory` can skew statistics.
- Fixture setup, flushes, and unrelated queries must be excluded from the measurement window.
- Provider caches and batching alter statement counts.
- To count exact SQL SELECTs, use a datasource proxy/test instrumentation scoped to the transaction.

Metrics are useful evidence, yet must be tied to **actual code paths and queries**.

## 11. Comparing as N varies to spot trends

Stronger than counting at one fixture size is running the use case at different sizes:

| Book count | Root queries | Secondary queries if each Book has a distinct Author, no batching/cache | Approximate total |
| ---: | ---: | ---: | ---: |
| 5 | 1 | 5 | 6 |
| 20 | 1 | 20 | 21 |
| 50 | 1 | 50 | 51 |
| 100 | 1 | 100 | 101 |

This is an **unoptimized illustrative scenario**, not numbers every provider must emit.

If query counts grow nearly linearly with Book count, that is an N+1 signal. If only 1–3 queries run even as N grows from 10 to 100, fetch plans/batching/projections are likely bounding round-trips effectively.

### Do not confuse one huge query's cost with having no problem

A `JOIN FETCH` can drop query count to 1 while making the result set enormous due to collection row duplication. Optimizing query count alone **without measuring row count/bandwidth/memory** can also yield poor performance.

Watch simultaneously:

- Round-trip count.
- DB rows returned.
- Execution time.
- Data bytes and object allocations.
- Entities/collections loaded.
- Transaction duration and connection hold time.

---

## 12. Solution 1: JOIN FETCH a to-one association

If Author is always needed when displaying Books, JPQL can express the fetch plan right in the query:

```java
List<Book> books = em.createQuery(
    "SELECT b FROM Book b " +
    "JOIN FETCH b.author " +
    "ORDER BY b.id",
    Book.class
).getResultList();

for (Book book : books) {
    System.out.println(book.getAuthor().getName());
}
```

Meaning:

- `JOIN` links the table/association.
- `FETCH` requests loading the association as part of the fetch plan.
- The provider can use a suitable SQL join to load Book and Author.

For many-to-one/one-to-one, fetch joins are often an effective way to avoid N+1 when most root records need the same association.

### When to use LEFT JOIN FETCH?

If `Book.author` is an optional association:

```java
"SELECT b FROM Book b LEFT JOIN FETCH b.author"
```

can preserve Books even without an Author (subject to WHERE). With inner `JOIN FETCH`, Books missing an Author can be dropped from results; choose the right business semantics.

### Filter conditions and fetch joins

`JOIN FETCH` is not a substitute for all filter conditions. When filtering by Author, you can use a regular JOIN for the predicate and separate the fetch plan. Test generated SQL, especially avoiding redundant joins.

### Do not fetch every relationship just because you can

If a screen only needs title/price, fetching Author is redundant data. Fetch plans should match **the specific use case**.

## 13. Solution 2: LEFT JOIN FETCH collection, but watch row duplication

Query:

```java
List<Book> books = em.createQuery(
    "SELECT DISTINCT b FROM Book b " +
    "LEFT JOIN FETCH b.reviews " +
    "ORDER BY b.id",
    Book.class
).getResultList();
```

Goal: load Reviews together with Books, avoiding a separate Reviews SELECT per Book.

Yet with one-to-many:

```text
Book A has 20 Reviews
Book B has 10 Reviews
Book C has  0 Reviews
```

the SQL join may return about 31 rows despite only 3 root Books (`LEFT JOIN` emits a row for Book C with 0 Reviews). If Books have 100 Reviews, SQL row counts can be huge.

### Does DISTINCT eliminate all costs?

`SELECT DISTINCT b` in JPQL expresses deduplicating root results per provider semantics, yet does not necessarily shrink physical DB rows sent over the wire when collection columns differ.

Do not conclude "adding DISTINCT makes collection JOIN FETCH always fast."

### Pagination + collection fetch join

Hazardous code:

```java
em.createQuery(
    "SELECT b FROM Book b " +
    "LEFT JOIN FETCH b.reviews ORDER BY b.id",
    Book.class
).setMaxResults(20)
 .getResultList();
```

Because each Book can multiply into multiple SQL rows, the provider cannot reliably limit to 20 root Books using an SQL LIMIT over the joined result. Some providers paginate in memory, warn, or reject depending on config/version.

When paginating root entities, you usually need **two-phase pagination**: fetch page IDs first, then fetch collections for those exact IDs.

## 14. Solution 3: EntityGraph per use case

JPA supports `EntityGraph` to describe attributes needing loading without writing FETCH JOIN directly in JPQL.

Example:

```java
EntityGraph<Book> graph = em.createEntityGraph(Book.class);
graph.addAttributeNodes("author");

TypedQuery<Book> query = em.createQuery(
    "SELECT b FROM Book b ORDER BY b.id",
    Book.class
);

query.setHint("jakarta.persistence.fetchgraph", graph);

List<Book> books = query.getResultList();
```

Older JPA uses `javax.persistence.fetchgraph`. Choose the hint namespace matching your Jakarta/JPA version.

### Fetch graph vs. load graph

- **`fetchgraph`**: expresses attributes to load eagerly per graph; details on defaults/primary-key/version and spec rules should be checked per version.
- **`loadgraph`**: attributes in the graph are requested to load; remaining attributes follow the entity's default fetch mapping.

Example:

```java
query.setHint("jakarta.persistence.loadgraph", graph);
```

In practice, providers may still load eager associations outside the graph due to spec rules/implementation behavior; do not trust a graph to strictly prevent all other data loads.

### Does EntityGraph guarantee one SQL?

No. EntityGraph expresses **fetch needs**, while the provider chooses joins/batches/secondary selects. It can resolve N+1 in a specific use case, yet query counts must be measured.

### Named EntityGraph

Can be declared on the entity:

```java
@NamedEntityGraph(
    name = "Book.withAuthor",
    attributeNodes = @NamedAttributeNode("author")
)
@Entity
public class Book {
    // ...
}
```

Then retrieve via `em.getEntityGraph("Book.withAuthor")`.

Named graphs help when multiple queries need the same fetch shape without repeating `JOIN FETCH` in JPQL.

## 15. Spring Data JPA: @EntityGraph is not a standard JPA annotation

If using Spring Data JPA:

```java
public interface BookRepository
        extends JpaRepository<Book, Long> {

    @EntityGraph(attributePaths = "author")
    @Query("SELECT b FROM Book b ORDER BY b.id")
    List<Book> findAllWithAuthor();
}
```

`@EntityGraph` on a repository is a **Spring Data JPA** convenience, not the same annotation role as standard `@NamedEntityGraph` declared on JPA entities.

It can translate fetch requirements into query hints and avoid N+1 when mapping Books to DTOs with Author names.

Still, with `Pageable` results or collection graphs, evaluate count queries, join multiplication, memory, and actual SQL. Adding an annotation does not optimize every access pattern automatically.

## 16. Solution 4: DTO projection — avoid creating unnecessary graphs

If the response only needs:

```json
{
  "id": 101,
  "title": "JPA Basics",
  "authorName": "An"
}
```

there is no need to load `Book` and access `book.author`.

Define DTO:

```java
public record BookCard(
    Long id,
    String title,
    String authorName
) {}
```

JPQL constructor projection:

```java
List<BookCard> cards = em.createQuery(
    "SELECT NEW com.example.dto.BookCard(" +
    "b.id, b.title, a.name) " +
    "FROM Book b JOIN b.author a " +
    "ORDER BY b.id",
    BookCard.class
).getResultList();
```

In one query, the database returns only the columns needed for each `BookCard`, rather than constructing a managed Book/Author graph and calling getters in a loop.

Benefits:

- Reduces managed entity hydration for read-only views.
- Avoids lazy association traversal in mappers.
- DTOs are decoupled from the persistence context.
- Easy to control selected columns and API payloads.
- Can combine with `setFirstResult`/`setMaxResults` when appropriate.

However, if the DTO holds a list of Reviews per Book, simple constructor projections cannot aggregate collections automatically. In that case, run two queries by batch IDs and merge in memory, or use appropriate DB aggregation.

### Push needed data into the query

Code with N+1:

```java
books.stream()
    .map(b -> new BookCard(
        b.getId(),
        b.getTitle(),
        b.getAuthor().getName()
    ))
    .toList();
```

Code explicitly selecting values:

```java
SELECT NEW ...BookCard(b.id, b.title, b.author.name)
FROM Book b
```

In the DTO approach, the provider can construct an SQL join to retrieve the author name per mapping instead of creating Author lazy proxies and accessing them post-query.

## 17. Solution 5: provider-specific batch fetching

When collection fetch joins are unwanted or impossible, some providers support batch-fetching lazy associations.

With Hibernate, you may see:

```properties
hibernate.default_batch_fetch_size=32
```

or the extension annotation:

```java
@BatchSize(size = 32)
@OneToMany(mappedBy = "book")
private List<Review> reviews;
```

`@BatchSize` is **Hibernate-specific**, not a standard JPA annotation. Support for entities/collections, SQL counts, caching interactions, and batching details depend on provider/version.

Idea:

```text
Without batching:
  SELECT reviews WHERE book_id = 1
  SELECT reviews WHERE book_id = 2
  ...
  SELECT reviews WHERE book_id = 100

Batch size 32 (illustrative):
  SELECT reviews WHERE book_id IN (1, 2, ..., 32)
  SELECT reviews WHERE book_id IN (33, ..., 64)
  SELECT reviews WHERE book_id IN (65, ..., 96)
  SELECT reviews WHERE book_id IN (97, ..., 100)
```

Secondary SELECTs can drop substantially, though not guaranteed to be strictly 4 statements if the provider picks another strategy.

### Trade-offs

- Batch fetching may load associations not immediately needed.
- Large IN clauses hit SQL parameter limits in some databases.
- Overly large batch sizes cause large data/object allocations.
- Caching and varying target counts alter results.
- Not a good substitute for a DTO projection needing only a few columns.

Batch fetching is a tuning tool to measure, not an always-right fix for every association.

## 18. Subselect fetching and other extensions

Some Hibernate mappings support subselect fetching for collections. The idea is that when one collection in a parent group is initialized, the provider loads other collections in the group using a subselect instead of individual `book_id` queries.

Pros: can reduce N+1. Cons:

- Depends on Hibernate.
- SQL can load many collection rows at once.
- Memory cost depends on parent/child set sizes.
- Sensitive to complex parent filtering/pagination.

Therefore, if using `@Fetch(FetchMode.SUBSELECT)` or similar APIs, document the provider dependency and test the exact access pattern. Do not treat it in docs/projects as a portable Jakarta Persistence standard setting.

## 19. Do not always solve by changing LAZY to EAGER

Suppose N+1 appears when calling `book.getAuthor().getName()`. A common reaction is:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Author author;
```

However:

1. EAGER does not guarantee a single SQL JOIN.
2. Every use case loading Book may be forced to load Author, even where unused.
3. A graph with many EAGER associations easily spawns complex secondary selects.
4. Multiple EAGER collections can make payloads huge.
5. Static mappings cannot express differing needs across API endpoints.

If an application has two use cases:

- Book list page needing only title and price.
- Detail page needing Author and Reviews.

then a single global EAGER mapping is rarely optimal.

**A good strategy is sensible lazy defaults combined with per-query/use-case fetch plans, verified by measuring actual SQL.**

## 20. Not every case needs fetching the whole collection

A list page may need only:

```text
Book.title + Review count
```

Loading all Reviews just to call `getReviews().size()` can waste lots of data.

An aggregate query:

```java
List<Object[]> rows = em.createQuery(
    "SELECT b.id, b.title, COUNT(r) " +
    "FROM Book b LEFT JOIN b.reviews r " +
    "GROUP BY b.id, b.title " +
    "ORDER BY b.id",
    Object[].class
).getResultList();
```

or a DTO projection with `COUNT`:

```java
public record BookReviewCount(
    Long id,
    String title,
    Long reviewCount
) {}

List<BookReviewCount> cards = em.createQuery(
    "SELECT NEW com.example.dto.BookReviewCount(" +
    "b.id, b.title, COUNT(r)) " +
    "FROM Book b LEFT JOIN b.reviews r " +
    "GROUP BY b.id, b.title " +
    "ORDER BY b.id",
    BookReviewCount.class
).getResultList();
```

This avoids N initializations of `reviews` and avoids loading Review objects.

Check grouping/dialect and performance. If the catalog has 100,000 Books, proper pagination and indexing are still needed.

**Optimization is not only loading associations faster, but also skipping association loads when only a DB calculation is needed.**

## 21. Paginating root IDs then batch-fetching associations

A classic problem: wanting a page of 20 Books with Reviews, while collection fetch joins do not paginate cleanly.

A two-step strategy:

### Step 1: fetch IDs for the page

```java
List<Long> ids = em.createQuery(
    "SELECT b.id FROM Book b " +
    "WHERE b.price >= :minPrice " +
    "ORDER BY b.id",
    Long.class
).setParameter("minPrice", new BigDecimal("100000"))
 .setFirstResult(page * size)
 .setMaxResults(size)
 .getResultList();
```

### Step 2: fetch Books and Reviews for those IDs

```java
List<Book> books = ids.isEmpty()
    ? List.of()
    : em.createQuery(
        "SELECT DISTINCT b FROM Book b " +
        "LEFT JOIN FETCH b.reviews " +
        "WHERE b.id IN :ids",
        Book.class
      ).setParameter("ids", ids)
       .getResultList();
```

### Step 3: restore page order

Do not assume the second query returns results in the exact order of `ids` in the Java list. Build an ID map and reorder:

```java
Map<Long, Book> byId = books.stream()
    .collect(Collectors.toMap(Book::getId, Function.identity()));

List<Book> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
```

If filters/versions/permissions change between the two steps, some IDs may no longer match; the application must define a consistency policy.

### Trade-offs

- Usually needs two SQLs, yet query counts stay stable per page.
- Can still multiply SQL rows by Review count.
- Must handle ordering, duplicates, and empty ID lists.
- If multiple collections are needed, avoid fetching multiple bags concurrently on Hibernate without understanding provider limits.
- Under concurrent writes, apply snapshot/isolation rules or accept eventual consistency on display screens.

This approach to N+1 and pagination is usually far better than fetching the entire graph and slicing pages in Java.

## 22. N+1 when using Spring Data repositories

A repository has:

```java
Page<Book> findByPublishedTrue(Pageable pageable);
```

The page data query may load only Books. Service:

```java
Page<BookCard> cards = page.map(book ->
    new BookCard(
        book.getId(),
        book.getTitle(),
        book.getAuthor().getName()
    )
);
```

can produce N+1 across the Books on the page.

This can be resolved with:

- Repository method using `@EntityGraph(attributePaths = "author")`.
- JPQL constructor projection straight to `BookCard`.
- JPQL to-one fetch join with appropriate pagination.
- Spring Data projections per framework capabilities.
- Batch fetching if multi-use-case graph needs exist.

**A `Page<Book>` does not automatically ensure efficient association access**, even when page size is 20. 20 + 1 queries per request is still heavy under high traffic.

## 23. N+1 in GraphQL resolvers

GraphQL has a classic case:

```text
Query: books { id title author { name } }
```

If the `books` resolver returns 100 Books and the `author` resolver calls the repository to fetch Author per Book:

```text
1 query fetching Books
100 calls/loads for Authors
```

Even without lazy JPA associations, resolver structure alone can create application-layer N+1.

Solutions:

- Batch loader / DataLoader collecting author IDs and querying via `IN`.
- Projection query loading the exact needed graph fields.
- EntityGraph/fetch join if resolvers and JPA persistence context align.
- Per-request caching to avoid refetching the same author.

N+1 is an **access pattern**, so it can appear in GraphQL, REST DTO mapping, server-side rendering, or batch services—not just a `book.getAuthor()` loop.

## 24. JSON serialization can cause N+1 and LazyInitializationException

Example controller returning entities directly:

```java
@GetMapping("/books")
public List<Book> books() {
    return bookRepository.findAll();
}
```

The JSON serializer may call:

```java
book.getAuthor().getName();
book.getReviews();
```

to serialize nested fields. If the persistence context is still open, it can trigger N+1. If the context has closed, it can hit a lazy-loading exception (provider-dependent).

Two issues to distinguish:

- **N+1:** context exists and loads succeed, yet SQL counts explode.
- **`LazyInitializationException`:** association is unloaded, yet the required context/session has closed.

The fix is not always keeping the context open longer so the serializer loads the whole graph itself. A safer design is **building use-case-defined DTOs** inside a transaction using controlled projections/fetch plans, then returning DTOs.

If the application uses Open Session in View, lazy loading can occur during rendering and hide N+1. Therefore, measure full HTTP requests and consider disabling/clearly documenting the policy in operations.

## 25. Where can an ORM getter generate SQL?

Not every getter emits SQL:

```java
book.getTitle();                 // Already-loaded basic field: usually no SQL.
book.getAuthor();                // May return a lazy proxy, no SQL yet.
book.getAuthor().getId();        // Some provider proxies return ID without SQL.
book.getAuthor().getName();      // May initialize proxy → SELECT.
book.getReviews();               // May return a persistent collection wrapper.
book.getReviews().size();        // May initialize/count → SELECT.
book.getReviews().iterator();    // May load collection → SELECT.
```

The "may" qualifiers are intentional: laziness depth, bytecode enhancement, query plans, caching, and access patterns vary by provider.

The reliable way to detect:

1. Seed DB fixtures.
2. Use a fresh context and clear caches per test goal.
3. Enable SQL capture.
4. Measure right after `getResultList()`.
5. Measure after each getter/mapper/render step.
6. Compare statement counts.

Do not guess solely from getter names.

## 26. Integration tests for N+1 scenarios

A test suite wants to prove an optimized query method does not scale SELECTs with Book count.

A JUnit idea:

```java
@Test
void bookCardsShouldNotFetchOneAuthorPerBook() {
    seedBooksWithDistinctAuthors(30);

    entityManager.clear();
    statistics.clear();

    List<BookCard> cards = bookReportRepository.findCards();

    assertEquals(30, cards.size());

    long statements = statistics.getPrepareStatementCount();

    assertTrue(statements <= 3,
        "Unexpected statement count: " + statements);
}
```

Here:

- `seedBooksWithDistinctAuthors`, `statistics`, and repository are assumed fixtures/harness.
- When using Hibernate Statistics, ensure no concurrent test/operation increments counters during the measurement window.
- Threshold `<= 3` is an **example performance contract** for a specific approach, not a JPA standard.
- The test must seed and commit first, then use a fresh persistence context; `clear` alone does not clear the second-level cache.
- Run at least one test against a real provider/database.

An even stronger test: run the same use case at N=5 and N=30 and compare SQL counts against the expected query plan. If queries jump by ~25 when N grows by 25, N+1 is likely.

### Testing strictly one query is not enough

`assertEquals(1, statements)` can be overly rigid if a sound solution uses 2–3 batched queries. The goal is catching regressions in **query-count slope as N increases**, not forcing every solution into "strictly one SELECT."

## 27. Isolating caches and fixtures for N+1 tests

A fixture with a shared Author helps test the identity map, yet is **insufficient** to trigger to-one N+1:

```text
30 Books → 1 Author
```

If the provider SELECTs Author only once, the test passes even though the code still relies on lazy loading.

A well-differentiated fixture:

```text
Book 1  → Author 1
Book 2  → Author 2
...
Book 30 → Author 30
```

If testing Reviews:

```text
Book 1  → 2 Reviews
Book 2  → 0 Reviews
Book 3  → 5 Reviews
...
Book 30 → 1 Review
```

Notes:

- Seed in a separate transaction and commit.
- Close the setup EntityManager.
- Open a fresh test EntityManager.
- For a "cold cache," explicitly disable/evict shared caches or use an isolated factory/database.
- Do not run tests measuring global `SessionFactory` statistics in parallel.
- Ensure the test executes **full DTO mapping**, not merely calling the repository to return entities.

## 28. Profiling the API before and after fixing

When fixing N+1, measure:

| Metric | Before | After |
| --- | --- | --- |
| Books per page | 50 | 50 |
| SELECT count | Potentially 51 | E.g., 1 or 2 |
| Total SQL rows | 50 Books + 50 Authors | Potentially 50 joined rows |
| DB round-trips | High | Low |
| Memory | Depends on managed graph | Depends on fetch/projection |
| Response time | Measured live | Measured live |

"Before/after" numbers must be measured on your system; do not use illustrative examples as benchmark results.

### Do not overlook row counts when joining collections

If fetching all Reviews via a join:

- SQL SELECTs may be just one.
- Yet 50 Books × an average of 100 Reviews can produce 5,000 rows.
- Java must hydrate/assemble the object graph.
- If the web page only needs Book title and review count, the query still loads far too much.

N+1 is one of several anti-patterns to detect; solutions must balance query count, data volume, and use-case needs.

## 29. When does EAGER still create N+1?

Example:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Author author;
```

Then:

```java
em.createQuery("SELECT b FROM Book b", Book.class)
  .getResultList();
```

The provider may load Books in one SQL statement and Authors via secondary SELECTs to guarantee eager state. This often stays invisible inside Java business loops because secondary queries happen right during result materialization.

Therefore, when SQL logs show many Author SELECTs even though code never calls getters, inspect:

- Default or explicit EAGER mappings.
- EntityGraph/loadgraph.
- JPQL queries without fetch joins.
- Caches/identity maps.
- Entity mappings nesting eager associations.
- Provider fetch plans.

**EAGER specifies when state must be ready, not an implementation guarantee of a single SQL statement.**

## 30. When can batch fetching not save you?

Batch fetching works when the provider knows a group of pending proxies/collections of the same type need loading and can bundle keys into a batch query. It cannot automatically solve every case:

- Opening a new EntityManager per Book and closing it immediately.
- Queries running outside the batch/session scope the provider can group.
- Custom repository queries invoked once per item in a loop.
- GraphQL resolvers sending N HTTP requests to another microservice.
- Collections to process that are huge, even with fewer queries.
- Database IN-list/parameter limits.
- Constantly changing cache/query shapes.

If code does:

```java
for (Long bookId : ids) {
    try (EntityManager em = emf.createEntityManager()) {
        Book book = em.find(Book.class, bookId);
        process(book.getAuthor().getName());
    }
}
```

then each iteration has a separate context, with no large group of managed proxies for the ORM to batch-fetch effectively. You must **design queries around batch IDs** instead of just toggling a setting.

## 31. Avoiding N+1 in update operations

N+1 is not limited to read screens. A batch job:

```java
for (Long bookId : ids) {
    Book book = em.find(Book.class, bookId);
    book.changePrice(calculateNewPrice(book));
}
```

can produce N SELECTs to load Books, followed by N UPDATEs on flush. This is a multi-round-trip problem, though distinct from classic association N+1.

You can improve it via:

- SELECTing Books by `IN` or range in batches.
- Bulk JPQL UPDATEs if business semantics allow and per-entity lifecycles are unneeded.
- JDBC batch write configuration.
- Projections fetching only data needed for calculation.
- Bounding persistence context and transaction sizes.

If `calculateNewPrice` also reads `book.author` or `book.reviews`, association N+1 compounds it. Look at the whole traversal, not just the `find` call.

### Do not choose bulk DML indiscriminately

Bulk JPQL/native UPDATEs bypass standard managed-entity lifecycle/callback/optimistic-locking behaviors. If business logic relies on them, keep per-entity updates while improving loading and batching.

## 32. A diagnostic workflow you can apply immediately

When suspecting N+1, follow these steps:

1. **Define the use case:** what does the list/detail/export/batch do, and what data does it need?
2. **Record the root query entry point:** JPQL, Criteria, repository, or GraphQL resolver.
3. **Identify the accessed object graph:** Author, Reviews, User, Publisher, Address...
4. **Enable SQL capture and appropriate statistics.**
5. **Create a sufficiently large fixture with distinct associations**, seed and commit before measuring.
6. **Use a fresh context and control caching.**
7. **Record SQL counts before and after accessing each association**, not just `getResultList()` timing.
8. **Increase N** to see whether query count scales with N.
9. **Isolate the association causing secondary SELECTs.**
10. **Pick a purposeful fetch plan:** to-one fetch join, entity graph, DTO projection, batch fetching, or two-step pagination.
11. **Re-measure** SQL counts, rows, memory, and latency.
12. **Add a regression integration test** with differentiated fixtures and suitable thresholds.
13. **Evaluate the transaction/serialization layer too** so N+1 does not merely shift elsewhere.
14. **Do not optimize entity mappings globally** when only one use case needs part of the graph.
15. **Document query shapes and fetch assumptions** so future refactors do not regress.

## 33. Common mistakes

### Mistake 1: Counting SQL only on the repository method

Mappers or serializers are often where lazy loading actually occurs. Measure the entire business request.

### Mistake 2: Using one shared Author for 100 Books in tests

First-level caching can reduce it to a single secondary SELECT. Use multiple distinct Authors to test scaling trends.

### Mistake 3: Switching every association to EAGER

Can increase over-fetching and still trigger secondary SELECTs. Use per-use-case fetch plans.

### Mistake 4: Fetch-joining all collections

Can cause row multiplication, heavy memory usage, or provider limits like multiple bag collections. Pick strategies matching the graph.

### Mistake 5: Assuming `@EntityGraph` guarantees one SQL statement

Entity graphs describe fetch needs; providers choose the loading mechanism. Measure actual SQL.

### Mistake 6: Calling `getReviews().size()` assuming zero queries

Lazy persistent collections may need a SELECT or COUNT. Check SQL logs.

### Mistake 7: Measuring on a context that already loaded data

Fails to reproduce cold-cache behavior. Seed/commit and test in a separate context.

### Mistake 8: Looking only at SQL counts, ignoring row counts

A collection fetch join may run fewer SQLs yet return huge row counts. Measure data volume and memory.

### Mistake 9: Returning entities directly as JSON

Serializers traverse graphs uncontrollably, causing N+1 or lazy-init errors. Return DTOs.

### Mistake 10: Thinking N+1 only happens with LAZY

EAGER can also use secondary SELECTs and issue many SQL statements.

### Mistake 11: Abusing parallel streams over managed entities

EntityManager is not thread-safe; parallel traversal can fail or degrade performance.

### Mistake 12: Enabling batch fetching while using a separate EntityManager per item

The provider lacks a shared context to group proxies/collections. Design suitable batch queries/contexts.

### Mistake 13: Using `Pageable` + collection fetch join without watching SQL

The provider may paginate in memory or emit warnings. Use two-step pagination when needed.

### Mistake 14: Warm caches making tests pass

First production runs still hit N+1. Test both cold-cache and warm-cache scenarios as needed.

### Mistake 15: Treating `SQL = 1` as an absolute quality metric

Two batched queries can outperform one join query returning millions of rows. Set thresholds reflecting the use case.

## 34. Practice exercises

### Exercise 1: Basic N+1 counting

A query returns 40 Books, each with a distinct Author, no caching/batching. Then `book.getAuthor().getName()` is called for each Book.

**Question:** How many SELECTs can run?

**Answer:** One SELECT for Books plus up to 40 SELECTs for Authors—about 41 under the stated assumptions.

### Exercise 2: Multiple Books sharing an Author

40 Books with the same Author, inside the same persistence context.

**Question:** Must there be 41 SELECTs?

**Answer:** No. The identity map/cache can load the Author only once. That is why fixtures should include multiple distinct Authors.

### Exercise 3: Is EAGER enough?

`@ManyToOne(fetch = EAGER)` on `Book.author`.

**Question:** Does this guarantee a single SELECT JOIN?

**Answer:** No. EAGER does not dictate SQL counts; the provider may use secondary selects.

### Exercise 4: Lazy collection

`for (Book b : books) { b.getReviews().size(); }`

**Question:** Why can this cause N+1?

**Answer:** Each Book has an uninitialized lazy collection, and the provider may have to run a separate Reviews SELECT/COUNT per Book.

### Exercise 5: Modifying a to-one query

**Requirement:** Return Books and Author names with fewer secondary SELECTs.

**Suggested answer:** Use `SELECT b FROM Book b JOIN FETCH b.author` when a managed Book/Author graph is needed; or DTO projection `SELECT NEW ...BookCard(b.id,b.title,a.name) FROM Book b JOIN b.author a` when only display data is needed.

### Exercise 6: Page of 20 Books with Reviews

**Question:** Why should you avoid `LEFT JOIN FETCH b.reviews` with `setMaxResults(20)` by default?

**Answer:** Collection joins multiply SQL rows; the provider may paginate in memory or not behave as expected. Page IDs first, then batch-fetch associations.

### Exercise 7: Logs show no N+1 in the repository

The repository returns `List<Book>` with one SELECT; the API response is slow and logs show many Author SELECTs afterward.

**Answer:** Check the DTO mapper or JSON serializer accessing `getAuthor()`. N+1 happens during traversal outside the repository.

### Exercise 8: Counting Reviews

A page needs only the Review count per Book.

**Question:** Should all Reviews be loaded?

**Answer:** Usually no. Use an aggregate `COUNT(r)` query grouped by Book ID or batch aggregation to reduce data.

### Exercise 9: BatchSize 32

100 Books have lazy Review collections and provider batch fetching supports batch size 32.

**Question:** What optimization behavior can be expected?

**Answer:** Multiple collection loads can be grouped into a few SELECTs with `IN`/subselect instead of 100 individual SELECTs. Exact counts must be measured; strictly 4 is not guaranteed across all providers.

### Exercise 10: Regression test

**Requirement:** Design a fixture strong enough to catch to-one N+1.

**Suggested answer:** Seed 30 Books with 30 Authors, commit and close context, run query in a fresh context, measure SQL through full mapping/serialization; compare against a smaller N fixture; assert query count does not grow nearly linearly with N.

### Exercise 11: GraphQL resolver

Each Book resolver calls `findAuthorById`.

**Question:** Does the problem depend on the LAZY annotation?

**Answer:** No. N+1 can occur at the resolver/service layer due to per-item repeated queries. Batch loaders or query projections are suitable.

### Exercise 12: Single-query join fetch yet slow

One Book has 50,000 Reviews; the query fetch-joins all Reviews.

**Question:** Why is it still slow despite running only one SELECT?

**Answer:** SQL row count, bandwidth, hydration, and memory can be enormous. Optimize with projections, pagination, or fetching only needed data.

## 35. Fetch plan evaluation checklist

Before concluding N+1 is solved, confirm:

1. Which associations does the use case actually access?
2. Did you measure the entire request/mapper/serializer?
3. Are repeated secondary SELECTs firing with differing PK/FK filters?
4. Does SELECT count grow with N?
5. Does the fixture have enough distinct Authors/targets?
6. Is the test persistence context fresh and second-level cache controlled?
7. Are default EAGER mappings generating secondary SELECTs?
8. Is `JOIN FETCH` needed for to-one associations?
9. Are collection fetch joins multiplying rows?
10. Is pagination executing in memory?
11. Would a DTO projection fit better than an entity graph?
12. Can an aggregate query replace loading the collection?
13. Does EntityGraph load only needed attributes?
14. Is batch fetching actually active on the provider in use?
15. Are multiple EntityManagers preventing batching?
16. Is N+1 hiding inside GraphQL resolvers or JSON serialization?
17. Is there multi-level N+1 across Book, Review, and User?
18. Are SQL counts, row counts, and latency evaluated together?
19. Is there an N+1 regression test on a sufficiently large fixture?
20. Will the fetch plan hold up as page sizes and production data grow?

## Conclusion

**N+1 in JPA is the consequence of the interaction among root queries, fetch plans, and object graph traversal behavior.** A `SELECT b FROM Book b` statement may execute quickly, yet when mappers, loops, or serializers sequentially invoke `book.getAuthor()` or `book.getReviews()`, the provider may send many extra SELECTs per entity or collection.

N+1 cannot be identified merely by checking `FetchType.LAZY` or `FetchType.EAGER`. EAGER can still use secondary SELECTs; LAZY may generate zero extra SQL if data is already in the context/cache or batch-fetched. Reliable proof comes from **SQL traces, statement counts, and query growth as N increases**, measured across the entire use case.

Depending on needs, choose **fetch joins for needed associations, per-use-case entity graphs, DTO projections when only certain columns are needed, verified batch/subselect fetching, or two-stage pagination for collections**. Do not optimize query count alone at the expense of row multiplication, memory, and transaction duration.

The core lesson is: **whenever code iterates over multiple entities, always ask which getter access might trigger SQL, whether the entire association is needed or just an aggregate value, and whether cost grows with the number of iterated elements.** Answering those questions forms the foundation for systematically identifying and resolving N+1.
