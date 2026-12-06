# Handling DISTINCT When Querying Entities and Values

In JPQL (Jakarta Persistence Query Language), the `DISTINCT` keyword is used to request **eliminating duplicate results** in the returned list. However, the concept of "duplicate" does not carry the same meaning when `SELECT` returns an entity, a single attribute, multiple expressions, or a DTO.

These are two fundamentally different queries:

~~~jpql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
~~~

~~~jpql
SELECT DISTINCT c.fullName
FROM Customer c
JOIN c.orders o
~~~

The first query targets **Customer entities distinct by identity**. The second targets **customer name strings without duplicate values**. Two customers with different IDs but the same name are kept separate in the entity result, whereas the name result may contain only one string.

When joining a one-to-many or many-to-many relationship, multiple SQL rows can correspond to the same root entity. `DISTINCT` in that context also relates to how Hibernate/JPA constructs entities from SQL, the persistence context, the difference between deduplicating **in the database** versus **in Java results**, and the limitations of `JOIN FETCH` and pagination.

This lesson examines each result shape, showing how to write JPQL, how to read Java types, scenarios where `DISTINCT` does and does not take effect, accurate counting, performance considerations, and how to choose the right query for the use case.

---

## 1. Meaning of DISTINCT in JPQL

Basic syntax:

~~~jpql
SELECT DISTINCT <selection>
FROM <entity> <alias>
WHERE <condition>
~~~

Example:

~~~jpql
SELECT DISTINCT o.status
FROM PurchaseOrder o
~~~

If the table has statuses:

~~~text
NEW
PAID
PAID
CANCELLED
PAID
~~~

then the result should represent distinct values:

~~~text
NEW
PAID
CANCELLED
~~~

The order above is illustrative only. **Without `ORDER BY`, return order is not guaranteed.**

With a `SELECT` having multiple items:

~~~jpql
SELECT DISTINCT o.status, o.totalAmount
FROM PurchaseOrder o
~~~

"Duplicate" is evaluated across **the entire tuple of a result row**, not each column independently:

| status | totalAmount |
|---|---:|
| PAID | 100000 |
| PAID | 100000 |
| PAID | 150000 |
| NEW | 100000 |

The value-distinct result is:

| status | totalAmount |
|---|---:|
| PAID | 100000 |
| PAID | 150000 |
| NEW | 100000 |

Only the repeated `(PAID, 100000)` row is collapsed. Status `PAID` can still appear in multiple rows because `totalAmount` differs.

### 1.1. Distinguishing DISTINCT from Related Concepts

| Mechanism | What does it address? |
|---|---|
| `DISTINCT` | Eliminates duplicate results based on selected expressions and query semantics |
| `GROUP BY` | Groups rows to compute aggregates or return grouped results |
| `ORDER BY` | Sorts results; does not deduplicate |
| `WHERE` | Filters rows matching a condition; does not ensure uniqueness |
| `EXISTS` | Checks existence condition; can avoid row multiplication when only filtering root entities |
| `Set<T>` in Java | Deduplicates elements by `equals/hashCode` at the Java layer, differing from JPQL DISTINCT |
| JPA Identity Map | Maintains one managed instance per entity identity within a persistence context, **which does not imply a result list cannot contain the same reference multiple times** |

Do not use `DISTINCT` to "fix" every multi-row result without first understanding why those rows were produced.

---

## 2. Illustrative Data Model

Consider a sales system comprising `Customer`, `PurchaseOrder`, and `OrderLine`:

~~~text
Customer (1) -------- (N) PurchaseOrder
                              |
                              | (1)
                              |
                              +------ (N) OrderLine
~~~

### 2.1. Customer Entity

~~~java
package com.example.sales.domain;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(nullable = false)
    private String email;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {}

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }
}
~~~

### 2.2. PurchaseOrder Entity

~~~java
package com.example.sales.domain;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() {
        return id;
    }

    public Customer getCustomer() {
        return customer;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
~~~

~~~java
package com.example.sales.domain;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
~~~

### 2.3. OrderLine Entity

~~~java
package com.example.sales.domain;

import jakarta.persistence.*;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public String getProductCode() {
        return productCode;
    }

    public int getQuantity() {
        return quantity;
    }
}
~~~

The classes in the examples are placed in their corresponding files; query sections assume a valid `EntityManager em` and persisted data. Examples focus on reading and omit data-creation constructors and persist calls to keep `DISTINCT` semantics clear.

### 2.4. Sample Data

**customers**

| id | full_name | email |
|---:|---|---|
| 1 | An | an1@example.test |
| 2 | Bình | binh@example.test |
| 3 | An | an3@example.test |

There are **three distinct Customers**, but only **two fullName values**.

**purchase_orders**

| id | customer_id | status | total_amount |
|---:|---:|---|---:|
| 101 | 1 | NEW | 120000 |
| 102 | 1 | PAID | 200000 |
| 103 | 2 | PAID | 180000 |
| 104 | 3 | PAID | 200000 |

**order_lines**

| id | order_id | product_code | quantity |
|---:|---:|---|---:|
| 501 | 101 | BOOK-1 | 1 |
| 502 | 101 | PEN-1 | 2 |
| 503 | 102 | BOOK-1 | 1 |
| 504 | 104 | BOOK-1 | 2 |

Order 101 has two lines, Order 102 has one line, Order 103 has no lines, Order 104 has one line.

With this data, four different forms of duplication become clear:

1. One Customer appears in multiple Orders.
2. Two distinct Customers share the same name An.
3. One Order appears on multiple rows when joining OrderLine.
4. Two distinct Orders share the same `status=PAID` and `totalAmount=200000`.

---

## 3. Why Can JOIN Create Duplicate Rows?

Query:

~~~jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
~~~

At the relational level, JOIN produces an intermediate row for each `(PurchaseOrder, OrderLine)` pair matching the condition.

From the sample data:

| JOIN Row | Order ID | Line ID |
|---:|---:|---:|
| 1 | 101 | 501 |
| 2 | 101 | 502 |
| 3 | 102 | 503 |
| 4 | 104 | 504 |

Order 101 appears twice because it has two OrderLines. Order 103 does not appear because `JOIN` defaults to inner join and Order 103 has no lines.

Noticeably: there are **four JOIN rows** but only **three Order identities**: 101, 102, and 104.

### 3.1. DISTINCT on Root Entity

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
~~~

In terms of JPQL results, the query should return each matching PurchaseOrder **once**:

~~~text
Order 101
Order 102
Order 104
~~~

Order 103 is absent because the INNER JOIN condition already excluded it. `DISTINCT` cannot bring back a row that was eliminated by the JOIN.

### 3.2. DISTINCT on ID Column

~~~jpql
SELECT DISTINCT o.id
FROM PurchaseOrder o
JOIN o.lines l
~~~

The result consists of `Long` values:

~~~text
101
102
104
~~~

Here the query **does not return entities**, only scalar IDs. Although the number of IDs matches the number of distinct entities in the example, the two result types are not the same.

### 3.3. DISTINCT on Product Code

~~~jpql
SELECT DISTINCT l.productCode
FROM PurchaseOrder o
JOIN o.lines l
~~~

Result:

~~~text
BOOK-1
PEN-1
~~~

Code `BOOK-1` appears in three OrderLines but is returned only once in the distinct value set.

### 3.4. DISTINCT on Both ID and Product Code

~~~jpql
SELECT DISTINCT o.id, l.productCode
FROM PurchaseOrder o
JOIN o.lines l
~~~

Result:

| o.id | l.productCode |
|---:|---|
| 101 | BOOK-1 |
| 101 | PEN-1 |
| 102 | BOOK-1 |
| 104 | BOOK-1 |

The query still has **four rows** because there are no duplicate `(orderId, productCode)` pairs in the sample data. Adding `DISTINCT` does not guarantee one row per Order when `SELECT` also includes values from the "many" side.

---

## 4. DISTINCT When Selecting Entities

This form is widely used when querying entities across a one-to-many or many-to-many relationship.

### 4.1. JPQL and Java

~~~java
List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        JOIN o.lines l
        ORDER BY o.id
        """,
        PurchaseOrder.class
    )
    .getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(order.getId());
}
~~~

According to the sample data, the expected ID sequence is:

~~~text
101
102
104
~~~

Explanation:

- `o` is an entity-valued expression.
- `DISTINCT o` requests eliminating entity results with duplicate identities.
- `PurchaseOrder.class` is the `TypedQuery` result type.
- `ORDER BY o.id` gives the results a clear order.
- Each entity in the list is managed by JPA while inside an active persistence context.

### 4.2. What Is Entity Identity?

A JPA entity has an identity determined by its entity type and primary key. Two Orders with IDs 101 and 102 are **two different entities**, even if all their non-ID attributes have identical values.

Example:

~~~text
Order 102:
  id=102, status=PAID, totalAmount=200000

Order 104:
  id=104, status=PAID, totalAmount=200000
~~~

Even though `status` and `totalAmount` match, `SELECT DISTINCT o` **does not merge** these two entities into one. They differ in primary key.

Conversely, Order 101 repeats twice across two JOIN rows yet remains **one entity identity**.

### 4.3. The Persistence Context Is Not DISTINCT

Within a persistence context:

~~~java
PurchaseOrder first =
    em.find(PurchaseOrder.class, 101L);

PurchaseOrder second =
    em.find(PurchaseOrder.class, 101L);

System.out.println(first == second); // true
~~~

JPA maintains one managed instance for identity `(PurchaseOrder, 101)` within the same context. However, that **does not inherently forbid a List from containing that reference multiple times**.

A result list can in principle contain:

~~~text
[
  reference-to-Order-101,
  reference-to-Order-101,
  reference-to-Order-102
]
~~~

Both of the first two elements may point to the same Java object, yet the list still has three elements. **Duplicate references in a List** and **duplicate managed instances in a persistence context** are two separate issues.

Some providers/versions automatically deduplicate root entities in certain query types, especially collection fetch joins. Do not rely on that internal behavior to infer that JPA's identity map automatically eliminates all duplicate result rows.

### 4.4. Do Not Use equals/hashCode to Define Entity DISTINCT

If an entity implements `equals()` comparing by customer code or another field, it does not alter what `SELECT DISTINCT o` examines in JPQL by **entity identity**.

For instance, two `PurchaseOrder` entities with different IDs but identical totalAmount remain two entities. That is not a case for putting them into a `HashSet<PurchaseOrder>` and concluding the ORM result matches JPA.

`HashSet` uses Java `equals/hashCode`; `DISTINCT` in JPQL follows query and provider semantics, and SQL may perform deduplication over the selected column set.

---

## 5. DISTINCT When Selecting Scalar Attributes

A scalar projection has an expression returning a Java value instead of an entity.

### 5.1. Selecting Distinct Statuses

~~~java
List<OrderStatus> statuses = em.createQuery(
        """
        SELECT DISTINCT o.status
        FROM PurchaseOrder o
        ORDER BY o.status
        """,
        OrderStatus.class
    )
    .getResultList();
~~~

Result as a value set:

~~~text
NEW
PAID
~~~

If there is a CANCELLED Order, status CANCELLED will be included. `@Enumerated(EnumType.STRING)` makes the database store status names, yet the JPQL projection still returns the Java enum `OrderStatus`.

### 5.2. Selecting Customer Names

~~~java
List<String> names = em.createQuery(
        """
        SELECT DISTINCT c.fullName
        FROM Customer c
        ORDER BY c.fullName
        """,
        String.class
    )
    .getResultList();
~~~

There are three Customers, but only two names:

~~~text
An
Bình
~~~

This is precisely why you should not view this query as "get all unique customers". It fetches **unique name strings**, so two people sharing the same name are collapsed.

### 5.3. Selecting Customer IDs

~~~java
List<Long> ids = em.createQuery(
        """
        SELECT DISTINCT c.id
        FROM Customer c
        ORDER BY c.id
        """,
        Long.class
    )
    .getResultList();
~~~

Result:

~~~text
1
2
3
~~~

If a query only reads `Customer` from the customers table without a row-multiplying JOIN, `c.id` is already a unique primary key, so `DISTINCT` may be unnecessary. It is more useful when joining child tables or when the expression can genuinely repeat.

### 5.4. DISTINCT on a Computed Expression

~~~java
List<String> normalizedNames = em.createQuery(
        """
        SELECT DISTINCT UPPER(c.fullName)
        FROM Customer c
        ORDER BY UPPER(c.fullName)
        """,
        String.class
    )
    .getResultList();
~~~

The result consists of **values after applying UPPER**, not original names. Thus uppercase/lowercase variants can collapse into a single output string.

However, DBMS collation and string comparison rules can still affect which values are considered equal in SQL; `UPPER` is not a universal Unicode/person-name normalization solution for every language.

### 5.5. DISTINCT with NULL

If the selected attribute is nullable:

~~~jpql
SELECT DISTINCT c.middleName
FROM Customer c
~~~

multiple null rows in the data are usually represented by **one null value** in the DISTINCT result under SQL semantics. This is not a `NULL = NULL` comparison inside a WHERE clause; it is DISTINCT's duplicate-row elimination rule.

Additionally distinguish:

~~~jpql
SELECT COUNT(DISTINCT c.middleName)
FROM Customer c
~~~

`COUNT(DISTINCT ...)` typically **does not count null values**. Thus the element count of `SELECT DISTINCT ...` can differ from `COUNT(DISTINCT ...)` if the list contains nulls.

Example values:

~~~text
null
null
"Văn"
"Thị"
"Văn"
~~~

- `SELECT DISTINCT middleName` can return `null, "Văn", "Thị"`: three items when inspecting the list result.
- `COUNT(DISTINCT middleName)` returns 2 because null values are not counted.

The illustrative Customer schema has no `middleName`; this example applies to other entities having a corresponding nullable field.

---

## 6. DISTINCT When Selecting Multiple Expressions

When a `SELECT` has multiple items, a typical result row is `Object[]` or mapped into a DTO/Tuple.

### 6.1. Pair of status and totalAmount

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT DISTINCT o.status, o.totalAmount
        FROM PurchaseOrder o
        ORDER BY o.status, o.totalAmount
        """,
        Object[].class
    )
    .getResultList();

for (Object[] row : rows) {
    OrderStatus status = (OrderStatus) row[0];
    BigDecimal amount = (BigDecimal) row[1];

    System.out.printf("%s: %s%n", status, amount);
}
~~~

With the sample data:

| status | totalAmount |
|---|---:|
| NEW | 120000 |
| PAID | 180000 |
| PAID | 200000 |

Orders 102 and 104 share the same status and totalAmount, producing the same result pair. `DISTINCT` merges them, **even though they are two different Orders**.

### 6.2. Adding ID Changes the Duplication Criterion

~~~jpql
SELECT DISTINCT o.id, o.status, o.totalAmount
FROM PurchaseOrder o
~~~

Now the result keeps both Orders 102 and 104 because their IDs differ:

~~~text
(101, NEW, 120000)
(102, PAID, 200000)
(103, PAID, 180000)
(104, PAID, 200000)
~~~

When needing one row per Order, including the ID in the projection prevents merging distinct Orders that happen to share other attributes.

### 6.3. Duplication by Tuple, Not Per Column

Example:

~~~text
(A, 1)
(A, 2)
(B, 1)
(A, 1)
~~~

`DISTINCT` removes the repeated `(A, 1)` row; it does not delete all rows having A in column one or 1 in column two. A common mistake is thinking:

~~~jpql
SELECT DISTINCT o.status, o.totalAmount
~~~

means "exactly one row per status, with an arbitrary totalAmount". Incorrect.

If you want **exactly one row per status and a total amount**, use:

~~~jpql
SELECT o.status, SUM(o.totalAmount)
FROM PurchaseOrder o
GROUP BY o.status
~~~

### 6.4. Combining Entity and Scalar

~~~java
List<Object[]> rows = em.createQuery(
        """
        SELECT DISTINCT o, l.productCode
        FROM PurchaseOrder o
        JOIN o.lines l
        ORDER BY o.id, l.productCode
        """,
        Object[].class
    )
    .getResultList();
~~~

Each row contains an entity `o` and a scalar `l.productCode`. If Order 101 has BOOK-1 and PEN-1, two distinct tuples result:

~~~text
(Order 101, BOOK-1)
(Order 101, PEN-1)
~~~

Both are kept. **`DISTINCT` does not guarantee one row per Order because the second expression differs.**

If you only want Orders that have order lines, remove `l.productCode` from SELECT:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
~~~

Or consider `EXISTS` when only needing to check relationship existence.

---

## 7. SELECT DISTINCT NEW DTO

In applications, many queries return DTOs instead of entities. Example:

~~~java
package com.example.sales.dto;

import com.example.sales.domain.OrderStatus;
import java.math.BigDecimal;

public record OrderSnapshot(
    OrderStatus status,
    BigDecimal totalAmount
) {}
~~~

JPQL:

~~~java
List<OrderSnapshot> snapshots = em.createQuery(
        """
        SELECT DISTINCT NEW com.example.sales.dto.OrderSnapshot(
            o.status,
            o.totalAmount
        )
        FROM PurchaseOrder o
        ORDER BY o.status, o.totalAmount
        """,
        OrderSnapshot.class
    )
    .getResultList();
~~~

Projection meaning:

- Each DTO holds status and totalAmount.
- Two Orders with the same value pair do not need to produce two distinct result records.
- `OrderSnapshot` is not a managed entity.
- Modifying the DTO does not trigger dirty checking to update PurchaseOrder.

### 7.1. DISTINCT Does Not Simply Rely on DTO equals()

Do not deduce that `SELECT DISTINCT NEW ...` means JPA simply instantiates all DTOs and puts them into a `HashSet<DTO>` using Java `equals/hashCode`.

DISTINCT semantics belong to JPQL; the provider can translate it into SQL DISTINCT on the underlying expressions, process intermediate results, or combine mechanisms. A record having value-based `equals()` is a Java convenience, **not a prerequisite for declaring JPQL DISTINCT**.

Depending on projection structure and provider, inspect actual SQL when tuning performance.

### 7.2. Include ID in DTO If Entity Distinction Is Needed

DTO:

~~~java
package com.example.sales.dto;

import com.example.sales.domain.OrderStatus;
import java.math.BigDecimal;

public record OrderRow(
    Long orderId,
    OrderStatus status,
    BigDecimal totalAmount
) {}
~~~

JPQL:

~~~jpql
SELECT DISTINCT NEW com.example.sales.dto.OrderRow(
    o.id, o.status, o.totalAmount
)
FROM PurchaseOrder o
~~~

Orders 102 and 104 are not collapsed because their IDs differ. In a query from a single Order table without row multiplication, DISTINCT may be redundant since `o.id` is already unique.

### 7.3. Do Not Expect DTOs to Synchronize Like Entities

~~~java
OrderRow row = ...; // Projection result.
~~~

A DTO only represents read data. It carries no entity identity in the persistence context and cannot save modifications via dirty checking. If you need to change an Order's status:

~~~java
PurchaseOrder managed =
    em.find(PurchaseOrder.class, row.orderId());
~~~

then invoke business methods within an appropriate transaction.

### 7.4. DISTINCT on Projections vs Aggregates

You can write:

~~~jpql
SELECT DISTINCT NEW com.example.sales.dto.OrderSnapshot(
    o.status,
    o.totalAmount
)
FROM PurchaseOrder o
~~~

but if the goal is **reporting by status**, use `GROUP BY` to express groups and aggregate operations. `DISTINCT` and `GROUP BY` are not interchangeable merely because both sometimes reduce row counts.

---

## 8. COUNT and COUNT DISTINCT

When counting is needed, do not load all entities into Java and call `distinct().count()` if you only want the number. JPQL has `COUNT` and `COUNT(DISTINCT ...)` aggregates.

### 8.1. Counting JOIN Rows

~~~java
Long joinRows = em.createQuery(
        """
        SELECT COUNT(o)
        FROM PurchaseOrder o
        JOIN o.lines l
        """,
        Long.class
    )
    .getSingleResult();
~~~

With the sample data, the result is `4L`:

- Order 101 contributes 2 rows.
- Order 102 contributes 1 row.
- Order 104 contributes 1 row.
- Order 103 contributes 0 rows.

This is **the number of relational rows after JOIN**, not the number of Orders with at least one line.

### 8.2. Counting Non-Duplicate Root Entities

~~~java
Long orderCount = em.createQuery(
        """
        SELECT COUNT(DISTINCT o.id)
        FROM PurchaseOrder o
        JOIN o.lines l
        """,
        Long.class
    )
    .getSingleResult();
~~~

The result is `3L`: Orders 101, 102, and 104.

In some cases JPQL also allows `COUNT(DISTINCT o)` on an entity-valued expression per provider/specification rules. Using `o.id` when counting single-key identities explicitly names the identifier column; with composite keys, verify SQL/dialect support and suitable query syntax.

### 8.3. Counting Distinct Scalar Values

~~~java
Long distinctStatuses = em.createQuery(
        """
        SELECT COUNT(DISTINCT o.status)
        FROM PurchaseOrder o
        """,
        Long.class
    )
    .getSingleResult();
~~~

With statuses NEW and PAID: returns `2L`.

Similarly:

~~~jpql
SELECT COUNT(DISTINCT c.fullName)
FROM Customer c
~~~

returns 2 for names An and Bình, despite having 3 Customers.

### 8.4. COUNT(DISTINCT ...) Is Not Always Equal to SELECT DISTINCT Size

With a nullable field:

~~~jpql
SELECT DISTINCT c.middleName
FROM Customer c
~~~

may return one null element.

However:

~~~jpql
SELECT COUNT(DISTINCT c.middleName)
FROM Customer c
~~~

does not count null as a separate value in the COUNT aggregate.

Furthermore, you cannot infer the number of distinct Orders from `COUNT(DISTINCT status)` if multiple Orders share statuses.

### 8.5. No Simple Portable Multi-Column COUNT DISTINCT

Some DBMSs have extensions:

~~~sql
-- DBMS-dependent multi-column syntax:
COUNT(DISTINCT column_a, column_b)
~~~

However, portable JPQL does not provide a universal mechanism for writing `COUNT(DISTINCT a, b)` identically across all providers/dialects.

If you need **to count distinct pairs**, consider:

- Adjusting the data model so the counted item has a natural/unique key.
- JPQL `GROUP BY` and counting results as required when data size is moderate.
- A native SQL subquery `SELECT COUNT(*) FROM (SELECT DISTINCT a,b ...)` in an appropriate DBMS.
- A provider-supported specialized query with verified portability.

Do not substitute `COUNT(DISTINCT a)` if `b` also participates in defining pair uniqueness.

---

## 9. DISTINCT and GROUP BY

Two queries:

~~~jpql
SELECT DISTINCT o.status
FROM PurchaseOrder o
~~~

and:

~~~jpql
SELECT o.status
FROM PurchaseOrder o
GROUP BY o.status
~~~

can return the same set of statuses. However, they serve different **purposes**:

- `DISTINCT`: selects unique status values.
- `GROUP BY`: creates groups so aggregate values can be computed per status.

Example:

~~~jpql
SELECT o.status, COUNT(o), SUM(o.totalAmount)
FROM PurchaseOrder o
GROUP BY o.status
~~~

With the sample data:

| status | count | total |
|---|---:|---:|
| NEW | 1 | 120000 |
| PAID | 3 | 580000 |

Here `GROUP BY` properly expresses "one row per status", with counts/totals. There is no need to mechanically add `DISTINCT` when groups already uniquely determine result rows.

### 9.1. DISTINCT Does Not Pick a Representative Record per Group

If you want "the newest Order of each Customer", you cannot write:

~~~jpql
SELECT DISTINCT o.customer
FROM PurchaseOrder o
ORDER BY o.createdAt DESC
~~~

and expect the newest Order to be picked for each customer. The SELECT only returns Customer, not a representative Order; adding DISTINCT does not define selecting one Order within each group.

To get the latest Order per customer, a dedicated query design is required:

- Correlated subquery with `MAX(createdAt)` and tie-breaker rules on timestamp ties.
- Window functions via native SQL on a supporting DBMS.
- Querying by IDs of Orders selected in a separate query step.

Do not use DISTINCT as a substitute for `ROW_NUMBER() OVER (PARTITION BY ...)`. Standard JPA JPQL does not define SQL-style window function syntax across every version/provider.

### 9.2. DISTINCT Does Not Fix Duplicate Data in Tables

If a table contains two unwanted duplicate business records, SELECT DISTINCT can mask the defect on screen. However, it creates no constraint and does not prevent concurrent requests from writing duplicates next time.

For example, `Customer.email` needs to be unique:

~~~sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_email UNIQUE (email);
~~~

Data must be cleaned up and constraints deployed properly before enforcing them in production. `DISTINCT` is a query tool, whereas unique constraints protect **data uniqueness**.

---

## 10. DISTINCT and Collection JOIN FETCH

This is one of the most confusing scenarios in Hibernate/JPA.

Suppose you want to load PurchaseOrder along with all its OrderLines:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        LEFT JOIN FETCH o.lines
        ORDER BY o.id
        """,
        PurchaseOrder.class
    )
    .getResultList();
~~~

`LEFT JOIN FETCH` is chosen to keep Orders with no lines while loading the `lines` collection in the same fetch plan.

### 10.1. SQL JOIN Needs Multiple Rows to Build Collections

A conceptually equivalent SQL statement could be:

~~~sql
SELECT o.id, o.status, o.total_amount,
       l.id, l.product_code, l.quantity
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
ORDER BY o.id;
~~~

Order 101 has two lines, so SQL returns two rows with the same Order ID but different Line IDs.

The provider needs both rows to construct:

~~~text
PurchaseOrder 101
  ├─ OrderLine 501
  └─ OrderLine 502
~~~

If the database applies `DISTINCT` over **all SELECT columns**, the two rows are not identical because Line ID 501 differs from 502. SQL DISTINCT cannot drop one row and still retain both OrderLines needed for the collection.

### 10.2. Root Entity Deduplication at the ORM Layer

After reading the SQL rows, the ORM can assemble:

~~~text
Root list to return:
  Order 101
  Order 102
  Order 103
  Order 104

Collections:
  101 -> [501,502]
  102 -> [503]
  103 -> []
  104 -> [504]
~~~

Here each root entity is returned once, while collections retain their related elements.

Root result deduplication **differs** from SQL DISTINCT removing rows identical across the entire SELECT list. The two layers serve separate roles.

### 10.3. Note on Hibernate 5 and Hibernate 6

Hibernate's specific behavior changed between generations:

- **Hibernate 5**: when fetch joining a collection, the result list could contain the same root reference multiple times without JPQL `DISTINCT`. Using `SELECT DISTINCT o` was a common way to eliminate duplicate root entities in results.
- **Hibernate 6**: Hibernate automatically deduplicates root entities in the results of collection `JOIN FETCH` queries, so writing `DISTINCT` solely for root deduplication in this scenario is not strictly necessary.
- Whether JPQL `DISTINCT` is pushed down to SQL and the options controlling it also vary by version. The hint `hibernate.query.passDistinctThrough` existed in Hibernate 5 versions; it should not be treated as a portable solution or kept verbatim in Hibernate 6.

**Do not port a "Hibernate 5 trick" directly to Hibernate 6** without checking the SQL and semantics of the running version.

Even though Hibernate 6 automatically deduplicates roots in collection fetch joins, do not deduce that it automatically deduplicates all duplicate scalar values or tuples in every JPQL query without DISTINCT.

### 10.4. Why Adding SQL DISTINCT Can Be Costly?

The database may have to sort/hash to eliminate duplicate rows. With a one-to-many fetch join, many rows already differ by Line ID, so SQL `DISTINCT` may not meaningfully reduce the SQL row count returned.

Costs can include:

- Sorting or hash aggregation.
- Temporary memory and disk spill for large result sets.
- Network transfer for many joined rows.
- ORM materialization of a large entity graph.

Net impact depends on selected column count, cardinality, and execution plan. Do not conclude `DISTINCT` always speeds things up or slows them down; inspect generated SQL and DBMS-appropriate `EXPLAIN ANALYZE`.

### 10.5. Do Not Use JOIN FETCH Merely to Filter Data

If you only need Orders containing a line for product BOOK-1:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.productCode = :sku
~~~

This is a **regular JOIN** to filter Orders, not asking to load all lines. If replaced with `JOIN FETCH o.lines l` and `WHERE l.productCode = :sku`, there is a risk of fetching only a **partial collection** matching the condition, leaving the object graph in the persistence context awkward to use depending on the provider.

When you need to filter Orders yet load **all lines** of the matching Orders, use a two-step query or a separate fetch plan. Do not use DISTINCT to resolve a collection improperly restricted by a conditional fetch join.

---

## 11. DISTINCT and Pagination: Caution with JOIN FETCH

Suppose a screen needs 20 Orders per page and each Order has 1–10 lines. A query like:

~~~java
List<PurchaseOrder> page = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        LEFT JOIN FETCH o.lines
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        PurchaseOrder.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

can run into issues:

- SQL JOIN generates multiple rows for the same Order.
- If `LIMIT 20` is applied directly at the SQL join-row level, the page may contain only a few Orders and collections may be incomplete.
- Some Hibernate versions choose to paginate **in memory** when collection fetch joining to protect correctness, resulting in loading vast numbers of rows before taking 20 root entities.
- JPQL DISTINCT does not automatically resolve the conflict between SQL row count and paginated root entity count.

With Hibernate, settings exist to warn or fail on pagination over collection fetch, depending on version; applications should actively avoid the risky query pattern rather than relying solely on warnings.

### 11.1. Approach 1 — Paginate by Entity ID First

Step 1: fetch 20 Order IDs with a query that does not fetch collections:

~~~java
List<Long> orderIds = em.createQuery(
        """
        SELECT o.id
        FROM PurchaseOrder o
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        Long.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

Step 2: load Orders and collections for that small set of IDs:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT DISTINCT o
        FROM PurchaseOrder o
        LEFT JOIN FETCH o.lines
        WHERE o.id IN :ids
        """,
        PurchaseOrder.class
    )
    .setParameter("ids", orderIds)
    .getResultList();
~~~

Then, if exact page order is needed, re-sort **by the order of orderIds** in Java; `IN (...)` does not guarantee preserving input ID order.

Simple example:

~~~java
Map<Long, Integer> positions = new HashMap<>();

for (int i = 0; i < orderIds.size(); i++) {
    positions.put(orderIds.get(i), i);
}

orders.sort(Comparator.comparingInt(
    o -> positions.get(o.getId())
));
~~~

If `orderIds` is empty, do not run an `IN :ids` query with an empty list without knowing how the provider handles it; return `List.of()` immediately.

Two queries can observe database state at two different moments depending on isolation/transaction; when strict snapshot consistency is required, design appropriate transaction isolation or consistent reading mechanisms.

### 11.2. Approach 2 — DTO Page Instead of Entity Graph

If the screen only needs ID, customer name, and amount:

~~~java
List<OrderListRow> page = em.createQuery(
        """
        SELECT NEW com.example.sales.dto.OrderListRow(
            o.id,
            c.fullName,
            o.totalAmount
        )
        FROM PurchaseOrder o
        JOIN o.customer c
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        OrderListRow.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

DTO:

~~~java
package com.example.sales.dto;

import java.math.BigDecimal;

public record OrderListRow(
    Long orderId,
    String customerName,
    BigDecimal totalAmount
) {}
~~~

Because the relationship from Order to Customer is many-to-one, this JOIN does not multiply root rows the way joining a collection does. No need to fetch all lines just to render an order list table.

### 11.3. Approach 3 — EXISTS When Only Filtering by Collection

If you want Orders having at least one BOOK-1 line where each Order appears once, avoid joining the root with the collection:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        WHERE EXISTS (
            SELECT l.id
            FROM OrderLine l
            WHERE l.order = o
              AND l.productCode = :sku
        )
        ORDER BY o.createdAt DESC, o.id DESC
        """,
        PurchaseOrder.class
    )
    .setParameter("sku", "BOOK-1")
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

Each Order in the outer query is evaluated against the existence condition. The query does not multiply root rows merely because one Order has multiple lines of the same SKU.

EXISTS is not always faster than JOIN DISTINCT: the optimizer may transform them equivalently or choose a different plan. However, EXISTS usually expresses the "has at least one related record" intent directly and avoids duplicate roots from outer joins.

---

## 12. DISTINCT and COUNT for Pagination

With an entity list filtered through a collection JOIN:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.productCode = :sku
ORDER BY o.id
~~~

the corresponding count query is usually:

~~~jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.productCode = :sku
~~~

Do not use:

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.productCode = :sku
~~~

if an Order can have multiple OrderLines with the same SKU. `COUNT(o)` counts post-JOIN rows, so it can exceed the number of distinct Orders.

### 12.1. Count Queries Should Not Fetch Join

A query:

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o
JOIN FETCH o.lines
~~~

is not the right way to count. `FETCH JOIN` exists to load associations of selected owner entities, whereas `COUNT(o)` returns a scalar. Providers may reject it or produce unintended behavior.

The right way to count is a regular `JOIN` with appropriate COUNT, or `EXISTS`:

~~~jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.productCode = :sku
)
~~~

### 12.2. Count DISTINCT o.id with Composite Keys

If an entity has `@EmbeddedId`, `COUNT(DISTINCT e.id)` may require multiple SQL columns. Not every DBMS/provider translates distinct expressions on composite keys identically.

When an application has composite PKs and wants to count distinct entities, inspect generated SQL or query using an appropriate unique identifying attribute, subquery, or native SQL if needed. Do not force non-portable `COUNT(DISTINCT a,b)` syntax across all JPA dialects.

---

## 13. DISTINCT and ORDER BY: Limitations to Understand

With a single scalar:

~~~jpql
SELECT DISTINCT o.status
FROM PurchaseOrder o
ORDER BY o.status
~~~

this is clear usage: sorting by the selected expression itself.

However, with:

~~~jpql
SELECT DISTINCT o.status
FROM PurchaseOrder o
ORDER BY o.createdAt
~~~

a single status can correspond to many different `createdAt` values. So "which timestamp" should be used to sort a collapsed status row?

Many DBMSs restrict `ORDER BY` on expressions not in SELECT when DISTINCT is present; JPQL also has rules on ordered expressions. This query can be rejected by the provider/database or lack the semantics the author expected.

### 13.1. If You Want Statuses Ordered by Latest Timestamp

Instead of relying on DISTINCT with an indeterminate representative row:

~~~jpql
SELECT o.status, MAX(o.createdAt)
FROM PurchaseOrder o
GROUP BY o.status
ORDER BY MAX(o.createdAt) DESC
~~~

Now each row has:

- Status.
- Maximum timestamp among Orders in that status.

The sorting goal is explicitly expressed using `MAX` and `GROUP BY`.

### 13.2. DISTINCT with DTO and ORDER BY

~~~jpql
SELECT DISTINCT NEW com.example.sales.dto.OrderSnapshot(
    o.status,
    o.totalAmount
)
FROM PurchaseOrder o
ORDER BY o.status, o.totalAmount
~~~

This sorts based on expressions present in the projection. Changing to `ORDER BY o.createdAt` while the DTO only has status and amount can cause portability issues or ambiguous ordering when multiple Orders collapse into the same DTO.

### 13.3. DISTINCT and Stable Pagination

When using `setFirstResult()/setMaxResults()`, a query needs deterministic ordering, preferably ending with a distinguishing key:

~~~jpql
ORDER BY o.createdAt DESC, o.id DESC
~~~

However, if SELECT DISTINCT only fetches status, you cannot arbitrarily add ID to ORDER BY without breaking DISTINCT semantics. If you want **one row per status**, use grouping and appropriate aggregates instead of trying to use an ID tie-breaker across different entities.

---

## 14. DISTINCT, Database Collation, and Data Types

With scalar values, "equality" in `DISTINCT` is usually determined in SQL/the database or how the provider executes it. String comparison can be affected by:

- Case-sensitive or case-insensitive collation.
- Diacritic rules, Unicode normalization, whitespace.
- Data types and `LOWER/UPPER/TRIM` functions.
- DBMS/dialect.

For example, depending on collation, `"AN"` and `"An"` may be treated as equal or distinct in the result of `SELECT DISTINCT name`.

If the business requires normalizing email or username, do not rely solely on DISTINCT queries. You need a pre-persistence normalization policy and database unique constraints consistent with business rules.

### 14.1. DISTINCT on Decimal Numbers

With DECIMAL/NUMERIC:

~~~jpql
SELECT DISTINCT o.totalAmount
FROM PurchaseOrder o
~~~

Numeric values that are equal under database semantics can be merged even if string representations have different decimal places. For example, `200000.0` and `200000.00` may be treated as the same numeric value in SQL.

At the Java layer, `BigDecimal.equals()` distinguishes scale in many cases. Therefore, a database-executed DISTINCT result does not necessarily match putting a `List<BigDecimal>` into a Java `HashSet`, because the two layers use different equality rules.

This is a practical example showing **JPQL DISTINCT is not equivalent to Java equals() on every scalar type**.

### 14.2. DISTINCT on Complex Types or Large Columns

Some DBMSs restrict `DISTINCT` on large data types, JSON, LOBs, or types lacking comparison operators. If an entity has fields like `@Lob`, SQL DISTINCT over the full entity/fetch-join projection can cause overhead or dialect errors.

Do not assume `SELECT DISTINCT e` is always a cheap SQL DISTINCT across all entities. When identity filtering is needed, consider a separate query fetching IDs or EXISTS, and then loading entities by ID.

---

## 15. Does DISTINCT Always Run in the Database?

You should not make an absolute claim for all providers/versions.

According to JPQL, `DISTINCT` is **query result semantics**: eliminating elements considered duplicates according to the result type. Providers can use different implementation strategies depending on query structure:

1. Generate SQL `SELECT DISTINCT ...` so the database removes identical rows.
2. Construct entity instances or reuse managed entities via the identity map.
3. Deduplicate root entity references in the result list when a fetch join produces multiple rows.
4. Combine the above mechanisms.

### 15.1. Scalar Projections Usually Favor SQL DISTINCT

Example:

~~~jpql
SELECT DISTINCT c.fullName
FROM Customer c
~~~

can translate into SQL shaped like:

~~~sql
SELECT DISTINCT c.full_name
FROM customers c;
~~~

The database can remove duplicate names before returning data. If only a few scalar values are needed, this can be direct and efficient.

### 15.2. Entity Fetch Joins Are More Complex

Example:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
~~~

The SQL can contain both Order and OrderLine columns. Each different line makes the SQL row distinct even for the same Order. The provider needs to retain all lines in the object graph while the root result list should not repeat per distinct semantics.

Therefore **SQL DISTINCT does not necessarily reduce SQL join row count** and **deduplicating entity results can happen after the provider reads multiple rows**.

### 15.3. Hibernate 5 and passDistinctThrough

Some Hibernate 5 versions provided a provider-specific hint to express deduplicating JPA results without necessarily pushing DISTINCT down to SQL. Usage, hint name, and support depend on the Hibernate version.

Hibernate 6 does not support reusing Hibernate 5's `passDistinctThrough` hint mechanism verbatim; do not copy legacy optimization snippets without reading the migration guide for your exact version.

Architectural lesson: **SQL optimization configuration is a provider detail, not a portable JPQL rule**. Business code must be correct on result sets first, and only then tuned based on SQL logs and measurements.

### 15.4. Do Not Infer Java Object Counts from SQL Logs

An SQL log may show five rows returned from a JOIN, yet Hibernate may create or reuse only a few entity instances by primary key. Conversely, a result list can contain the same reference multiple times before deduplication.

When analyzing, observe all three layers:

~~~text
SQL result rows
    |
    v
Persistence context / entity materialization
    |
    v
JPQL result list / projection
~~~

The three counts—"SQL rows", "managed instances", and "List elements"—do not have to be equal.

---

## 16. Distinguishing DISTINCT from Java-Side Deduplication

A developer sometimes writes:

~~~java
List<PurchaseOrder> orders = em.createQuery(
        """
        SELECT o
        FROM PurchaseOrder o
        JOIN o.lines l
        """,
        PurchaseOrder.class
    )
    .getResultList();

List<PurchaseOrder> unique =
    orders.stream().distinct().toList();
~~~

This can remove duplicate Java elements per the entity's `equals()`. However, there are trade-offs:

- The query may load many unnecessary data rows.
- `stream().distinct()` does not change the SQL executed.
- Entity equality may be implemented by business key, ID, or object reference; if misaligned with desired identity, Java results can diverge from JPQL semantics.
- Lazy loading can be triggered if `equals/hashCode` are poorly designed.
- If paginating before Java-side distinct, each page may lack expected elements.

Therefore, when the goal is a **distinct query result set**, express it in JPQL or fix the query structure rather than relying on a Java filtering step by default.

### 16.1. HashSet Is Not Always a Substitute

~~~java
Set<PurchaseOrder> unique = new HashSet<>(orders);
~~~

Similar issues exist:

- Ordering is not guaranteed with HashSet.
- Relies on `equals/hashCode`.
- Does not reduce data fetched from DB.
- Can drop items considered equal by business-key equality even with different primary keys.
- With generated entity IDs, hashCode changing across lifecycle stages can make Sets behave unexpectedly.

Do not use `HashSet` as proof that JPQL DISTINCT is right or wrong.

### 16.2. When Is Java Filtering Still Appropriate?

Java filtering can make sense when:

- The dataset is already very small.
- Objects are not JPA entities and uniqueness rules are clear.
- Deduplication requires a Java rule different from SQL semantics, such as comparing specialized normalized business keys.
- Data was already loaded for other work without incurring large extra queries.

Still, state the reason clearly: it is **post-processing**, not JPQL DISTINCT semantics.

---

## 17. DISTINCT and Multiple Collection JOINs

When joining two collections simultaneously, intermediate row counts can grow by the product of element counts.

Suppose an Order has:

- 4 OrderLines.
- 3 PaymentAttempts.

If a query joins both collections:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
JOIN o.paymentAttempts p
~~~

one Order can contribute up to **4 × 3 = 12 SQL rows** depending on data and join conditions.

`DISTINCT o` prevents duplicates in the root result list, but **does not eliminate the cost of 12 JOIN combinations in the database**.

With `JOIN FETCH` on two collections, there are also provider and `List`/bag mapping limitations. For instance, Hibernate may reject simultaneous fetching of multiple bag collections with `MultipleBagFetchException`. This is a separate issue with multi-collection fetch models, not fixable by adding DISTINCT.

Design options:

- Fetch only one collection per query.
- Split queries into steps, letting the persistence context assemble entities by identity.
- Use batch fetching/subselect fetching when appropriate.
- Use DTO projections for reports needing aggregates instead of full graphs.
- Avoid cramming every association into one SQL JOIN just for "a single query".

### 17.1. COUNT After Multiple JOINs Can Be Multiplied

If you want to count lines and payment attempts per Order, the query:

~~~jpql
SELECT o.id, COUNT(l), COUNT(p)
FROM PurchaseOrder o
JOIN o.lines l
JOIN o.paymentAttempts p
GROUP BY o.id
~~~

can count each line multiple times due to the Cartesian product of the two collections. In some cases you must use `COUNT(DISTINCT l.id)` and `COUNT(DISTINCT p.id)`, or separate queries, depending on goals, portability, and cardinality.

This is a case where DISTINCT inside an aggregate solves **row multiplication when counting**, whereas an outer `SELECT DISTINCT` cannot replace it.

---

## 18. DISTINCT vs EXISTS and IN Operators

An important design rule: **only JOIN when you need values from the related object in the results or when a condition truly requires a join**. If you only need to know whether a link exists, `EXISTS` usually expresses it better.

### 18.1. Using JOIN + DISTINCT

~~~jpql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :paid
~~~

Goal: find Customers with at least one PAID Order. If a Customer has multiple PAID Orders, JOIN multiplies rows and DISTINCT deduplicates root Customers.

### 18.2. Using EXISTS

~~~jpql
SELECT c
FROM Customer c
WHERE EXISTS (
    SELECT o.id
    FROM PurchaseOrder o
    WHERE o.customer = c
      AND o.status = :paid
)
~~~

Each outer Customer row is returned only once, because the question is "does a PAID Order exist?".

Java:

~~~java
List<Customer> customers = em.createQuery(
        """
        SELECT c
        FROM Customer c
        WHERE EXISTS (
            SELECT o.id
            FROM PurchaseOrder o
            WHERE o.customer = c
              AND o.status = :paid
        )
        ORDER BY c.id
        """,
        Customer.class
    )
    .setParameter("paid", OrderStatus.PAID)
    .getResultList();
~~~

No DISTINCT is needed if the outer query starts only from Customer and has no other row-multiplying joins.

### 18.3. Using IN-Subquery

Another option:

~~~jpql
SELECT c
FROM Customer c
WHERE c.id IN (
    SELECT o.customer.id
    FROM PurchaseOrder o
    WHERE o.status = :paid
)
~~~

The outer query still selects each Customer entity once from the Customer table. The DB optimizer can optimize semi-join/EXISTS/IN forms differently depending on indexes and data.

**Do not assume EXISTS is always faster than JOIN DISTINCT.** Choose it because it expresses existence semantics clearly, then measure plans if tuning is needed.

---

## 19. DISTINCT and Performance: Measure What Needs Optimization

A query with `DISTINCT` can save returned data, or add an expensive sort/hash step in the database. The outcome depends on:

- Data size and number of distinct values.
- Indexes, collation, and selected data types.
- Whether to-many JOINs are involved.
- Whether GROUP BY, ORDER BY, or pagination is present.
- Generated SQL from JPQL and provider.
- Row width and number of columns in SELECT.
- Optimizer statistics, sort/hash memory, and disk spill.
- Persistence context memory when materializing many entities.

### 19.1. Scenario Table

| Query | What does DISTINCT usually help with? | What to watch out for |
|---|---|---|
| `SELECT DISTINCT c.fullName FROM Customer c` | Returns only distinct names | Two customers sharing a name are merged |
| `SELECT DISTINCT c FROM Customer c JOIN c.orders o` | Avoids duplicate root Customers by identity | JOIN can still produce many SQL rows |
| `SELECT DISTINCT o.id, o.status FROM PurchaseOrder o` | Often redundant because ID is unique | DISTINCT may add unnecessary SQL work |
| `SELECT DISTINCT o FROM PurchaseOrder o LEFT JOIN FETCH o.lines` | Defines distinct root results; auto-dedup depends on Hibernate version | SQL DISTINCT may not reduce fetched rows; pagination is risky |
| `SELECT DISTINCT o.status, o.totalAmount` | Collapses duplicate value pairs | Not one row per status |
| `COUNT(DISTINCT o.id)` after collection JOIN | Counts true Order identities | Can incur aggregate/unique cost |
| EXISTS filtering Order by line | Avoids multiplying root rows in outer query | Needs good indexes/filters and plan |

### 19.2. Observing SQL

In Hibernate applications, appropriate SQL loggers can be enabled:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
spring.jpa.show-sql=false
spring.jpa.properties.hibernate.generate_statistics=true
~~~

The above fits Spring Boot applications using Hibernate and should be adjusted per version. SQL loggers show generated statements; statistics and DB execution plans reveal statement/row counts and costs.

Do not enable bind-parameter TRACE logging in production without controls because logs may contain sensitive data.

### 19.3. What to Look For in a Query Plan?

For PostgreSQL or DBMSs with similar tools, check:

- Join method: nested loop, hash join, merge join.
- Estimated vs actual row counts at each step.
- Sort / HashAggregate / Unique nodes for DISTINCT.
- Whether indexes are used for joins/filters.
- Memory/disk spill and execution time.
- Data volume transferred from DB to application.
- Root entity count in List vs collection elements actually needed.

If SELECT DISTINCT returns only 10 Orders but SQL scans 10 million join combinations, the problem is not solved merely by a short Java result.

### 19.4. Do Not Use DISTINCT as a Tool to Fix N+1

N+1 occurs when an application loads multiple entities and then accesses lazy associations, triggering many SQL statements. Adding DISTINCT to the root query:

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
~~~

does not automatically load `o.customer` or `o.lines` under a desired fetch plan. It only alters duplicate-elimination semantics.

To address N+1, design controlled JOIN FETCH, entity graphs, batch fetching, or DTO projections. DISTINCT may be part of a fetch query, not a substitute for fetch planning.

---

## 20. Common Mistakes

### Mistake 1: Thinking DISTINCT Names Equals DISTINCT Customers

~~~jpql
SELECT DISTINCT c.fullName FROM Customer c
~~~

If two Customers share the name An, the result contains only one An. To get distinct entities, select `DISTINCT c`; for distinct customer DTOs, include ID with name.

### Mistake 2: Thinking the Persistence Context Automatically Deduplicates List Elements

The identity map keeps one managed instance per PK, yet a List can contain the same reference multiple times. Hibernate's auto-dedup behavior depends on query type/version; understand your specific query's rules.

### Mistake 3: Adding DISTINCT to a Single-Table PK Query Believing It Is Better

~~~jpql
SELECT DISTINCT o
FROM PurchaseOrder o
~~~

Without a row-multiplying JOIN or other reason, DISTINCT may add no functional value while adding SQL cost.

### Mistake 4: Mixing Entity and Scalar While Expecting One Row per Entity

~~~jpql
SELECT DISTINCT o, l.productCode
FROM PurchaseOrder o
JOIN o.lines l
~~~

An Order with multiple distinct productCodes appears in multiple tuples. To get one row per Order, select only the root entity or write an aggregate/DTO by group.

### Mistake 5: Using DISTINCT to Get "The Latest Record per Group"

`SELECT DISTINCT c FROM ... ORDER BY o.createdAt DESC` does not identify each Customer's latest Order. You need a query using MAX or a top-per-group mechanism with a clear tie-breaker.

### Mistake 6: Using DISTINCT with JOIN FETCH and Thinking Pagination Will Be Accurate and Fast

Collection fetch joins can produce multiple rows per root; SQL limit/offset can make pages/collections inaccurate. Providers may paginate in memory. Use two-step ID-then-fetch or DTO projection.

### Mistake 7: Using COUNT(o) After Join and Calling It Entity Count

An Order with three lines contributes three join rows. Use `COUNT(DISTINCT o.id)` when targeting unique Orders, or `EXISTS` to avoid row multiplication.

### Mistake 8: Assuming COUNT DISTINCT Counts Nulls Like SELECT DISTINCT

`SELECT DISTINCT nullableValue` can return null once, whereas `COUNT(DISTINCT nullableValue)` does not count null.

### Mistake 9: Treating DISTINCT as a Unique Constraint

SELECT DISTINCT only changes query results. It neither forbids duplicates in the database nor stops concurrent transactions from writing duplicates. Database constraints are required.

### Mistake 10: Deduplicating with HashSet on Entities Without Suitable Equality

Entities with equality based on business keys or generated IDs can produce Java sets differing from desired entity-identity semantics. Furthermore, duplicate data was already loaded from the DB before filtering.

### Mistake 11: Copying passDistinctThrough Settings from Hibernate 5 to Hibernate 6

Such optimization hints are provider-specific and have changed. Separate JPQL semantics from the SQL execution path of your version.

### Mistake 12: Ignoring Collation and BigDecimal Scale

Database DISTINCT may treat two strings by collation or two DECIMAL numbers as equivalent while Java `String.equals()/BigDecimal.equals()` follow different rules.

### Mistake 13: Using JOIN FETCH on Multiple Collections Expecting DISTINCT to Solve Everything

Joining multiple collections can produce huge row-count products, and Hibernate even rejects multiple bags. Root DISTINCT neither removes row-multiplication costs nor makes the fetch plan reasonable.

### Mistake 14: SELECT DISTINCT status While ORDER BY an Arbitrary Field Outside Projection

A status group has many different createdAt values; ordering is indeterminate. Some DBMSs reject the SQL. Use `MAX(createdAt)`/GROUP BY if a representative timestamp is needed.

### Mistake 15: Using DISTINCT to Mask Bad JOIN Data

If a JOIN uses the wrong association or FK condition, it can generate vastly incorrect row counts. DISTINCT can make the final result look "right" while hiding structural query bugs. Understand cardinality, join paths, and conditions first.

---

## 21. Process for Choosing DISTINCT by Goal

Instead of adding `DISTINCT` upon seeing a long list, answer in order:

1. **What does each result row represent?** Entity, scalar value, tuple, DTO, or aggregate group?
2. **Where do duplicates come from?** Repeated data values, to-many JOINs, or selecting many columns with high cardinality?
3. **What is the true uniqueness criterion?** Entity primary key, name, status, attribute pair, or a business key?
4. **Are values from the many side needed in SELECT?** If not, `EXISTS` or selecting only the root may be better.
5. **Is a collection JOIN FETCH used?** Check provider/version and pagination strategy.
6. **Is a total-page COUNT needed?** `COUNT(DISTINCT id)` or `EXISTS` may match better than `COUNT(root)` after JOIN.
7. **Is stable ORDER BY required?** Do not sort by a field lacking a single well-defined value per distinct row.
8. **Is a DTO or managed entity needed?** DTO for read models, entity for update use cases.
9. **Is performance optimization needed?** Inspect SQL, execution plans, intermediate rows, and round-trips.
10. **Is duplicate data a domain bug?** If yes, design unique constraints rather than just SELECT DISTINCT.

### 21.1. Quick Decision Table

| Need | Expression to Consider |
|---|---|
| Every Customer with a PAID Order, no duplicate Customers | `SELECT DISTINCT c ... JOIN c.orders o ...` or `SELECT c WHERE EXISTS (...)` |
| List of distinct Customer names | `SELECT DISTINCT c.fullName` |
| List of Customers distinct by PK | `SELECT DISTINCT c` or `SELECT c` if query doesn't multiply rows |
| One row per Order when joining lines to filter | `SELECT DISTINCT o` or `EXISTS` |
| One row per `(status, amount)` | `SELECT DISTINCT o.status, o.totalAmount` |
| One row per status with total amount | `GROUP BY o.status` + `SUM(o.totalAmount)` |
| Count Orders having lines after JOIN | `COUNT(DISTINCT o.id)` |
| Page of 20 Orders with complete lines | Paginate IDs first, fetch lines in subsequent query |
| Page with only ID, customer name, amount | DTO projection, no collection JOIN FETCH |
| Handle two Customers with duplicate email in DB | UNIQUE constraint, data migration; do not mask with DISTINCT |
| Load Orders and lines in Hibernate 6 | Understand fetch-join root auto-dedup, check version/SQL; do not add DISTINCT by ritual |

---

## 22. Practice Exercises

### Exercise 1 — Two Customers with the Same Name

Data:

~~~text
Customer(id=1, name=An)
Customer(id=2, name=An)
Customer(id=3, name=Bình)
~~~

Question: How many entities does `SELECT DISTINCT c FROM Customer c` return? How many values does `SELECT DISTINCT c.fullName FROM Customer c` return? Why do they differ?

**Hint:** entities are distinguished by identity; scalars are distinguished by name value.

### Exercise 2 — Order with Two Lines

Order 101 has Lines 501 and 502. Query:

~~~jpql
SELECT o
FROM PurchaseOrder o JOIN o.lines l
WHERE o.id = 101
~~~

Relationally, how many rows does JOIN create? How many Order identities should `SELECT DISTINCT o` represent? Why can the same entity instance appear multiple times in a List when not deduplicated by query semantics?

### Exercise 3 — DISTINCT Multiple Expressions

Given:

~~~text
(NEW, 120000)
(PAID, 200000)
(PAID, 200000)
(PAID, 180000)
~~~

How many tuples does `SELECT DISTINCT o.status, o.totalAmount` retain? What changes if `o.id` is added to SELECT?

### Exercise 4 — COUNT vs COUNT DISTINCT

In an Order–Line JOIN, Order 101 has 2 lines, Order 102 has 1 line, Order 103 has no lines.

Evaluate:

~~~jpql
SELECT COUNT(o) FROM PurchaseOrder o JOIN o.lines l
~~~

and:

~~~jpql
SELECT COUNT(DISTINCT o.id)
FROM PurchaseOrder o JOIN o.lines l
~~~

**Hint:** 3 JOIN rows but 2 Order identities.

### Exercise 5 — NULL

Suppose a nullable attribute has values:

~~~text
null, null, A, B, A
~~~

Compare the results of `SELECT DISTINCT value` and `COUNT(DISTINCT value)`. Why doesn't the list element count necessarily equal count distinct?

### Exercise 6 — DTO Projection

Design a DTO containing `orderId`, `status`, and `totalAmount`. Write `SELECT DISTINCT NEW ...` to avoid duplicate rows when joining collections. Why is `orderId` needed to keep two Orders with different IDs but identical status and amount?

### Exercise 7 — EXISTS Instead of JOIN DISTINCT

Rewrite:

~~~jpql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :paid
~~~

into a query using `EXISTS` meaning "has at least one PAID Order". Explain why the outer query is not row-multiplied by Order counts.

### Exercise 8 — JOIN FETCH and a Page of 20 Orders

An Order has 10 lines. Why is `JOIN FETCH o.lines` combined with `setMaxResults(20)` hard to paginate accurately/fast? Propose a two-step ID-then-fetch workflow and how to restore Order ordering.

### Exercise 9 — Latest Invoice per Status

You need one row per status containing the latest Order timestamp. Why does `SELECT DISTINCT status ORDER BY createdAt DESC` not express this properly? Write a `GROUP BY status` and `MAX(createdAt)` query.

### Exercise 10 — Multiple To-Many Relationships

An Order has 4 lines and 3 payment attempts. How many combinations can joining both produce? Why can `SELECT DISTINCT o` still be very expensive? If separate line and payment counts are needed, how should aggregate expressions or query structure change?

### Exercise 11 — Product Codes

OrderLines have productCodes:

~~~text
BOOK-1, PEN-1, BOOK-1, BOOK-1
~~~

Write JPQL selecting distinct productCodes. Then write JPQL `COUNT(DISTINCT ...)` to find how many distinct codes exist.

### Exercise 12 — Inspecting Query Plans

A `SELECT DISTINCT o LEFT JOIN FETCH o.lines` query returns 100 Orders, yet the database processes 50,000 JOIN rows. Describe which metrics to inspect and three design options to cut cost without relying on adding DISTINCT repeatedly.

---

## 23. Key Takeaways

- **`DISTINCT` deduplicates by selected result**, not "always one row per entity in FROM".
- **Entity-valued DISTINCT** targets entity identity; two entities with different PKs are not merged even if other fields match.
- **Scalar DISTINCT** targets attribute/expression values; two Customers with different IDs but identical names can yield one name string.
- **Multi-expression DISTINCT** evaluates **the entire tuple**. `DISTINCT status, totalAmount` does not mean one row per status.
- **Persistence context identity map** only guarantees one managed instance per identity inside the context, not the element count of a result list.
- **To-many JOIN** multiplies intermediate rows. `SELECT DISTINCT root` can remove root duplicates, but does not erase full JOIN cost.
- **`COUNT(DISTINCT id)`** counts distinct entities after JOIN when `COUNT(root)` would count multiple rows per root.
- **COUNT DISTINCT ignores NULL**, whereas SELECT DISTINCT can return a single null value.
- **DTO projections** can also use DISTINCT; deduplication must not be thought of simply as a HashSet of DTOs.
- **`GROUP BY`** fits when needing one row per group with aggregates; DISTINCT does not automatically pick a group's "latest representative record".
- **Hibernate 5 and 6 differ** on collection fetch-join root duplicate results and SQL DISTINCT control hints.
- **Collection JOIN FETCH + pagination** is a special case requiring a two-step design or DTOs; DISTINCT does not fix it automatically.
- **EXISTS** usually expresses "has at least one related object" well and avoids multiplying outer root rows.
- **ORDER BY with DISTINCT** needs clear semantics; sorting by fields outside the projection may not be portable.
- **DISTINCT does not replace unique constraints**, does not fix N+1, and is not a default performance tuning tool.
- Choosing cleanly among `DISTINCT`, `GROUP BY`, `EXISTS`, fetch graphs, and DTOs requires identifying the **true result unit and uniqueness criterion of the use case**.

**Conclusion:** When writing advanced JPQL, do not add `DISTINCT` simply because you see repeated data. Ask whether you want an entity distinct by primary key, a distinct scalar value, or a tuple/DTO distinct across all expressions. Then understand how JOINs multiply rows, how the provider constructs entities from SQL, and the limits of pagination/fetch joins. A semantically sound query starts from the **data model and cardinality**, while tuning DISTINCT relies on SQL, provider version, and real measurements.
