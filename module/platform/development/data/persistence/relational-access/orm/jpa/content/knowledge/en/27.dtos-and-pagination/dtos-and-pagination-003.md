# Reading Multi-Column Results Using Tuple and Explicit Data Types in JPA

In the Java Persistence API (JPA), not every query needs to return an entire entity. An order list page may only need the order number, customer name, status, and total amount. A report may only need the status, order count, and total revenue. Loading full entity graphs for such requirements can force the application to read unnecessary columns, manage many entities, and accidentally trigger secondary queries when accessing relationships.

One alternative is **multi-column projection**: the query selects only the required expressions. With the Jakarta Persistence Criteria API, **`Tuple`** provides a way to read result columns by **alias**, **index**, or the **`TupleElement<T>`** itself, rather than tracking positions in an `Object[]` array.

Basic example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<SalesOrder> order = cq.from(SalesOrder.class);

cq.multiselect(
    order.get("id").alias("orderId"),
    order.get("status").alias("status"),
    order.get("totalAmount").alias("totalAmount")
);

List<Tuple> rows = em.createQuery(cq).getResultList();

for (Tuple row : rows) {
    Long id = row.get("orderId", Long.class);
    OrderStatus status = row.get("status", OrderStatus.class);
    BigDecimal amount = row.get("totalAmount", BigDecimal.class);

    System.out.println(id + " | " + status + " | " + amount);
}
```

Instead of writing `(Long) row[0]`, `(OrderStatus) row[1]`, and `(BigDecimal) row[2]`, you can read by **logical column name** and specify the **expected Java type**. Even so, typed getters **do not automatically convert arbitrary data types**, nor do they eliminate the need for `null` checks, consistent alias design, and verifying provider behavior.

This lesson belongs to the **DTOs and Pagination** chapter of the *Data Persistence Relational Access ORM JPA* module. It focuses on creating and reading multi-column results with `Tuple`, distinguishing `Tuple` from `Object[]` and DTOs, handling aliases/indices/types/nulls, `JOIN`, `GROUP BY`, aggregates, pagination, and common pitfalls.

> Code examples use `jakarta.persistence.*` and `jakarta.persistence.criteria.*`. For older JPA projects, the namespace may be `javax.persistence.*`. Code snippets are presented as standalone examples to integrate into your persistence unit and entity model.

---

## 1. Why Are Multi-Column Results Needed?

Suppose a user opens the "My Orders" page. The API only needs:

- Order ID.
- Order number.
- Status.
- Customer name.
- Total amount.
- Creation date.

If you query `select o from SalesOrder o`, JPA typically loads all persistent attributes of `Order` needed to build the entity. Calling `order.getCustomer().getName()` afterward can trigger lazy loading or require a separate fetch plan.

A projection better matching the intent:

```jpql
select
    o.id,
    o.orderNumber,
    o.status,
    c.name,
    o.totalAmount,
    o.createdAt
from SalesOrder o
join o.customer c
where o.tenantId = :tenant
order by o.createdAt desc, o.id desc
```

This query does not ask for a full `Order` object to mutate and manage its lifecycle; it asks for **six values per result row**.

There are three common representations at the JPA layer:

| Result Form | Example | When Appropriate |
|---|---|---|
| `Object[]` | `row[0]`, `row[1]` | Small/legacy queries where casting and positional coupling are acceptable |
| `Tuple` | `row.get("orderId", Long.class)` | Dynamic Criteria projections, aliased column sets, flexible result handling |
| DTO/record | `new OrderSummary(...)` | Stable contracts between repository and service/API |

**`Tuple` sits between raw value arrays and explicitly structured DTOs.** It enables reading named/typed expressions, though it does not fully replace DTOs in long-term API design.

## 2. Data Model Used Throughout the Lesson

We use `Customer` and `SalesOrder`; an `Order` can have multiple `OrderLine`s to illustrate how `JOIN` causes row multiplication.

```text
           Customer
      +-------------------+
      | id : Long         |
      | name : String     |
      | email : String    |
      +---------+---------+
                |
                | 1:N
                v
           SalesOrder
      +-------------------------+
      | id : Long               |
      | orderNumber : String    |
      | tenantId : String       |
      | status : OrderStatus    |
      | totalAmount : BigDecimal|
      | createdAt : Instant     |
      | customer : Customer     |
      | lines : List<OrderLine> |
      +-----------+-------------+
                  |
                  | 1:N
                  v
             OrderLine
      +-------------------------+
      | id : Long               |
      | sku : String            |
      | quantity : int          |
      | order : SalesOrder      |
      +-------------------------+
```

### 2.1. Customer

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "crm_customer")
public class Customer {

    @Id
    private Long id;

    @Column(name = "display_name", nullable = false)
    private String name;

    @Column(name = "email_address", nullable = false)
    private String email;

    protected Customer() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

### 2.2. SalesOrder

```java
package com.example.shop.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity(name = "SalesOrder")
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    private Long id;

    @Column(name = "order_no", nullable = false)
    private String orderNumber;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected SalesOrder() {
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

Enum:

```java
package com.example.shop.domain;

public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    CANCELLED
}
```

### 2.3. OrderLine

```java
package com.example.shop.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id")
    private SalesOrder order;

    @Column(name = "product_sku", nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {
    }
}
```

Relationships in the example:

- `SalesOrder.customer` is a singular (many-to-one) association.
- `SalesOrder.lines` is a collection (one-to-many).
- `SalesOrder.totalAmount` is `BigDecimal`, not `double`.
- `SalesOrder.createdAt` is `Instant`.
- `SalesOrder.status` is the `OrderStatus` enum stored as a string via `@Enumerated`.

### 2.4. Sample Data

Suppose the database contains:

| ID | Order Number | Customer | Status | Total Amount |
|---:|---|---|---|---:|
| 101 | SO-101 | An | PAID | 250000.00 |
| 102 | SO-102 | Binh | NEW | 80000.00 |
| 103 | SO-103 | An | PAID | 340000.00 |
| 104 | SO-104 | Chi | CANCELLED | 50000.00 |

And:

| Order ID | OrderLine Count |
|---:|---:|
| 101 | 2 |
| 102 | 0 |
| 103 | 3 |
| 104 | 1 |

From here, we can test simple projections, aggregations, and the effects of collection `JOIN`s.

---

## 3. Selecting Multiple Columns in JPQL Usually Returns Object[]

A JPQL query selecting multiple expressions:

```java
List<?> rows = em.createQuery(
    """
    select o.id, o.orderNumber, o.totalAmount
    from SalesOrder o
    order by o.id
    """
).getResultList();

for (Object item : rows) {
    Object[] row = (Object[]) item;

    Long id = (Long) row[0];
    String number = (String) row[1];
    BigDecimal amount = (BigDecimal) row[2];
}
```

Shape of a single row:

```text
Object[]
 +-- [0] Long        -> orderId
 +-- [1] String      -> orderNumber
 +-- [2] BigDecimal  -> totalAmount
```

This is a valid approach for multi-expression results in JPQL. However:

1. You must remember the **position** of each field.
2. Reordering the `SELECT` clause while forgetting to update read indices can cause subtle bugs.
3. Each read usually requires a **manual cast**.
4. Readers of the code cannot immediately tell what `row[2]` means.
5. If two columns have the same type, swapping positions will not trigger `ClassCastException`, yet the data is silently wrong.
6. When results have many optional fields, `Object[]` reading logic becomes hard to maintain.

For instance:

```jpql
select o.orderNumber, c.name
from SalesOrder o join o.customer c
```

Both values are `String`. If code accidentally reads `row[0]` as customer name and `row[1]` as order number, the program runs but displays swapped values.

**`Tuple` clarifies multi-column results using logical selection names, reducing dependence on array indices.**

### 3.1. JPQL and Tuple: The Portable Choice

Some providers support fetching `Tuple` directly from JPQL via specific APIs/overloads or extensions. However, to demonstrate **explicitly building `Tuple` via the Jakarta Persistence Criteria API**, this lesson prioritizes:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
```

This is the standard and well-controlled path for `Tuple` projection in the Criteria API. Do not assume `createQuery(jpql, Tuple.class)` behaves identically across all JPA providers/versions without verifying.

If a JPQL query already has a fixed contract, a **constructor expression** returning a DTO is also standard and often more readable.

## 4. What Is a Tuple?

`Tuple` is an interface in:

```java
import jakarta.persistence.Tuple;
import jakarta.persistence.TupleElement;
```

Each `Tuple` represents **one result row of a multi-selection projection**, providing operations to access values:

| API | Role |
|---|---|
| `tuple.get(int index)` | Retrieves value by position |
| `tuple.get(int index, Class<X> type)` | Retrieves by position and checks type |
| `tuple.get(String alias)` | Retrieves by alias |
| `tuple.get(String alias, Class<X> type)` | Retrieves by alias with expected type |
| `tuple.get(TupleElement<X> element)` | Retrieves by corresponding selection/tuple element |
| `tuple.toArray()` | Converts values to `Object[]` in order |
| `tuple.getElements()` | Inspects metadata of elements in the `Tuple` |

**`Tuple` is not an entity.** It has no `@Id`, cannot be passed to `EntityManager.persist`, and is not dirty-checked like an entity. It is simply a container for result values.

### 4.1. One Tuple Is Not the Entire Result Set

A query returning 100 rows produces a `List<Tuple>` with 100 elements per the result contract, where each `Tuple` is **one row**:

```text
List<Tuple>
  |
  +-- Tuple row 1: orderId, number, amount
  |
  +-- Tuple row 2: orderId, number, amount
  |
  +-- Tuple row 3: orderId, number, amount
  |
  ...
```

Do not use a single `Tuple` to represent the entire dataset.

### 4.2. Tuple Is Not a Map<String, Object>

Although values can be accessed by alias, `Tuple` does not extend `Map` and lacks `Map` operations such as `keySet()`, `put()`, or `remove()`. Nor should you expect mutating elements of a `Tuple` to make JPA update the database.

### 4.3. Tuple Does Not Automatically Have Property Names Without Aliases

A selection may or may not have an explicit alias. Do not rely on provider-generated aliases when reading results by name in long-lived code.

**Rule:** If you intend to read using `tuple.get("orderId", ...)`, explicitly declare `.alias("orderId")` on the corresponding selection.

---

## 5. Creating CriteriaQuery<Tuple> with createTupleQuery()

This is the most direct illustration.

```java
import jakarta.persistence.*;
import jakarta.persistence.criteria.*;
import java.math.BigDecimal;
import java.util.List;

CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<SalesOrder> o = cq.from(SalesOrder.class);

cq.multiselect(
    o.get("id").alias("orderId"),
    o.get("orderNumber").alias("orderNumber"),
    o.get("totalAmount").alias("totalAmount")
);

List<Tuple> results = em.createQuery(cq).getResultList();
```

Explanation:

1. `em.getCriteriaBuilder()` creates the builder.
2. `cb.createTupleQuery()` declares the result type as `Tuple`.
3. `Root<SalesOrder>` represents the source entity in `FROM`.
4. `multiselect(...)` specifies **the expressions to return**.
5. `alias(...)` assigns a logical name to each selection.
6. `em.createQuery(cq)` creates the typed query.
7. `getResultList()` returns `List<Tuple>`.

Reading:

```java
for (Tuple row : results) {
    Long id = row.get("orderId", Long.class);
    String number = row.get("orderNumber", String.class);
    BigDecimal amount =
        row.get("totalAmount", BigDecimal.class);

    System.out.println(
        id + " | " + number + " | " + amount
    );
}
```

### 5.1. createQuery(Tuple.class) vs createTupleQuery()

You can declare it as:

```java
CriteriaQuery<Tuple> cq = cb.createQuery(Tuple.class);
```

However, `cb.createTupleQuery()` makes the intent "multi-selection query returning `Tuple`" clearer and is specifically designed for this use case.

### 5.2. multiselect Forms the SELECT Clause

`cq.multiselect(...)` differs from `cq.where(...)`:

- `multiselect` decides which columns/expressions go into a `Tuple`.
- `where` decides which rows are returned.
- `orderBy` decides the ordering.
- `groupBy` decides the aggregation level.

Example with a filter:

```java
cq.multiselect(
    o.get("id").alias("orderId"),
    o.get("totalAmount").alias("amount")
);

cq.where(
    cb.equal(o.get("status"), OrderStatus.PAID)
);
```

Each resulting `Tuple` holds two values, not all fields of `SalesOrder`.

### 5.3. Using select(cb.tuple(...))

`CriteriaBuilder` can construct a compound `Tuple` selection:

```java
cq.select(
    cb.tuple(
        o.get("id").alias("orderId"),
        o.get("orderNumber").alias("number"),
        o.get("totalAmount").alias("amount")
    )
);
```

Both `cb.tuple(...)` and `cq.multiselect(...)` express multiple selections in a `Tuple`-typed query. Pick one consistent style within a module/repository for maintainability.

Do not attempt to nest a compound tuple selection inside `multiselect` in ways unsupported by the Criteria contract; each selection in `multiselect` should match the desired result shape.

## 6. Reading by Alias: The Most Readable Approach

When querying:

```java
cq.multiselect(
    o.get("id").alias("orderId"),
    o.get("orderNumber").alias("number"),
    o.get("totalAmount").alias("amount")
);
```

you read:

```java
Long id = row.get("orderId", Long.class);
String orderNo = row.get("number", String.class);
BigDecimal amount = row.get("amount", BigDecimal.class);
```

This makes **each selection's semantics explicit**.

### 6.1. Alias Is a Logical Name in the Criteria Result

The expression:

```java
o.get("totalAmount").alias("amount")
```

does not rename the Java field `totalAmount`, does not rename the SQL column `total_amount`, and does not alter the entity mapping.

`"amount"` is solely an alias used to identify that selection in the `Tuple` result.

Four different names can coexist simultaneously:

| Layer | Example |
|---|---|
| Java entity attribute | `totalAmount` |
| SQL column | `total_amount` |
| Criteria Tuple alias | `amount` |
| DTO field / API JSON field | `amount` or `total` |

They can share the same name for clarity, though it is not required.

### 6.2. Reading the Wrong Alias

If a query declares:

```java
o.get("totalAmount").alias("amount")
```

but the service reads:

```java
row.get("total", BigDecimal.class);
```

`"total"` is not a declared alias. `Tuple` may throw `IllegalArgumentException` when the alias is not found.

**Do not** catch alias errors and silently return `null`. That is a contract bug between query construction and result reading.

### 6.3. Aliases Should Be Unique Within the Same Tuple

Do not write:

```java
cq.multiselect(
    o.get("id").alias("value"),
    o.get("totalAmount").alias("value")
);
```

Duplicate explicit aliases among selections in the same compound selection are invalid and may cause the Criteria query to be rejected.

Use clear names:

```java
cq.multiselect(
    o.get("id").alias("orderId"),
    o.get("totalAmount").alias("totalAmount")
);
```

### 6.4. Aliases Stay Stable Across SELECT Reordering

`cq.multiselect(...)` might be reordered during query refactoring/optimization:

```java
cq.multiselect(
    o.get("totalAmount").alias("amount"),
    o.get("id").alias("orderId")
);
```

Code reading by alias:

```java
Long id = row.get("orderId", Long.class);
BigDecimal amount = row.get("amount", BigDecimal.class);
```

still expresses the right intent, whereas `row.get(0)`/`row.get(1)` would break when indices shift.

**The main benefit of aliases is decoupling from `SELECT` order, not eliminating all error types.**

## 7. Reading by Index: Valid but Requires Order Discipline

`Tuple` also supports positional access:

```java
cq.multiselect(
    o.get("id").alias("orderId"),
    o.get("status").alias("status"),
    o.get("totalAmount").alias("amount")
);
```

Reading:

```java
Long id = row.get(0, Long.class);
OrderStatus status = row.get(1, OrderStatus.class);
BigDecimal amount = row.get(2, BigDecimal.class);
```

Indices are **0-based**, matching the declared selection order.

### 7.1. When to Use Indices?

- Writing a generic helper processing `Tuple` by metadata/column order.
- Reading a very small query whose result is consumed right in the same method.
- Interoperating with existing `Object[]`-handling code.
- Iterating dynamically over results with a loop using `getElements()`.

### 7.2. Drawbacks of Indices

`row.get(2, BigDecimal.class)` does not state whether it is total amount or tax. If columns are reordered and two share the same type, the compiler will not catch the logic bug.

Example:

```java
cq.multiselect(
    o.get("orderNumber"),
    o.get("tenantId")
);

String orderNumber = row.get(1, String.class);
```

The code compiles and may run without exception, yet `row.get(1)` is reading **`tenantId`**, not `orderNumber`.

For business code, **prefer aliases or reading via `TupleElement<T>`**.

### 7.3. Out-of-Bounds Index

If a `Tuple` has two selections, calling:

```java
row.get(2);
```

accesses an out-of-range position. JPA may throw `IllegalArgumentException` per the `Tuple` contract, rather than returning `null` as a "missing" value.

## 8. Reading via TupleElement<T>: Tying Results to the Original Selection

`Tuple` has an overload accepting **`TupleElement<X>`** directly:

```java
<X> X get(TupleElement<X> tupleElement);
```

This is a clean approach when query construction and reading happen in the same scope. You keep references to the selection variables.

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<SalesOrder> o = cq.from(SalesOrder.class);

Path<Long> idPath = o.get("id");
Path<String> numberPath = o.get("orderNumber");
Path<BigDecimal> amountPath = o.get("totalAmount");

cq.multiselect(
    idPath.alias("orderId"),
    numberPath.alias("number"),
    amountPath.alias("amount")
);

List<Tuple> rows = em.createQuery(cq).getResultList();

for (Tuple row : rows) {
    Long id = row.get(idPath);
    String number = row.get(numberPath);
    BigDecimal amount = row.get(amountPath);
}
```

Because `Path<T>` is a Criteria API selection/tuple element, the generic type of `idPath` and `amountPath` lets Java infer the result type.

### 8.1. Advantages Over String Aliases

- Avoids repeating the literal `"orderId"` between building and reading.
- Type is inferred from `Path<T>`.
- Results are tied to their selections, making single-method code readable.
- When paired with the static metamodel, type information comes from entity metadata.

### 8.2. Limitations

`TupleElement` must **correspond to the selection inside the resulting `Tuple`**. Do not create a similar `Path` from another `CriteriaQuery` and expect `row.get(newPath)` to work.

Example:

```java
// Wrong assumption: using a Path from query A to read a Tuple returned by query B.
Tuple rowB = ...;
Path<Long> idPathFromQueryA = ...;

Long id = rowB.get(idPathFromQueryA);
```

There is no valid contract for this. Each `Root`/`Path`/`Selection` is bound to the query structure that created it.

### 8.3. Which Approach to Choose?

| Read Method | Pros | Watch-Outs |
|---|---|---|
| `get("amount", BigDecimal.class)` | Expressive, easy to map to DTO | String aliases can still be mistyped |
| `get(2, BigDecimal.class)` | Concise, useful for generic processing | Depends on `SELECT` order |
| `get(amountPath)` | Infers generics from `Selection` | Must retain the query's exact selection |
| `get("amount")` | Flexible | Returns `Object`, needs separate cast/check |

**In a fixed repository method**, reading via typed aliases or retaining the `Selection` is usually the most maintainable choice. For dynamic query builders, you can maintain a list of selection descriptors.

## 9. Typed Getters Check Types, They Are Not General Converters

One advantage of:

```java
BigDecimal amount = row.get("amount", BigDecimal.class);
```

is **stating the expected type explicitly**. If the value is not assignable to that type, the API may throw `IllegalArgumentException`.

However, do not interpret this method as:

```java
// No generic guarantee that the API will parse String "250000"
// into BigDecimal just because you asked for BigDecimal.class.
BigDecimal amount = row.get("amount", BigDecimal.class);
```

If the query actually selected a `String`, a typed getter is not a promise to convert it into `BigDecimal`.

### 9.1. Type Mismatch Example

Query:

```java
cq.multiselect(
    o.get("orderNumber").alias("number")
);
```

Wrong:

```java
Long number = row.get("number", Long.class);
```

`orderNumber` is mapped as `String`, so requesting `Long.class` is incompatible with the value.

Right:

```java
String number = row.get("number", String.class);
```

### 9.2. Use Wrapper Types Instead of Primitives

For an `int` quantity attribute on an entity, Criteria path value expressions typically use the wrapper type `Integer`.

```java
Integer quantity = row.get("quantity", Integer.class);
```

This is especially necessary when projections over `LEFT JOIN` can yield `null`. A primitive `int` variable cannot hold `null`.

### 9.3. Typed Getters Do Not Replace Null Checks

`BigDecimal.class` describes the type of a value **if present**. If the database/query returns SQL `NULL`, the Java value may be `null`.

```java
BigDecimal amount =
    row.get("amount", BigDecimal.class);

if (amount == null) {
    // Handle null according to the business contract.
}
```

Do not write:

```java
BigDecimal amount = row.get("amount", BigDecimal.class);
amount.add(BigDecimal.TEN);
```

when the selection may be null without checking first.

## 10. Using the Static Metamodel for Clearer Selection Types

`get("attributeName")` relies on a `String` attribute name; generic types may be inferred or asserted manually by the code.

If the project uses a **static metamodel** generated by an annotation processor:

```java
// Classes SalesOrder_, Customer_ are generated by the metamodel generator.
Path<Long> orderId = o.get(SalesOrder_.id);
Path<BigDecimal> amount =
    o.get(SalesOrder_.totalAmount);
```

Each metadata field is bound to the entity attribute's type. Code like:

```java
Path<String> wrong = o.get(SalesOrder_.totalAmount);
```

will fail with a compile-time generic type mismatch when metadata is accurate and up to date.

A complete query:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<SalesOrder> o = cq.from(SalesOrder.class);

Path<Long> id = o.get(SalesOrder_.id);
Path<OrderStatus> status = o.get(SalesOrder_.status);
Path<BigDecimal> amount = o.get(SalesOrder_.totalAmount);

cq.multiselect(
    id.alias("orderId"),
    status.alias("status"),
    amount.alias("amount")
);

for (Tuple tuple : em.createQuery(cq).getResultList()) {
    Long orderId = tuple.get(id);
    OrderStatus orderStatus = tuple.get(status);
    BigDecimal totalAmount = tuple.get(amount);
}
```

### 10.1. Static Metamodel and Tuple Solve Two Different Layers

- **Static metamodel** checks **entity attribute paths and types** when building Criteria.
- **`Tuple`** receives and reads **query result selections** by alias/index/selection.

Using both eliminates many field-name and type bugs, though it does not replace testing SQL semantics, `JOIN` cardinality, aggregates, and `null` results.

### 10.2. get(String) Is Not Type-Safe Just Because Path<T> Is Declared

```java
Path<BigDecimal> wrong =
    o.<BigDecimal>get("orderNumber");
```

This may compile because the author explicitly specified the generic type, while the true persistent attribute is `String`. In contrast, `o.get(SalesOrder_.orderNumber)` carries the actual Java type metadata.

Do not treat explicit generics on `get(String)` as proof of a valid mapping.

---

## 11. Tuple Queries with @ManyToOne JOIN

An `Orders` list page needs the `Customer` name:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<SalesOrder> order = cq.from(SalesOrder.class);
Join<SalesOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.multiselect(
    order.get("id").alias("orderId"),
    order.get("orderNumber").alias("orderNumber"),
    customer.get("name").alias("customerName"),
    order.get("status").alias("status"),
    order.get("totalAmount").alias("totalAmount")
);

cq.where(
    cb.equal(order.get("tenantId"), authorizedTenantId)
);

cq.orderBy(
    cb.desc(order.get("createdAt")),
    cb.desc(order.get("id"))
);

List<Tuple> rows = em.createQuery(cq).getResultList();
```

Reading:

```java
for (Tuple row : rows) {
    Long id = row.get("orderId", Long.class);
    String number = row.get("orderNumber", String.class);
    String customerName =
        row.get("customerName", String.class);
    OrderStatus status =
        row.get("status", OrderStatus.class);
    BigDecimal amount =
        row.get("totalAmount", BigDecimal.class);

    // Map to appropriate response.
}
```

### 11.1. This JOIN Is Not a JOIN FETCH

The query above only needs **`customer.name`** in the projection result. There is no need to hydrate the entire `Customer` entity and no need for `JOIN FETCH`.

A regular `JOIN` lets you select fields from the related table. `JOIN FETCH` is appropriate when returning the owning entity and needing its association initialized, not as the default way to build every `Tuple`.

### 11.2. To-One Usually Preserves One Row per Order

Since `SalesOrder.customer` is many-to-one with a valid foreign key, each `Order` points to one `Customer`. A to-one `JOIN` does not multiply an `Order` into multiple rows on account of this relationship.

However, if the relationship is optional, an `INNER JOIN` can drop `Orders` lacking a `Customer`; consider `LEFT JOIN` when you need to retain `Orders` and allow `customerName = null`.

### 11.3. LEFT JOIN and Null Values

Suppose another model has an optional `SalesOrder.coupon`:

```java
Join<SalesOrder, Coupon> coupon =
    order.join("coupon", JoinType.LEFT);

cq.multiselect(
    order.get("id").alias("orderId"),
    coupon.get("code").alias("couponCode")
);
```

If an `Order` has no `Coupon`, `couponCode` may be null:

```java
String couponCode =
    tuple.get("couponCode", String.class);

String label = couponCode == null
    ? "No coupon used"
    : couponCode;
```

This example assumes the project has declared an appropriate `Coupon` entity and `SalesOrder.coupon` association. The initial sample model had no `Coupon`; this is an independent extension to illustrate nullable `JOIN`s.

### 11.4. Do Not Let WHERE Accidentally Turn LEFT into INNER

If you write:

```java
cq.where(
    cb.equal(coupon.get("code"), requestedCode)
);
```

`Orders` without a `Coupon` will typically be filtered out by `WHERE`, even though the `JOIN` is `LEFT`. If you want to retain all `Orders` while reading only `Coupons` matching a condition, design `JOIN ON`/predicates and projection according to the desired semantics.

This is a query logic error, not a `Tuple` reading error.

## 12. When a Projection Mixes Entities and Scalars

You can select:

```java
cq.multiselect(
    order.alias("orderEntity"),
    customer.get("name").alias("customerName")
);
```

Reading:

```java
SalesOrder entity =
    tuple.get("orderEntity", SalesOrder.class);

String customerName =
    tuple.get("customerName", String.class);
```

If a selection contains an entity from a JPA query, that entity can be a **managed entity** inside the active persistence context, whereas the `Tuple` itself is simply a result container.

### 12.1. Advantages and Risks

Advantage: the service can use the entity object along with a computed scalar.

Risks:

- The entity carries lifecycle/dirty-checking behavior.
- Lazy associations may still be unloaded.
- Serializing the entire entity may trigger N+1 queries or expose internal fields.
- Selecting the full entity increases hydrated state.
- It is no longer a lightweight projection if the entity has many fields or eager associations.

If the goal is solely a read-only response, consider selecting scalars and building a DTO.

### 12.2. Tuple Does Not Automatically Detach Selected Entities

`tuple.get("orderEntity", SalesOrder.class)` does not turn the entity into a detached snapshot. Understand the underlying context and transaction accordingly.

**Conclusion:** Mixing entities and scalars is possible, but do not do so merely to avoid declaring a DTO or to let a serializer traverse the entity graph.

## 13. Converting Tuple to a DTO/Record at the Repository Boundary

`Tuple` is convenient for query construction. However, returning `Tuple` from services/REST APIs forces callers to know aliases like `"orderId"` and `"customerName"` and cast types.

To keep contracts stable, define a DTO:

```java
package com.example.shop.readmodel;

import java.math.BigDecimal;
import java.time.Instant;
import com.example.shop.domain.OrderStatus;

public record OrderSummary(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    BigDecimal totalAmount,
    Instant createdAt
) { }
```

Then convert immediately in the repository:

```java
private static OrderSummary toOrderSummary(Tuple row) {
    return new OrderSummary(
        row.get("orderId", Long.class),
        row.get("orderNumber", String.class),
        row.get("customerName", String.class),
        row.get("status", OrderStatus.class),
        row.get("totalAmount", BigDecimal.class),
        row.get("createdAt", Instant.class)
    );
}
```

And:

```java
List<OrderSummary> summaries = em.createQuery(cq)
    .getResultList()
    .stream()
    .map(MyRepository::toOrderSummary)
    .toList();
```

`MyRepository` here is a placeholder name for the class holding the helper. Use the actual class name in your project.

### 13.1. Benefits of Keeping Tuple Out of the Public API

- Aliases stay inside the repository and do not leak to controllers.
- DTOs provide explicit field names and types.
- Services do not need to know query indices or aliases.
- When modifying the query projection, only the mapper/repository needs updating.
- The API controls exposed fields, avoiding entity data leakage.
- Easy to unit-test row→DTO mapping independently of controllers.

### 13.2. When to Keep Tuple in Higher Layers?

For ad-hoc reporting tools where each report has a dynamic set of columns, `Tuple` or a `List<ColumnValue>` abstraction can be more suitable than a fixed DTO. Even then, translate metadata/values into an application-designed report format at the boundary rather than making a JPA-specific type part of a long-term public API.

### 13.3. DTO Constructor Invariants

A record can validate its inputs:

```java
public record OrderSummary(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    BigDecimal totalAmount,
    Instant createdAt
) {
    public OrderSummary {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(orderNumber, "orderNumber");
        Objects.requireNonNull(status, "status");
        Objects.requireNonNull(totalAmount, "totalAmount");
    }
}
```

If a `Tuple` has a `null` in a required field, the mapper catches it early. Remember `import java.util.Objects;`. Do not add non-null checks to genuinely optional fields, such as `couponCode` from a `LEFT JOIN`.

---

## 14. Constructor Projection: When You Do Not Need Tuple

For a fixed DTO, Criteria can construct the result directly:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<OrderSummary> cq =
    cb.createQuery(OrderSummary.class);

Root<SalesOrder> order = cq.from(SalesOrder.class);
Join<SalesOrder, Customer> customer =
    order.join("customer", JoinType.INNER);

cq.select(
    cb.construct(
        OrderSummary.class,
        order.get("id"),
        order.get("orderNumber"),
        customer.get("name"),
        order.get("status"),
        order.get("totalAmount"),
        order.get("createdAt")
    )
);

List<OrderSummary> results =
    em.createQuery(cq).getResultList();
```

Here, instead of reading `Tuple`, JPA constructs `OrderSummary` via a constructor with matching parameters.

### 14.1. Comparing Tuple→DTO and cb.construct

| Criterion | Tuple→DTO | `cb.construct(...)` |
|---|---|---|
| Query result type | `Tuple` | DTO |
| Read by alias | Yes | Not needed |
| Mapping in Java repository | Explicit | Via constructor result |
| Dynamic queries with varying shapes | Flexible | Requires a matching constructor/DTO per shape |
| Column order mistakes | Aliases reduce bugs if mapper reads by name | Constructor selection order is critical |
| Selection type mismatches | Typed `Tuple` getters catch at read time | May fail at query build/execution if constructor mismatches |
| Easy to expose to service layer | Map to DTO first | Produces DTO directly |
| Carries entity lifecycle | No if scalar-only | No if standard DTO |

### 14.2. Constructor Must Match Parameter Order and Types

With:

```java
record OrderSummary(Long id, String number, BigDecimal amount) {}
```

then:

```java
cb.construct(
    OrderSummary.class,
    order.get("id"),
    order.get("orderNumber"),
    order.get("totalAmount")
)
```

must match constructor `(Long, String, BigDecimal)`.

Swapping `orderNumber` and `amount` causes a mismatch, or if two fields share the same type, silently produces wrong data without full compiler detection.

### 14.3. JPQL Constructor Expressions

You do not need Criteria when the query is static:

```java
List<OrderSummary> rows = em.createQuery(
    """
    select new com.example.shop.readmodel.OrderSummary(
        o.id,
        o.orderNumber,
        c.name,
        o.status,
        o.totalAmount,
        o.createdAt
    )
    from SalesOrder o
    join o.customer c
    where o.tenantId = :tenant
    """,
    OrderSummary.class
)
.setParameter("tenant", authorizedTenantId)
.getResultList();
```

JPQL `new ...` is a constructor expression. Use the fully qualified class name and a public/accessible constructor the provider can invoke. Java records have a public canonical constructor when declared `public record`, though you should still verify on your actual JPA/Java stack.

### 14.4. Choose Based on Shape Stability

- **Fixed shape, clear business API:** DTO projection is usually best.
- **Shape varies by report options:** `Tuple` with aliases and metadata is useful.
- **Exploratory code, short prototyping:** `Object[]` may suffice, but keep it out of multiple layers.
- **Need to modify a managed entity:** Query the entity with an appropriate fetch plan; do not confuse DTOs with entities.

## 15. COUNT Aggregation: Java Type of the Result

Tuples appear frequently in reports:

- Order count.
- Total amount.
- Average value.
- Minimum/maximum value.

An important rule in JPQL/Criteria: **`COUNT` returns `Long`**.

Example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<SalesOrder> o = cq.from(SalesOrder.class);

Expression<Long> countOrders = cb.count(o);

cq.multiselect(
    o.get("status").alias("status"),
    countOrders.alias("orderCount")
);

cq.groupBy(o.get("status"));

List<Tuple> stats = em.createQuery(cq).getResultList();

for (Tuple row : stats) {
    OrderStatus status =
        row.get("status", OrderStatus.class);

    Long count =
        row.get("orderCount", Long.class);
}
```

Do not read:

```java
Integer count = row.get("orderCount", Integer.class);
```

because the result type of `COUNT` in JPA is not `Integer` by default.

### 15.1. SUM, AVG, MIN, and MAX

Know the types of aggregate values:

| Function | Typical JPQL/Criteria Result Type |
|---|---|
| `COUNT(...)` | `Long` |
| `SUM(...)` on standard integral types | `Long` per JPQL integral rules |
| `SUM(...)` on `BigInteger` | `BigInteger` |
| `SUM(...)` on `BigDecimal` | `BigDecimal` |
| `SUM(...)` on floating-point | `Double` |
| `AVG(...)` | `Double` |
| `MIN(...)` / `MAX(...)` | Same type as the aggregated expression |

Example total amount:

```java
Expression<BigDecimal> sumAmount =
    cb.sum(o.<BigDecimal>get("totalAmount"));

cq.multiselect(
    o.get("status").alias("status"),
    sumAmount.alias("totalAmount")
);
```

Read using:

```java
BigDecimal total =
    row.get("totalAmount", BigDecimal.class);
```

### 15.2. AVG Does Not Return BigDecimal by Default

```java
Expression<Double> average =
    cb.avg(o.<BigDecimal>get("totalAmount"));
```

Read:

```java
Double avg = row.get("average", Double.class);
```

If strict financial precision/rounding is required, define rounding/type rules explicitly and consider alternative aggregation methods. Do not treat `Double` as an exact monetary type.

### 15.3. Aggregates and Empty Result Sets

For an aggregate query without `GROUP BY`:

- `COUNT` on an empty set usually returns `0L`.
- `SUM`, `AVG`, `MIN`, `MAX` may return **`null`** if there are no matching values.

Example:

```java
BigDecimal total =
    row.get("totalAmount", BigDecimal.class);

BigDecimal safeTotal =
    total == null ? BigDecimal.ZERO : total;
```

Convert `null` to zero only when **semantically valid for the business**. For example, "no transactions" may display 0 revenue; however, "no values to average" is not equivalent to an average of 0.

### 15.4. SUM on Nullable Fields

If `totalAmount` is nullable, SQL `SUM` ignores `NULL` values under standard semantics. If every row is null, `SUM` can still return `null`.

A typed `Tuple` getter for `BigDecimal` does not alter the database's `NULL` semantics.

## 16. GROUP BY and HAVING with Tuple

A report of order count and revenue by status:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<SalesOrder> order = cq.from(SalesOrder.class);

Path<OrderStatus> status =
    order.get("status");

Expression<Long> orderCount =
    cb.count(order);

Expression<BigDecimal> totalAmount =
    cb.sum(order.<BigDecimal>get("totalAmount"));

cq.multiselect(
    status.alias("status"),
    orderCount.alias("orderCount"),
    totalAmount.alias("revenue")
);

cq.groupBy(status);
cq.orderBy(cb.asc(status));

List<Tuple> report =
    em.createQuery(cq).getResultList();
```

Reading:

```java
for (Tuple t : report) {
    OrderStatus group =
        t.get("status", OrderStatus.class);
    Long count =
        t.get("orderCount", Long.class);
    BigDecimal revenue =
        t.get("revenue", BigDecimal.class);
}
```

With the initial sample fixture:

| Status | orderCount | revenue |
|---|---:|---:|
| NEW | 1 | 80000.00 |
| PAID | 2 | 590000.00 |
| CANCELLED | 1 | 50000.00 |

The table assumes the orders are unmodified by other transactions and the query has no extra filters.

### 16.1. HAVING Filters Groups, WHERE Filters Rows

Keep only groups with at least two orders:

```java
cq.having(
    cb.greaterThanOrEqualTo(orderCount, 2L)
);
```

`WHERE` filters `Orders` before grouping; `HAVING` filters groups after aggregation according to query logic.

Example:

```java
cq.where(
    cb.equal(order.get("tenantId"), authorizedTenantId)
);

cq.groupBy(status);

cq.having(
    cb.greaterThanOrEqualTo(orderCount, 2L)
);
```

Revenue and order counts are computed **within the tenant scope** because `WHERE` restricts the input set first.

### 16.2. GROUP BY Must Be Compatible with SELECT

If `SELECT` picks both `status` and an unaggregated `customerName`, while only `GROUP BY status` is specified, the query may be invalid or produce non-deterministic results depending on the dialect.

Do not use `Tuple` as a way to "bypass" SQL/JPQL `GROUP BY` rules. Non-aggregated expressions in `SELECT` must have matching grouping per query contract.

### 16.3. Multiple Aggregate Expressions Still Need Distinct Aliases

```java
cq.multiselect(
    status.alias("status"),
    orderCount.alias("count"),
    totalAmount.alias("revenue"),
    cb.avg(order.<BigDecimal>get("totalAmount"))
      .alias("average")
);
```

Reading:

```java
Long count = row.get("count", Long.class);
BigDecimal revenue = row.get("revenue", BigDecimal.class);
Double average = row.get("average", Double.class);
```

Do not use a single generic type like `Number` for all fields when exact types are known and carry distinct business meanings.

## 17. LEFT JOIN and COUNT: Distinguishing Zero Children from One Child

Suppose a report needs `Customer` and their **number of `Orders`**. To include `Customers` who have never placed an order, use `LEFT JOIN`:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<Customer> customer =
    cq.from(Customer.class);

Join<Customer, SalesOrder> orders =
    customer.join("orders", JoinType.LEFT);

Expression<Long> orderCount =
    cb.count(orders);

cq.multiselect(
    customer.get("id").alias("customerId"),
    customer.get("name").alias("customerName"),
    orderCount.alias("orderCount")
);

cq.groupBy(
    customer.get("id"),
    customer.get("name")
);
```

If a `Customer` has no `Orders`, `LEFT JOIN` still yields a joined row with `orders = NULL`; `COUNT(orders)` ignores that null element and returns **0**, accurately reflecting "no orders."

### 17.1. Why Can COUNT(root) Be Wrong?

If you write:

```java
cb.count(customer)
```

in a `LEFT JOIN`, the root `Customer` is still present on the joined row. For a `Customer` with zero `Orders`, `COUNT(customer)` can return 1, **not 0**.

To count children, use `COUNT(child)` or an appropriate child expression/ID:

```java
cb.count(orders);
```

### 17.2. COUNT DISTINCT When Joining Multiple Relations

If a `Customer` has multiple `Orders` and another collection is also joined, an `Order` can appear multiple times. When counting **unique** `Orders`, consider:

```java
cb.countDistinct(orders.get("id"));
```

With aggregates, always distinguish **grain**:

- One row per `Customer`.
- One row per `Order`.
- One row per `OrderLine`.

`Tuple` is only a result container; it does not understand business grain and cannot fix incorrect counting.

## 18. Row Multiplication Trap with Collection JOINs

An `Order` list page only needs Order ID, number, amount, and Customer name. Joining to `Customer` (to-one) usually does not multiply rows. But if you add:

```java
Join<SalesOrder, OrderLine> line =
    order.join("lines", JoinType.INNER);
```

then Order #101 with two lines may produce **two SQL joined rows**, and Order #103 with three lines becomes three rows.

If querying:

```java
cq.multiselect(
    order.get("id").alias("orderId"),
    order.get("totalAmount").alias("amount")
);
```

the `Tuple` list may contain:

```text
(101, 250000.00)
(101, 250000.00)
(103, 340000.00)
(103, 340000.00)
(103, 340000.00)
```

Do not assume that selecting fields from `Order` limits `Tuple` results to one row per `Order`. **Cardinality is governed by `FROM`/`JOIN`/`WHERE`, not by the `Tuple` container type.**

### 18.1. DISTINCT Can Deduplicate Simple Projections

```java
cq.distinct(true);
```

with a selection containing only Order ID and amount can eliminate duplicate `Tuple`s. However:

- `DISTINCT` has a cost.
- If `SELECT` adds Line SKU, each row differs, so duplicates remain.
- `DISTINCT` does not alter business grain for sums.
- `DISTINCT` combined with pagination and `ORDER BY` can face SQL/dialect constraints.

### 18.2. EXISTS Is Often Clearer When Only Checking Child Existence

Finding `Orders` containing at least one `Line` with SKU `BOOK-01`:

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<SalesOrder> order = cq.from(SalesOrder.class);

Subquery<Long> subquery = cq.subquery(Long.class);
Root<OrderLine> line = subquery.from(OrderLine.class);

subquery.select(line.<Long>get("id"));

subquery.where(
    cb.equal(line.get("order"), order),
    cb.equal(line.get("sku"), "BOOK-01")
);

cq.multiselect(
    order.get("id").alias("orderId"),
    order.get("orderNumber").alias("orderNumber")
);

cq.where(cb.exists(subquery));
```

`EXISTS` only determines whether the root `Order` has a matching child without joining child rows into the outer result, thus avoiding multiplying `Orders` by matching `Lines`.

### 18.3. SUM DISTINCT Is Not an Entity Deduplication Tool

Suppose Order #101 has `totalAmount` 250000 and Order #105 also has `totalAmount` 250000. `SUM(DISTINCT totalAmount)` adds 250000 only once, **not once per `Order`**.

If you want the total amount across unique `Orders`, construct the data source at the `Order` grain rather than applying `DISTINCT` to amount values.

This is a subtle reporting bug that silently succeeds without throwing exceptions.

## 19. Paginating Tuples: setFirstResult and setMaxResults

When a list has tens of thousands of `Orders`, do not load them all and slice 20 rows in Java.

Example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<SalesOrder> o = cq.from(SalesOrder.class);
Join<SalesOrder, Customer> customer =
    o.join("customer", JoinType.INNER);

cq.multiselect(
    o.get("id").alias("orderId"),
    o.get("orderNumber").alias("orderNumber"),
    customer.get("name").alias("customerName"),
    o.get("totalAmount").alias("amount"),
    o.get("createdAt").alias("createdAt")
);

cq.where(
    cb.equal(o.get("tenantId"), authorizedTenantId)
);

cq.orderBy(
    cb.desc(o.get("createdAt")),
    cb.desc(o.get("id"))
);

int pageIndex = 2;   // Third page, 0-based.
int pageSize = 20;

List<Tuple> rows = em.createQuery(cq)
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

Here:

- `setFirstResult(40)` skips the first 40 results.
- `setMaxResults(20)` caps at 20 results.
- Result is still `List<Tuple>`.
- Only fields in `multiselect` are returned.
- `ORDER BY createdAt DESC, id DESC` creates deterministic order when multiple `Orders` share timestamps.

### 19.1. Why Is an ID Tie-Breaker Needed?

Suppose two `Orders` have the same `createdAt`. Sorting only by `createdAt` does not require the database to maintain a fixed order between them. As the client moves across pages, records may repeat or be skipped due to unstable ordering, especially when data changes.

Adding ID to `ORDER BY` establishes a **total order** over the dataset, provided IDs are unique.

### 19.2. Offset Must Be Validated

If a client requests a negative `pageIndex` or a huge `pageSize`, validate:

```java
int safePage = Math.max(0, requestedPage);
int safeSize = Math.min(Math.max(1, requestedSize), 100);
long offset = (long) safePage * safeSize;

if (offset > Integer.MAX_VALUE) {
    throw new IllegalArgumentException(
        "Requested page offset is too large"
    );
}
```

Then:

```java
.setFirstResult((int) offset)
.setMaxResults(safeSize)
```

Use `long` multiplication before casting to avoid `int` overflow.

### 19.3. Do Not Blindly Paginate After a Collection JOIN

If each `Order` has multiple `Lines`, a to-many `JOIN` can make one `Order` span multiple joined rows. `setMaxResults(20)` may limit 20 `Tuple` results **at the joined-row level**, not 20 unique `Orders`.

If the API needs a page of 20 `Orders`:

- Avoid unnecessary collection joins.
- Use `EXISTS` when only filtering by children.
- Pre-aggregate at the `Order` grain if child metrics are needed.
- Or paginate `Order` IDs first and then query supplementary data by IDs.

**`Tuple` does not eliminate pagination traps caused by `JOIN` cardinality.**

## 20. Separate COUNT Query for a Tuple Page

Paginated APIs typically need:

- `items`: list of DTOs for the current page.
- `totalElements`: total `Orders` matching the filter.
- `pageIndex` and `pageSize`.

Do not write:

```java
long total = rows.size();
```

to infer total `Orders`. `rows.size()` is only the count **in the current page**, which can be less than `pageSize` on the last page.

To get the total:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Long> countCq =
    cb.createQuery(Long.class);

Root<SalesOrder> o =
    countCq.from(SalesOrder.class);

countCq.select(cb.count(o));

countCq.where(
    cb.equal(o.get("tenantId"), authorizedTenantId)
);

Long totalElements =
    em.createQuery(countCq).getSingleResult();
```

This is a separate query with result type `Long`.

### 20.1. The Count Query Must Share the Same Filter Predicates

If the page query has:

```java
where tenantId = :tenant
  and status = :status
  and createdAt >= :from
```

while the count query filters only by `tenantId`, `totalElements` describes a **different dataset** and the API returns inaccurate metadata.

Solutions:

- Use a filter object holding typed conditions.
- Safely reuse predicate-building logic on **each query's own `Root`**.
- Do not reuse a `Predicate`/`Path` created on `CriteriaQuery` A inside `CriteriaQuery` B.
- Write tests verifying that page and count queries stay aligned.

### 20.2. Count at the Root Grain

If the filter includes a to-many `JOIN`, the count query may need `cb.countDistinct(root.get("id"))` or `EXISTS` to count unique `Orders`.

Do not assume `cb.count(root)` after a collection `JOIN` equals the total number of `Orders`.

### 20.3. Total Count May Differ from the Page Snapshot

Two queries (page and count) are usually two separate SQL statements. With concurrent inserts/updates/deletes, they can observe different data states depending on isolation/transaction settings.

If strict snapshot consistency is required, design appropriate transaction isolation/locking. For standard pagination APIs, understand and accept a product-appropriate level of drift.

## 21. Complete Repository Example: Tuple → DTO → Page

Suppose the API has a filter:

```java
public record OrderSearchFilter(
    String authorizedTenantId,
    OrderStatus status,
    Instant fromInclusive,
    Instant toExclusive
) { }
```

And a page result:

```java
public record PageResult<T>(
    List<T> items,
    long totalElements,
    int pageIndex,
    int pageSize
) { }
```

DTO:

```java
public record OrderSummary(
    Long id,
    String orderNumber,
    String customerName,
    OrderStatus status,
    BigDecimal totalAmount,
    Instant createdAt
) { }
```

Repository method:

```java
public PageResult<OrderSummary> searchOrders(
        EntityManager em,
        OrderSearchFilter filter,
        int pageIndex,
        int pageSize
) {
    if (pageIndex < 0 || pageSize < 1 || size > 100) {
        throw new IllegalArgumentException(
            "Invalid page request"
        );
    }

    long offset = (long) pageIndex * pageSize;
    if (offset > Integer.MAX_VALUE) {
        throw new IllegalArgumentException(
            "Page offset is too large"
        );
    }

    CriteriaBuilder cb = em.getCriteriaBuilder();

    // Query #1: page of data as Tuple.
    CriteriaQuery<Tuple> dataQuery = cb.createTupleQuery();

    Root<SalesOrder> order =
        dataQuery.from(SalesOrder.class);

    Join<SalesOrder, Customer> customer =
        order.join("customer", JoinType.INNER);

    List<Predicate> dataFilters = new ArrayList<>();

    dataFilters.add(
        cb.equal(
            order.get("tenantId"),
            filter.authorizedTenantId()
        )
    );

    if (filter.status() != null) {
        dataFilters.add(
            cb.equal(order.get("status"), filter.status())
        );
    }

    if (filter.fromInclusive() != null) {
        dataFilters.add(
            cb.greaterThanOrEqualTo(
                order.<Instant>get("createdAt"),
                filter.fromInclusive()
            )
        );
    }

    if (filter.toExclusive() != null) {
        dataFilters.add(
            cb.lessThan(
                order.<Instant>get("createdAt"),
                filter.toExclusive()
            )
        );
    }

    dataQuery.multiselect(
        order.get("id").alias("orderId"),
        order.get("orderNumber").alias("orderNumber"),
        customer.get("name").alias("customerName"),
        order.get("status").alias("status"),
        order.get("totalAmount").alias("totalAmount"),
        order.get("createdAt").alias("createdAt")
    );

    dataQuery.where(
        dataFilters.toArray(new Predicate[0])
    );

    dataQuery.orderBy(
        cb.desc(order.get("createdAt")),
        cb.desc(order.get("id"))
    );

    List<OrderSummary> items = em.createQuery(dataQuery)
        .setFirstResult((int) offset)
        .setMaxResults(pageSize)
        .getResultList()
        .stream()
        .map(row -> new OrderSummary(
            row.get("orderId", Long.class),
            row.get("orderNumber", String.class),
            row.get("customerName", String.class),
            row.get("status", OrderStatus.class),
            row.get("totalAmount", BigDecimal.class),
            row.get("createdAt", Instant.class)
        ))
        .toList();

    // Query #2: count, with its own Root and Predicates.
    CriteriaQuery<Long> countQuery =
        cb.createQuery(Long.class);

    Root<SalesOrder> countRoot =
        countQuery.from(SalesOrder.class);

    List<Predicate> countFilters = new ArrayList<>();

    countFilters.add(
        cb.equal(
            countRoot.get("tenantId"),
            filter.authorizedTenantId()
        )
    );

    if (filter.status() != null) {
        countFilters.add(
            cb.equal(countRoot.get("status"), filter.status())
        );
    }

    if (filter.fromInclusive() != null) {
        countFilters.add(
            cb.greaterThanOrEqualTo(
                countRoot.<Instant>get("createdAt"),
                filter.fromInclusive()
            )
        );
    }

    if (filter.toExclusive() != null) {
        countFilters.add(
            cb.lessThan(
                countRoot.<Instant>get("createdAt"),
                filter.toExclusive()
            )
        );
    }

    countQuery.select(cb.count(countRoot));
    countQuery.where(
        countFilters.toArray(new Predicate[0])
    );

    long totalElements =
        em.createQuery(countQuery).getSingleResult();

    return new PageResult<>(
        items,
        totalElements,
        pageIndex,
        pageSize
    );
}
```

Required imports:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.Tuple;
import jakarta.persistence.criteria.*;
import java.util.ArrayList;
import java.util.List;
import java.math.BigDecimal;
import java.time.Instant;
```

### 21.1. Why Does This Query Only JOIN Customer?

The page only needs `customer.name`, so a to-one `JOIN` suffices. It does not join `order.lines` because the API neither displays `Lines` nor filters by `Lines`.

This avoids row multiplication and keeps pagination cleanly at the `Order` root level.

### 21.2. The Count Query Root Must Differ from the Data Query Root

`CriteriaQuery<Tuple>` and `CriteriaQuery<Long>` are two separate query trees. Do not take `Predicate`s or `Root`s constructed for the page query and attach them directly to the count query.

In real projects, refactor filter creation into a helper accepting `CriteriaBuilder` and `Root<SalesOrder>`, creating fresh predicates per query. The example writes them twice to emphasize the clear boundary.

### 21.3. authorizedTenantId Is a Crucial Constraint

`filter.authorizedTenantId()` must be resolved from a trusted security context/authorization layer, not taken unverified from request input. A projection can still leak sensitive information like total amounts or customer names even without returning the full entity.

### 21.4. Count and Page Must Have the Same Grain

The data query selects one row per `SalesOrder` thanks to the to-one `Customer` `JOIN`. The count query counts `SalesOrder`s. If a future filter adds a `JOIN` to `OrderLine`, both queries must be redesigned to avoid broken pagination and counts.

### 21.5. Do Not Treat the Example as a Complete Pagination Framework

In production, you may also need:

- Null checks for the filter object and tenant ID.
- A sort key whitelist.
- Keyset pagination for large datasets.
- Max offset limits and query timeouts.
- Domain-specific snapshot/consistency policies.
- API contracts for empty pages.
- Observability and indexes.
- Tests under concurrent modifications.

Still, the foundation remains: **`Tuple` query selecting only needed columns, separate count query, and DTOs returned from the repository**.

---

## 22. Keyset Pagination with Tuple

When users scroll deeply through pages, offset pagination may have to scan/skip large amounts of data. With a deterministic sort:

```text
createdAt DESC, id DESC
```

you can use **keyset pagination** based on the cursor from the last row of the previous page.

Suppose the cursor consists of:

```java
public record OrderCursor(
    Instant createdAt,
    Long id
) { }
```

The "after cursor" condition in descending order:

```text
createdAt < cursorCreatedAt
OR
(createdAt = cursorCreatedAt AND id < cursorId)
```

Criteria:

```java
Path<Instant> createdAt =
    order.get("createdAt");

Path<Long> id =
    order.get("id");

Predicate afterCursor = cb.or(
    cb.lessThan(createdAt, cursor.createdAt()),
    cb.and(
        cb.equal(createdAt, cursor.createdAt()),
        cb.lessThan(id, cursor.id())
    )
);

dataQuery.where(
    cb.equal(order.get("tenantId"), authorizedTenantId),
    afterCursor
);

dataQuery.orderBy(
    cb.desc(createdAt),
    cb.desc(id)
);
```

Then:

```java
List<Tuple> tuples = em.createQuery(dataQuery)
    .setMaxResults(pageSize)
    .getResultList();
```

Because each `Tuple` holds `createdAt` and `orderId`, code can build the next cursor from the **last row**:

```java
if (!tuples.isEmpty()) {
    Tuple last = tuples.get(tuples.size() - 1);

    OrderCursor next = new OrderCursor(
        last.get("createdAt", Instant.class),
        last.get("orderId", Long.class)
    );
}
```

### 22.1. Keyset Prerequisites

- Sort columns must be reliably comparable; handle `NULL` explicitly.
- ID serves as the unique tie-breaker.
- The cursor must be safely validated/formatted.
- Next-page filters must match prior-page filters.
- Mutability of sort keys and concurrent inserts/updates affect scrolling behavior.
- Appropriate indexes when optimizing.
- Do not use collection `JOIN`s that multiply root rows.

**`Tuple` is great for carrying cursor keys**, though keyset pagination is a query strategy; `Tuple` does not implement it automatically.

## 23. Reading Tuple Metadata via getElements()

Sometimes you need to build a reporting tool with dynamic columns. `Tuple` provides:

```java
List<TupleElement<?>> elements = tuple.getElements();
```

You can iterate:

```java
for (TupleElement<?> element : tuple.getElements()) {
    String alias = element.getAlias();
    Class<?> javaType = element.getJavaType();

    Object value = tuple.get(element);

    System.out.println(
        "alias=" + alias +
        ", type=" + javaType.getSimpleName() +
        ", value=" + value
    );
}
```

### 23.1. getAlias Can Be Null

If a selection was not given an explicit alias, `getAlias()` may return `null`. Do not rely on auto-generated aliases as a stable contract for JSON/CSV exports.

If report columns need clear names, assign consistent aliases directly in the Criteria selections.

### 23.2. getJavaType Reflects Expression Metadata

`element.getJavaType()` represents the selection's Java type, **not the runtime class of every non-null value** and not the SQL column name.

Examples:

- Selection `order.get("id")` has type `Long`.
- `cb.count(order)` has type `Long`.
- `cb.avg(...)` has type `Double`.
- `customer.get("name")` has type `String`.

For complex expressions or provider extensions, verify metadata types and actual values on the target provider.

### 23.3. Distinguish Metadata from Public Report Contracts

If an exported report has an `amount` column, you do not necessarily expose `javaType.getName()` directly to users. Map it to a dedicated API metadata type:

```java
public record ReportColumn(
    String key,
    String label,
    String dataType
) { }
```

Then define domain-specific formatting:

- `totalAmount` → "Total Amount", currency formatting.
- `createdAt` → "Created At", with timezone and format.
- `status` → localized status label.

`Tuple` provides technical metadata; UI/report contracts should be managed separately.

## 24. Converting Tuple to Object[] via toArray()

When interoperating with legacy code:

```java
Object[] values = tuple.toArray();
```

The order matches the `Tuple`'s selections. However, this loses the benefits of alias-based and typed access:

```java
Long id = (Long) values[0];
```

Consider `toArray()` when:

- A genuinely generic report interface operates on positional column arrays.
- An internal library accepts row arrays.
- Debugging/rendering a table with a separately managed column schema.

Do not use it merely out of habit with `Object[]` when alias/typed selections are available.

### 24.1. Do Not Confuse Order with Alias Names

Two `Tuple`s with identical aliases in different `multiselect` orders yield different `toArray()` layouts. To export against a stable schema, extract columns by a controlled list of aliases/column descriptors rather than arbitrarily altering `SELECT` order across versions.

## 25. Nulls and LEFT JOIN: Safe DTO Design

A report may select:

```java
Join<SalesOrder, Coupon> coupon =
    order.join("coupon", JoinType.LEFT);

cq.multiselect(
    order.get("id").alias("orderId"),
    coupon.get("code").alias("couponCode")
);
```

When there is no `Coupon`:

```java
String couponCode =
    row.get("couponCode", String.class); // null is valid.
```

### 25.1. Do Not Confuse a Non-Existent Alias with a Null Value

Two completely different scenarios:

1. The query has alias `couponCode`, and the SQL value is `NULL` → `get` returns `null`.
2. The query **lacks alias** `couponCode` → `get("couponCode", ...)` may throw `IllegalArgumentException`.

Do not catch the exception in scenario 2 and return `null`, as that masks regressions when refactoring `SELECT`.

### 25.2. Use CASE/COALESCE When Semantically Appropriate

You can construct a fallback selection:

```java
Expression<String> couponLabel =
    cb.coalesce(
        coupon.<String>get("code"),
        "None"
    );

cq.multiselect(
    order.get("id").alias("orderId"),
    couponLabel.alias("couponLabel")
);
```

When the nullable column has no value, the query returns the fallback string.

However:

- "No Coupon" and "Coupon code NULL" may differ semantically.
- Localized fallback text often belongs in the UI layer rather than the repository.
- For aggregates, `COALESCE(SUM(...), 0)` needs literals typed appropriately for `BigDecimal`/`Number` to avoid awkward type inference.

### 25.3. Nullable Primitive Projections

Do not declare a DTO constructor taking primitive `int` for a column that may be null due to a `LEFT JOIN`. Use wrapper `Integer` and handle `null` according to domain rules.

## 26. Enum, Instant, and BigDecimal in Tuple

A set of columns with mixed types:

```java
cq.multiselect(
    order.get("status").alias("status"),
    order.get("createdAt").alias("createdAt"),
    order.get("totalAmount").alias("totalAmount")
);
```

Reading:

```java
OrderStatus status =
    tuple.get("status", OrderStatus.class);

Instant createdAt =
    tuple.get("createdAt", Instant.class);

BigDecimal totalAmount =
    tuple.get("totalAmount", BigDecimal.class);
```

### 26.1. Enum

If an entity uses `@Enumerated(EnumType.STRING)`, a Criteria projection over the entity attribute typically has the enum `OrderStatus` as its Java type per mapping. Do not cast it to `String` just because the DB stores enum names as `VARCHAR`.

If the API wants a `String`:

```java
String statusName =
    status == null ? null : status.name();
```

That is a separate serialization/domain decision.

### 26.2. Instant

`Instant` represents a point in time, not a formatted string. Keep `Instant` inside DTOs; serialize according to an explicit time standard at the API boundary.

When displaying local dates, a timezone is required. Do not call `Instant.toString()` and assume it reflects the user's local timezone.

### 26.3. BigDecimal

For currency:

```java
BigDecimal amount =
    tuple.get("totalAmount", BigDecimal.class);
```

Do not convert to `double` just to save a few lines of code:

```java
double amount = tuple.get("totalAmount", BigDecimal.class)
                     .doubleValue();
```

Binary floating-point precision loss is unsuitable for strict monetary calculations and reconciliation.

Comparing `BigDecimal`:

```java
amount.compareTo(new BigDecimal("250000.00")) == 0
```

is usually appropriate when numeric equality matters without scale differences (`250000.0` vs `250000.00`) causing `equals` to return `false`.

### 26.4. Native Scalar Queries Do Not Always Have Identical Type Inference

If the same columns are selected via **native SQL** without entity/typed result mapping, the driver may return `Timestamp`, `Long`, `BigInteger`, or DB-specific types.

`Tuple` from a **Criteria projection** over entity paths has clearer JPA type metadata in many cases. Do not apply native JDBC scalar assumptions when handling Criteria results, and vice versa.

## 27. When to Use Tuple with Native SQL?

This lesson focuses on the JPA Criteria API. With native SQL:

```java
List<?> rows = em.createNativeQuery(
    """
    SELECT id, order_no, total_amount
    FROM sales_order
    """
).getResultList();
```

Multi-column results default to `Object[]` under the standard native query API, or are mapped via `@SqlResultSetMapping`.

**Do not assume** `createNativeQuery(sql, Tuple.class)` works portably across all providers. Some implementations offer proprietary transformers/alias-to-tuple utilities, which must be evaluated per version/provider.

### 27.1. @ConstructorResult for Native DTOs

When an explicit DTO contract is desired:

```java
@SqlResultSetMapping(
    name = "OrderBriefMapping",
    classes = @ConstructorResult(
        targetClass = OrderBrief.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "order_no", type = String.class),
            @ColumnResult(
                name = "total_amount",
                type = BigDecimal.class
            )
        }
    )
)
```

DTO:

```java
public record OrderBrief(
    Long id,
    String orderNumber,
    BigDecimal totalAmount
) { }
```

SQL:

```sql
SELECT
    id AS order_id,
    order_no,
    total_amount
FROM sales_order;
```

`@ConstructorResult` uses **column order and types** to invoke the constructor. This is the standard JPA mechanism for certain native projections, without assuming the provider returns `Tuple` from native SQL.

### 27.2. Distinguishing Three Types of Aliases

- JPQL/Criteria selection alias `"orderId"`.
- Native SQL result label `order_id`.
- Java DTO property `id`.

These can differ; the mapping layer must define them explicitly. Do not assume a Criteria query alias is a SQL column name in a native query.

## 28. Dynamic Filters Do Not Mean Arbitrary Client-Chosen Aliases

A reporting screen allows picking columns:

- `orderNumber`.
- `status`.
- `totalAmount`.
- `createdAt`.

You can build Criteria `multiselect` dynamically. However, **do not accept arbitrary field name strings** from client input and pass them straight to `root.get(clientField)` without validation.

Whitelist example:

```java
public enum OrderReportColumn {
    NUMBER,
    STATUS,
    TOTAL_AMOUNT,
    CREATED_AT
}
```

Map each option to a typed selection:

```java
private static Selection<?> selectionFor(
        Root<SalesOrder> order,
        OrderReportColumn column
) {
    return switch (column) {
        case NUMBER ->
            order.get("orderNumber").alias("orderNumber");
        case STATUS ->
            order.get("status").alias("status");
        case TOTAL_AMOUNT ->
            order.get("totalAmount").alias("totalAmount");
        case CREATED_AT ->
            order.get("createdAt").alias("createdAt");
    };
}
```

Usage:

```java
List<Selection<?>> selections = requestedColumns.stream()
    .distinct()
    .map(col -> selectionFor(order, col))
    .toList();

cq.multiselect(selections);
```

Notes:

- The selection list must not be empty if the query contract requires at least one column.
- Explicit aliases must be unique.
- Use a whitelisted column list; do not expose arbitrary internal attributes to clients.
- When a query selects a variable set of columns, **a fixed DTO may not fit**; use a report row structure with dedicated metadata.
- Each column's Java type must be explicitly declared/interpreted.
- Do not let clients pick deep `JOIN`s arbitrarily that alter cardinality or cross permission boundaries.

### 28.1. Generic Result Schema

A dynamic report can return:

```java
public record ReportColumn(
    String key,
    String label,
    Class<?> javaType
) { }

public record ReportRow(
    Map<String, Object> values
) { }
```

The repository can map `Tuple` values according to the controlled alias list, then serialize to JSON/CSV per the report schema.

Note that `Map<String, Object>` at the boundary provides less static type safety than a DTO. In return, it accommodates non-fixed column sets. For stable business APIs, prefer typed DTOs.

## 29. SQL Injection and Authorization in Projections

The Criteria API constructs queries via objects, but that does not make every dynamic operation safe if clients are allowed to dictate paths and permissions.

Example:

```java
cq.where(
    cb.equal(order.get("tenantId"), authorizedTenantId)
);
```

`authorizedTenantId` must come from an authenticated source. Never accept an arbitrary `tenantId` from the client without authorization checks.

### 29.1. Tuple Can Expose Unnecessary Columns

If an endpoint only needs order number and status, do not select customer email, phone number, payment data, or internal flags and dump them into generic `Tuple` JSON simply because they are "handy."

Define **allowed selections** before building the query.

### 29.2. Parameter Values and Attribute Names Are Different

Criteria:

```java
cb.equal(
    order.get("status"),
    requestedStatus
);
```

uses the request value as an expression parameter/literal handled by the provider API, unlike manual SQL/JPQL string concatenation.

However, the path name `"status"` is part of the query structure. When using dynamic field names, whitelist them rather than trusting input.

### 29.3. Multi-Tenant Aggregates Are Still Sensitive

A report returning only:

```text
status = PAID, revenue = 500000000
```

still leaks another tenant's data if the tenant `WHERE` clause is missing. Aggregate results are not inherently safer than entity results.

## 30. Dynamic Queries: Alias Constants and Typed Extraction

When the same projection is built in multiple places, `String` aliases can suffer typos. Group aliases into constants:

```java
public final class OrderTupleAliases {

    public static final String ID = "orderId";
    public static final String NUMBER = "orderNumber";
    public static final String CUSTOMER = "customerName";
    public static final String STATUS = "status";
    public static final String AMOUNT = "totalAmount";
    public static final String CREATED_AT = "createdAt";

    private OrderTupleAliases() {
    }
}
```

Usage:

```java
cq.multiselect(
    order.get("id").alias(OrderTupleAliases.ID),
    order.get("totalAmount").alias(OrderTupleAliases.AMOUNT)
);
```

Reading:

```java
Long id =
    row.get(OrderTupleAliases.ID, Long.class);

BigDecimal amount =
    row.get(OrderTupleAliases.AMOUNT, BigDecimal.class);
```

This reduces alias typos, though it does not turn string-based `order.get("id")` into compile-time metadata access. Combine with the static metamodel for stronger path typing.

### 30.1. Named and Typed Tuple Extraction Helper

You can define:

```java
private static <T> T required(
        Tuple tuple,
        String alias,
        Class<T> type
) {
    T value = tuple.get(alias, type);

    if (value == null) {
        throw new IllegalStateException(
            "Required tuple value is null: " + alias
        );
    }

    return value;
}
```

Usage:

```java
Long id = required(
    tuple,
    OrderTupleAliases.ID,
    Long.class
);
```

This helper is **only appropriate for required columns**. Do not apply it to nullable selections from `LEFT JOIN` or aggregates.

### 30.2. Do Not Mask Type Errors

Avoid helpers like:

```java
private static String readAny(Tuple row, String alias) {
    Object value = row.get(alias);
    return String.valueOf(value);
}
```

if the domain needs `BigDecimal`, `Instant`, or enums preserved. Coercing everything to `String` loses type information and leads to downstream serialization or calculation errors.

## 31. Tuple and Performance: Fewer Columns Does Not Guarantee Speed

A projection selecting four columns can be lighter than hydrating a full entity, yet performance still depends on:

- Row count.
- `JOIN` cardinality.
- `WHERE`, `ORDER BY`, `GROUP BY` structure.
- Indexes and query plans.
- Sorting/aggregation cost.
- DTO mapping overhead.
- Database/network RTT.
- Pagination structure.
- Additional queries triggered when subsequent code accesses entity relationships.
- Ability to leverage covering indexes or expression indexes.

### 31.1. Projection Shines for Read-Only Data

A page of 20 `Orders` × 6 columns is typically lighter than loading 20 `Order` entities with unneeded associations. Yet if the query joins a large collection, it can still return thousands of joined rows.

**Optimizing `SELECT` columns and optimizing `FROM`/`JOIN` cardinality are two separate tasks.**

### 31.2. Do Not Cram Every Query into One "Super Tuple" Report

A query selecting:

- Orders.
- Customer name.
- All SKUs.
- Total amount.
- Comment count.
- Returned item count.

can suffer severe row multiplication across multiple collection `JOIN`s. Splitting into:

1. Querying the `Order` summary page.
2. Querying aggregates grouped by `Order` IDs.
3. Assembling DTOs in memory.

is often clearer and more efficient than one wide query.

### 31.3. Count Queries Can Be a Separate Bottleneck

With pagination, `COUNT(*)` over a very large dataset with complex filters can be costly. If the product does not need an exact total on every request, consider a slice/"hasMore" response (reading `pageSize+1` rows) or keyset pagination.

That is a product/API decision, not a `Tuple`-specific feature.

### 31.4. Do Not Hold Huge List<Tuple> in Exports

For reports with millions of rows, `getResultList()` can spike memory. Consider pagination/chunking, provider/transaction-appropriate streaming/cursors, or batched reads straight to an output writer. `getResultStream()` exists in the API, yet actual memory/streaming behavior depends on the provider/driver; do not assume it acts as a low-memory cursor everywhere.

## 32. Tuple and EntityGraph/JOIN FETCH

When a query **selects only a scalar projection**:

```java
cq.multiselect(
    order.get("id").alias("id"),
    customer.get("name").alias("customerName")
);
```

you do not need `JOIN FETCH`; regular `JOIN` is usually the right tool.

If a query returns the owning entity, the fetch plan may require `EntityGraph`/`JOIN FETCH` depending on the use case. However, **do not add `JOIN FETCH` to a scalar/DTO tuple projection that does not select the owner**; in JPQL, fetched associations must belong to an owning entity present in the query result per spec semantics.

### 32.1. Good Choice for a List Screen

- `Tuple`/DTO: Order ID, status, amount, customerName.
- To-one `JOIN` `Customer`.
- Stable root pagination.
- Do not fetch `Lines`.
- Do not serialize entities.

### 32.2. Good Choice for a Detail Screen

- Query a single `SalesOrder` entity.
- Fetch `Customer` and possibly a reasonably sized `Lines` collection.
- Map to a detail DTO inside the transaction.
- Not every endpoint uses the same projection.

Fetch plans and projections should be chosen based on **what the service needs to use**, not coding habit.

## 33. Common Mistakes When Using Tuple

### 33.1. Using Object[] and Misreading Positional Order

`(String) row[0]` might be read as `orderNumber` while the first `SELECT` item is `customerName`. `Tuple` aliases make this clear.

### 33.2. Creating CriteriaQuery<Entity> and Calling multiselect with Scalars

`CriteriaQuery<SalesOrder>` expects result type `SalesOrder`, not a multi-column `Tuple`. Use `cb.createTupleQuery()` when you want `List<Tuple>`.

### 33.3. Omitting Alias Yet Calling get(String)

If `.alias("amount")` was not declared, do not expect `"amount"` to exist automatically.

### 33.4. Alias Typo

`row.get("total", BigDecimal.class)` does not match `.alias("totalAmount")`. This is a contract error, not a null value.

### 33.5. Duplicate Aliases

Two selections with the same explicit alias are invalid. Assign unique names.

### 33.6. Out-of-Range Index

A `Tuple` has two selections, yet code calls `get(2)`. Indices are 0-based.

### 33.7. Asserting the Wrong Type

`row.get("orderCount", Integer.class)` when `COUNT` returns `Long`. Use `Long.class`.

### 33.8. Assuming get(alias, Class) Parses Strings

Typed getters are not general JSON parsers/converters. Do not expect `"250000"` to automatically become `BigDecimal`.

### 33.9. Forgetting Nullable Values

`LEFT JOIN` or aggregates over empty sets can return `null`. Use wrapper/reference types and appropriate validation.

### 33.10. Assuming Tuple Is a Managed Entity

`Tuple` is a result container and cannot be `persist`ed or dirty-checked; an entity selected as one value inside a `Tuple` may be managed, but the `Tuple` itself is not.

### 33.11. Using Tuple as a Long-Term Public API Contract

This couples services/controllers to JPA aliases. Usually map to a DTO/record at the repository boundary.

### 33.12. Using JOIN FETCH to Select Scalars

No need to load entity graphs when only a few columns are required. Use a regular `JOIN`/DTO.

### 33.13. To-Many JOIN Turning One Order into Multiple Tuple Rows

Valid SQL cardinality, yet wrong expectation for `Order`-level pagination. Use `EXISTS`, grouping, or split queries.

### 33.14. COUNT(o) After LEFT JOIN When Counting Children

The root always exists and can yield 1 for a parent with zero children. Use `COUNT(child)`.

### 33.15. SUM(DISTINCT amount) to Deduplicate Orders

Deduplicates **amount values**, not `Order` entities. Design the query at the right grain.

### 33.16. Reading AVG as BigDecimal

Under standard JPQL/Criteria aggregate semantics, `AVG` returns `Double`. Handle precision/rounding intentionally.

### 33.17. Treating getResultList().size() as totalElements

That is only the size of the current result/page list. Use a separate count query or a different pagination contract.

### 33.18. ORDER BY Only createdAt

`Orders` sharing a timestamp lack deterministic order. Add an ID tie-breaker.

### 33.19. Updating SELECT Fields and Forgetting the Mapper

New aliases or types no longer match the DTO constructor. Centralize mappers and add tests.

### 33.20. Sharing the Same Predicate/Root Across Two CriteriaQueries

`Root`/`Predicate` are bound to their query. Build separate ones for data and count queries.

### 33.21. Using a TupleElement from Another Query

`tuple.get(element)` must use the element belonging to that `Tuple`'s selection; do not reuse a `Path` from another query.

### 33.22. Building Query Shapes from Unwhitelisted User Fields

Can expose internal attributes or unauthorized `JOIN` paths. Use enums/whitelists/authorization.

### 33.23. Paginating After Collection JOIN Thinking DISTINCT Always Saves You

When `JOIN` multiplies rows, `DISTINCT` may not solve all pagination, performance, and aggregation issues. Avoid collection joins when only a root page is needed.

### 33.24. Confusing Native JDBC Scalars with Criteria Entity-Path Types

Native `COUNT(*)` may return a `Number` subtype depending on the driver, whereas JPQL/Criteria `COUNT` contracts `Long`. Do not apply one rule to every query mechanism.

### 33.25. Querying Pages Without Capping pageSize

Can read uncontrolled amounts of data. Validate and cap `pageSize`.

### 33.26. Logging Entire Tuple Values

`Tuple` may contain emails, totals, personal data, or sensitive fields. Log metadata/counters where appropriate, avoiding unnecessary production payload logs.

### 33.27. Converting Every Tuple to a Map and Deserializing to a DTO

This loses static type safety, adds conversion overhead, and risks numeric/temporal serialization bugs. For fixed DTOs, map with explicit types directly.

### 33.28. Assuming Compilation Guarantees Correctness

The Java compiler does not verify all aliases, SQL semantics, join cardinality, or constructor projections; integration tests remain essential.

---

## 34. Testing Tuple Projections

To verify a projection accurately, use integration tests against the target provider/database rather than mocking `EntityManager`.

### 34.1. Testing Aliases and Types

Fixture has Order #101:

```text
orderId     = 101
orderNumber = SO-101
status      = PAID
totalAmount = 250000.00
```

Query:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<SalesOrder> order = cq.from(SalesOrder.class);

cq.multiselect(
    order.get("id").alias("orderId"),
    order.get("orderNumber").alias("number"),
    order.get("totalAmount").alias("amount")
);

cq.where(cb.equal(order.get("id"), 101L));

Tuple row = em.createQuery(cq).getSingleResult();
```

Suggested assertions:

```java
assertEquals(101L, row.get("orderId", Long.class));
assertEquals("SO-101", row.get("number", String.class));
assertEquals(
    0,
    row.get("amount", BigDecimal.class)
       .compareTo(new BigDecimal("250000.00"))
);
```

Assertions follow JUnit style; fixture setup/imports/transactions depend on your project.

### 34.2. Testing Index Access

With selections `orderId`, `number`, `amount`:

```java
assertEquals(101L, row.get(0, Long.class));
assertEquals("SO-101", row.get(1, String.class));
```

Test to understand the index contract, though long-lived business code should usually read by alias.

### 34.3. Testing TupleElement

Keep selection:

```java
Path<Long> idPath = order.get("id");

cq.multiselect(
    idPath.alias("orderId")
);
```

After query execution:

```java
Long id = tuple.get(idPath);
```

Expect `id` to match the fixture. Do not instantiate a new `Root`/`Path` after getting the `Tuple` to pass into `get`.

### 34.4. Testing NULL

Using an optional `LEFT JOIN` fixture without an association, assert the alias still exists while its value is null:

```java
assertNull(row.get("optionalLabel", String.class));
```

Contrast with a non-existent alias:

```java
assertThrows(
    IllegalArgumentException.class,
    () -> row.get("unknownAlias", String.class)
);
```

### 34.5. Testing GROUP BY and COUNT Type

Fixture has:

```text
PAID: 2 orders
NEW: 1 order
```

Assert `row.get("orderCount", Long.class)` returns `2L` or `1L` per status; do not assume `Integer`.

### 34.6. Testing Nullable SUM/AVG

Create a tenant with no matching `Orders`, run an aggregate without `GROUP BY`, and verify `COUNT=0` while `SUM` may be null. If using `COALESCE`, verify the result type and fallback value per contract.

### 34.7. Testing LEFT JOIN Child Count

Create a `Customer` with zero `Orders`. A `LEFT JOIN` + `COUNT(orders)` query must return 0, not 1.

### 34.8. Testing Pagination and Count Query

Seed 53 `Orders` with controlled `createdAt` and IDs:

- Page 0, size 20 → at most 20 rows.
- Page 1, size 20 → at most 20 rows.
- Page 2, size 20 → 13 rows.
- Count query → 53.
- No duplicate IDs across pages on an immutable fixture.
- Order matches `createdAt DESC, id DESC`.

### 34.9. Testing That To-Many JOIN Does Not Cause Wrong Count

Seed Order #101 with three `Lines`. A query joining children may produce three `Tuple` rows. If the API expects one row per `Order`, the test should catch this so you can fix the query (`EXISTS`/grouping or a different shape).

### 34.10. Testing Tenant Security

Seed `shop-a` and `shop-b` with `Orders`. Querying with `authorizedTenantId="shop-a"` must return no `Orders` from `shop-b`. For revenue aggregates, verify totals include only `shop-a`.

### 34.11. Testing Types Against the Real Database

Types such as `BigDecimal`, `Instant`, UUID, enums, and aggregates can be affected by the JPA provider, JDBC driver, and SQL dialect. For critical reports, run integration tests on a production-compatible stack to verify type conversions and results.

The tests above serve as **practical guidance within the lesson**, not an automated QA run against this Markdown document.

## 35. Guided Practice Exercises

### Exercise 1 — Creating a Three-Column Tuple

**Requirement:** Create a Criteria query returning Order ID, `orderNumber`, and `totalAmount` as a `Tuple`.

**Hint:**

```java
CriteriaQuery<Tuple> cq = cb.createTupleQuery();
Root<SalesOrder> o = cq.from(SalesOrder.class);

cq.multiselect(
    o.get("id").alias("id"),
    o.get("orderNumber").alias("number"),
    o.get("totalAmount").alias("amount")
);
```

### Exercise 2 — Reading Typed Aliases

**Requirement:** Read the result of Exercise 1.

**Hint:**

```java
Long id = row.get("id", Long.class);
String number = row.get("number", String.class);
BigDecimal amount = row.get("amount", BigDecimal.class);
```

### Exercise 3 — Reading by Index

**Question:** With `multiselect` ID, number, amount, what is the index of amount?

**Hint:** `2`, because indices are 0-based.

### Exercise 4 — Missing Alias

A query selects `o.get("totalAmount")` without an alias.

**Question:** Should you assume `tuple.get("totalAmount", BigDecimal.class)` works?

**Hint:** No. Add `.alias("totalAmount")` if you want to read by name.

### Exercise 5 — Duplicate Aliases

Two selections both have `.alias("value")`.

**Question:** What is the issue?

**Hint:** Duplicate explicit aliases within a compound selection are invalid.

### Exercise 6 — Wrong Type

`status` is `OrderStatus`, yet the code does:

```java
String s = row.get("status", String.class);
```

**Hint:** A Criteria projection over an enum path has the enum Java type; use `OrderStatus.class`, then convert to `String` at the DTO boundary if needed.

### Exercise 7 — Reading via TupleElement

**Requirement:** Retain `Path<BigDecimal> amountPath` from the Criteria query and read the value without using an alias.

**Hint:**

```java
Path<BigDecimal> amountPath = o.get("totalAmount");

cq.multiselect(amountPath.alias("amount"));

BigDecimal amount = row.get(amountPath);
```

### Exercise 8 — Multi-Column JPQL

```jpql
select o.id, o.orderNumber from SalesOrder o
```

**Question:** What is the default result type of a multi-expression query?

**Hint:** Typically `Object[]` per row when using a JPQL `Query` without a constructor expression.

### Exercise 9 — Tuple vs Entity

**Question:** Can you call `em.persist(tuple)` to save changes on a `Tuple`?

**Hint:** No. `Tuple` is not an entity.

### Exercise 10 — JOIN Customer

**Requirement:** Add `customerName` to the `Tuple` without loading the entire `Customer` graph.

**Hint:**

```java
Join<SalesOrder, Customer> c = o.join("customer");
cq.multiselect(
    o.get("id").alias("orderId"),
    c.get("name").alias("customerName")
);
```

### Exercise 11 — Nullable LEFT JOIN

**Requirement:** Read `couponCode` when an `Order` may have no `Coupon`.

**Hint:** `JoinType.LEFT`, `row.get("couponCode", String.class)`, and handle `null`.

### Exercise 12 — What Type Is COUNT?

**Question:** Does `cb.count(o)` return `Expression<Integer>` or `Expression<Long>`?

**Answer:** `Expression<Long>`.

### Exercise 13 — SUM BigDecimal

**Requirement:** Sum `totalAmount` within a status group.

**Hint:**

```java
Expression<BigDecimal> total =
    cb.sum(o.<BigDecimal>get("totalAmount"));
```

Read using `BigDecimal.class`.

### Exercise 14 — AVG

**Question:** Which type should be used to read `cb.avg(...)`?

**Hint:** `Double.class` per JPQL/Criteria aggregate semantics.

### Exercise 15 — Empty Set and SUM

**Question:** Why can `SUM` return `null` while `COUNT` returns `0`?

**Hint:** Aggregate semantics differ when there are no values to compute over.

### Exercise 16 — GROUP BY

**Requirement:** Return a `Tuple` with `status`, `orderCount`, and `sumAmount`.

**Hint:** `multiselect` three aliased expressions; `groupBy(o.get("status"))`.

### Exercise 17 — Counting Children in LEFT JOIN

A `Customer` has zero `Orders`.

**Question:** Does `COUNT(customer)` or `COUNT(ordersJoin)` represent the number of `Orders`?

**Answer:** `COUNT(ordersJoin)`.

### Exercise 18 — JOIN Multiplication

Order #101 has three `Lines`. A query selects Order ID after joining `Lines` without `DISTINCT`.

**Question:** How many `Tuple` rows can be returned for Order #101?

**Hint:** Three joined rows; it does not collapse to one merely because only the root ID is selected.

### Exercise 19 — EXISTS Instead of JOIN

**Requirement:** Find `Orders` having a `Line` with SKU `BOOK-01` without multiplying `Orders` by matching `Lines`.

**Hint:** `EXISTS` subquery combined with an outer query selecting `Order` ID/fields.

### Exercise 20 — SUM DISTINCT Amount

Two `Orders` both have amount 250000.

**Question:** Does `SUM(DISTINCT amount)` sum both `Orders`?

**Hint:** No; `DISTINCT` applies to **amount values**. Do not use it to deduplicate entities.

### Exercise 21 — DTO Mapping

**Requirement:** Convert a `Tuple` with aliases `id`, `number`, `amount` into an `OrderBrief` record.

**Hint:** Invoke the constructor using typed `tuple.get`, mapping directly in the repository.

### Exercise 22 — Constructor Projection

**Requirement:** Replace `Tuple` with `cb.construct(OrderBrief.class, ...)`.

**Hint:** `CriteriaQuery<OrderBrief>` with matching constructor parameter order.

### Exercise 23 — Pagination

**Requirement:** Fetch page 3 (zero-based index 2), `pageSize` 20.

**Hint:** `setFirstResult(40)` and `setMaxResults(20)` with a deterministic `ORDER BY`.

### Exercise 24 — Total Count

**Question:** If a page has only 13 rows, does that mean the database has 13 `Orders` in total?

**Hint:** No. Use a separate count query with the same filters.

### Exercise 25 — Stable Sorting

Two `Orders` have the same `createdAt`.

**Hint:** Add `ORDER BY createdAt DESC, id DESC`.

### Exercise 26 — CountRoot Differs from DataRoot

**Question:** Should you reuse the same `Root<SalesOrder>` from `CriteriaQuery<Tuple>` to build `CriteriaQuery<Long>` count?

**Hint:** No. `Root`/`Predicate` belong to their specific Criteria tree; create fresh ones in the count query.

### Exercise 27 — Keyset Cursor

**Requirement:** Extract `createdAt` and `id` from the last `Tuple` to build the next-page cursor.

**Hint:**

```java
Tuple last = rows.get(rows.size() - 1);

OrderCursor cursor = new OrderCursor(
    last.get("createdAt", Instant.class),
    last.get("orderId", Long.class)
);
```

Remember to handle empty rows.

### Exercise 28 — getElements

**Requirement:** Print the alias and Java type of each `Tuple` element.

**Hint:**

```java
for (TupleElement<?> element : row.getElements()) {
    System.out.println(
        element.getAlias() + " : " +
        element.getJavaType()
    );
}
```

### Exercise 29 — Native SQL and Tuple

**Question:** Do all providers support `createNativeQuery(sql, Tuple.class)` as a portable way to read aliases?

**Hint:** Do not assume so; native queries usually use `Object[]`/scalars or `@SqlResultSetMapping`, depending on requirements and provider.

### Exercise 30 — Report Security

A `Tuple` report returns only aggregate revenue without a tenant filter.

**Question:** Is it safe?

**Hint:** No; aggregates can still leak information about other tenants. Tenant predicates must come from the authorization context.

---

## 36. Quick Reference Table

| Goal | How To |
|---|---|
| Create Criteria query returning `Tuple` | `cb.createTupleQuery()` |
| Create root | `cq.from(SalesOrder.class)` |
| Select multiple columns | `cq.multiselect(...)` |
| Select `Tuple` via `CriteriaBuilder` | `cq.select(cb.tuple(...))` |
| Assign alias | `selection.alias("orderId")` |
| Read by typed alias | `tuple.get("orderId", Long.class)` |
| Read by raw alias | `tuple.get("orderId")` |
| Read by typed index | `tuple.get(0, Long.class)` |
| Read by `TupleElement` | `tuple.get(idPath)` |
| Convert to `Object[]` | `tuple.toArray()` |
| Get selection metadata | `tuple.getElements()` |
| Get alias metadata | `element.getAlias()` |
| Get Java type metadata | `element.getJavaType()` |
| JOIN `Customer` to select name | `order.join("customer")` |
| Keep `Order` with optional relation | `JoinType.LEFT` |
| Count `Orders` | `cb.count(order)`, type `Long` |
| Count unique `Orders` on JOIN | `cb.countDistinct(order.get("id"))` |
| Sum `BigDecimal` amounts | `cb.sum(order.<BigDecimal>get("totalAmount"))` |
| Average | `cb.avg(...)`, type `Double` |
| Group data | `cq.groupBy(path)` |
| Filter groups | `cq.having(predicate)` |
| Distinct results | `cq.distinct(true)` |
| Sort | `cq.orderBy(cb.desc(path), cb.desc(id))` |
| Page offset | `query.setFirstResult(offset)` |
| Page size | `query.setMaxResults(pageSize)` |
| Total count | Separate `CriteriaQuery<Long>` query |
| Direct DTO from Criteria | `cb.construct(Dto.class, ...)` |
| Direct DTO from JPQL | `select new package.Dto(...)` |
| Native SQL DTO mapping | `@ConstructorResult` |
| Filter child avoiding JOIN duplicates | `EXISTS` |
| Avoid returning JPA `Tuple` to API | Map `Tuple` to DTO in repository |

## 37. Workflow for Choosing Tuple or DTO

```text
              Need to read query results?
                         |
                         v
               Is result a full entity?
                  /               \
                 Yes               No
                 |                  |
                 v                  v
            Entity query       Single scalar?
            + fetch plan         /       \
                                Yes       No
                                 |          |
                                 v          v
                           Typed scalar   Multi-column
                                              |
                                   Fixed shape?
                                     /       \
                                   Yes        No
                                    |           |
                                    v           v
                              DTO projection   Tuple
                              or Tuple→DTO      |
                                    |            v
                                    |       Alias + type
                                    |       + metadata schema
                                    +------------+
                                                 |
                                                 v
                                       Needs pagination?
                                          /    \
                                         Yes    No
                                          |      |
                                          v      |
                                       Stable   |
                                       ORDER BY |
                                       page/count
                                          |      |
                                          +------+
                                             |
                                             v
                                       Check JOIN
                                       cardinality, NULL,
                                       types & tenant
                                             |
                                             v
                                       Build response
```

A practical workflow:

1. **Identify fields to return** before deciding on the query.
2. **Choose the root grain**: is each row an `Order`, a `Customer`, or an aggregate group?
3. **Choose the result type**: entity, scalar, `Tuple`, or DTO.
4. **If using `Tuple`, declare unique, meaningful aliases** for selections read by name.
5. **Use appropriate Java types**: `Long` for `COUNT`, `BigDecimal` for money, enum for status, `Instant` for timestamps.
6. **Handle `NULL`s intentionally** from `LEFT JOIN`/aggregates.
7. **Avoid unnecessary collection `JOIN`s** when pagination must be at the root level.
8. **Sort deterministically** when paginating.
9. **Build a separate count query** with identical filters and the right grain.
10. **Map `Tuple` to DTO** at the repository boundary if the API shape is fixed.
11. **Enforce tenant/authorization scope** in every query, including aggregates.
12. **Test against the target database/provider** with nulls, duplicate rows, multiple statuses, and varied numeric/temporal types.

## 38. Summary

Key takeaways:

1. **`Tuple` is a container for a single projection result row**, not a managed entity or default DTO.
2. **`CriteriaBuilder.createTupleQuery()`** is the explicit way to build a Criteria query returning `Tuple`.
3. **`multiselect(...)`** determines returned expressions; **`alias(...)`** enables reading by name instead of memorizing indices.
4. **`tuple.get("alias", Type.class)`** clarifies expected types and catches certain mismatches, but does not convert arbitrary values to any requested type.
5. **`tuple.get(index, Type.class)`** is valid yet coupled to `SELECT` order; indices start at 0.
6. **`tuple.get(TupleElement<T>)`** reads via the original typed selection, provided the element belongs to the resulting `Tuple`.
7. **`TupleElement.getAlias()` and `getJavaType()`** help with dynamic reports, though undeclared aliases may be null.
8. **Static metamodels** improve type checking on entity paths, while `Tuple` helps read projection results; the two layers complement each other.
9. **`COUNT` is `Long`, `AVG` is usually `Double`, and `SUM(BigDecimal)` is `BigDecimal`** per aggregate semantics; always watch for `null` on empty sets.
10. **To-many `JOIN`s can multiply `Tuple` rows**, breaking `SUM`/`COUNT` and pagination if the grain is wrong.
11. **`Tuple` does not solve pagination automatically**: deterministic `ORDER BY`, `pageSize` limits, and separate count queries are still needed.
12. **DTOs/records are usually better as service/API contracts**; `Tuple` shines in repositories/query builders or reports with dynamic shapes.
13. **`Tuple` in native SQL is not inherently portable** like Criteria API `Tuple`; for native projections, consider `Object[]` or `@SqlResultSetMapping`.
14. **Security and performance do not come automatically from projections**: tenant scopes, whitelists, query plans, and integration tests are still required.

**Conclusion:** `Tuple` is a strong option when a JPA application needs to **read multiple columns with transparent names and types**, especially in the Criteria API and dynamic filters/reports. Instead of passing obscure `Object[]` arrays across the system, assign meaningful aliases, read via typed getters or `TupleElement<T>`, handle nulls and aggregate types carefully, and convert to DTOs when the response needs a stable contract. Combining this approach with proper `JOIN` cardinality, stable pagination, and separate count queries keeps the data access layer **more controllable, maintainable, and accurate**.
