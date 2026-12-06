# Designing Keyset Pagination Using JPQL or Criteria Conditions

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** DTOs and Pagination

In a JPA application, order lists, transaction histories, notifications, audit logs, or feed streams often need to be split into small chunks so the UI loads quickly. The common approach is position-based pagination (*offset pagination*), yet on large or continuously changing datasets, skipping many rows on deep pages can be costly and easily causes records to repeat or be skipped between requests.

**Keyset pagination** (also called *seek pagination* or *cursor-based pagination*) uses **the sort-key values of the last element from the previous page** to determine the starting point of the next page. Instead of asking “skip 20,000 records and take 20,” the query asks “take at most 20 records coming **after** the known `(timestamp, ID)` key in list order.”

In JPQL or the Criteria API, this idea is expressed using `<`, `>`, and `=` comparisons combined with `AND` and `OR` following the **lexicographical order** of the sort keys.

For example, given:

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

and the last element of the previous page having:

```text
createdAt = 2026-11-05T09:00:00
id        = 1005
```

the query for the next page filters:

```jpql
WHERE
    o.createdAt < :lastCreatedAt
    OR (
        o.createdAt = :lastCreatedAt
        AND o.id < :lastId
    )
```

The core challenge is not just writing a single expression. To make keyset pagination **correct and durable**, you must design a total order, a unique tie-breaker, invariant filters across pages, cursor data types, traversal direction, `NULL` policies, transaction/concurrency behavior, and a JPA-appropriate fetch plan.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **offset** and **keyset/seek pagination**.
2. Understand why `ORDER BY` needs a deterministic order and a **unique tie-breaker** such as a primary key.
3. Build the exact seek condition for a single `id ASC` or `id DESC` key.
4. Build the exact seek condition for a `(createdAt, id)` key pair, including when multiple records share the same `createdAt`.
5. Express multi-key lexicographical ordering using `OR` branches of prefix-equality predicates in JPQL.
6. Write the same conditions using the Criteria API: `CriteriaBuilder.lessThan()`, `greaterThan()`, `equal()`, `and()`, and `or()`.
7. Define a DTO/cursor and apply `pageSize + 1` to compute `hasNext` without needing `COUNT(*)`.
8. Derive the cursor from the **last actually returned element** rather than the “extra peeked” record.
9. Write a **backward page query** with reversed comparison predicates and reversed ordering.
10. Adapt comparisons when sort keys have **mixed ASC/DESC directions**.
11. Handle `NULL`, collation, timestamp precision, and mutable key values.
12. Keep all business/tenant/permission filters consistent across calls.
13. Use `EXISTS` when filtering root entities by a collection to avoid row multiplication.
14. Choose DTO projections or two-step page-IDs-then-fetch-graph when associations are required.
15. Design cursors with versioning, filter fingerprints, integrity protection, and expiration bounds.
16. Understand that keyset pagination reduces certain offset issues, yet **does not guarantee an immutable snapshot** under concurrent updates.
17. Evaluate indexes, execution plans, latency, SQL row counts, and correctness.
18. Recognize cases where keyset cannot replace an API requiring direct jumps to arbitrary page number N.

## 2. Offset Pagination vs Keyset Pagination

### 2.1. Offset: Row Position in the Result Set

JPQL:

```java
List<PurchaseOrder> page = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    ORDER BY o.createdAt DESC, o.id DESC
    """,
    PurchaseOrder.class)
    .setFirstResult(10_000)
    .setMaxResults(20)
    .getResultList();
```

Conceptual SQL equivalent:

```sql
SELECT ...
FROM purchase_orders
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 10000;
```

The database must establish the order and discard the rows preceding the page range. Depending on indexes and the query plan, large offsets can increase reading, scanning, or sorting costs. Without claiming every DBMS always performs a full table scan, the number of rows traversed before the page typically grows with offset.

### 2.2. Keyset: Resuming After a Key Tuple

JPQL:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE
    o.createdAt < :lastCreatedAt
    OR (
        o.createdAt = :lastCreatedAt
        AND o.id < :lastId
    )
ORDER BY o.createdAt DESC, o.id DESC
```

Java only sets:

```java
.setMaxResults(20)
```

with **no `setFirstResult(10000)`**. The cursor carries the sort-key tuple of the last seen item.

### 2.3. Different Contracts Between the Two Approaches

| Criterion | Offset Pagination | Keyset Pagination |
|---|---|---|
| Continuation token | `pageIndex` and `pageSize` | Cursor containing last sort keys |
| Positioning method | Skip N positions | Filter keys coming after cursor |
| Very deep pages | Can grow steadily more expensive | Can seek efficiently with a matching index |
| Jump directly to page 100 | Natural | Not natural without prior cursors |
| Data inserted before viewed pages | Can shift offsets, causing duplicates | Usually more resilient when sort keys are stable |
| Data deleted or sort keys edited | Can affect results | Can still affect results |
| Total element count | Commonly paired with `Page`/`COUNT` | Usually optional |
| Sort criteria | Needs to be stable | **Must be stable and sufficient to seek** |
| Can index assist the cursor? | Can assist `ORDER BY`, still skips positions | Usually favorable when index matches filter/sort |
| Best suited for | Admin screens, numbered pages, small/medium sets | Feeds, histories, infinite scroll, large datasets |

**Key takeaway:** keyset is a strategy built on **data ordering**, not merely renaming `pageIndex` to `cursor`.

---

## 3. Sample Dataset: Order List

Let us use this model:

```text
Customer
  id: Long
  displayName: String

PurchaseOrder
  id: Long
  orderNumber: String
  createdAt: LocalDateTime
  status: OrderStatus
  tenantId: Long
  customer: Customer

OrderLine
  id: Long
  order: PurchaseOrder
  sku: String
  quantity: int
```

Why choose `(createdAt, id)`:

- `createdAt` is the natural business attribute for sorting “newest first.”
- Multiple Orders can be created at the exact same timestamp.
- `id` is unique, distinguishing Orders that share a timestamp.
- Together, these two values form a complete cursor.

### 3.1. Sample Dataset with Timestamp Ties

| ID | createdAt | status | tenant |
|---:|---|---|---:|
| 110 | 2026-11-08 10:00:00 | PAID | 1 |
| 109 | 2026-11-08 10:00:00 | PAID | 1 |
| 108 | 2026-11-07 15:00:00 | NEW | 1 |
| 107 | 2026-11-07 15:00:00 | PAID | 1 |
| 106 | 2026-11-07 15:00:00 | PAID | 1 |
| 105 | 2026-11-06 08:30:00 | PAID | 1 |
| 104 | 2026-11-05 12:00:00 | PAID | 2 |
| 103 | 2026-11-05 12:00:00 | PAID | 1 |
| 102 | 2026-11-04 09:00:00 | PAID | 1 |
| 101 | 2026-11-03 09:00:00 | CANCELLED | 1 |

Suppose the filter is:

```text
tenantId = 1
status = PAID
ORDER BY createdAt DESC, id DESC
```

then the ordered sequence is:

```text
[110, 109, 107, 106, 105, 103, 102]
```

With page size 3:

```text
First page:
  [110, 109, 107]

Cursor from Order#107:
  (2026-11-07 15:00:00, 107)

Next page:
  [106, 105, 103]

Cursor from Order#103:
  (2026-11-05 12:00:00, 103)

Last page:
  [102]
```

Order#108 is excluded because status is `NEW`; Order#104 is excluded because tenant is 2. Both filter values must be applied consistently on **every subsequent call**.

---

## 4. JPA Model Used in Examples

### 4.1. Status Enum

```java
package demo.domain;

public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
```

### 4.2. Customer

```java
package demo.domain;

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

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    protected Customer() {}

    public Customer(String displayName) {
        this.displayName = displayName;
    }

    public Long getId() { return id; }

    public String getDisplayName() { return displayName; }
}
```

### 4.3. PurchaseOrder

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false, unique = true)
    private String orderNumber;

    @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private Long tenantId;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false)
    private OrderStatus status;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}

    public PurchaseOrder(
            String orderNumber,
            LocalDateTime createdAt,
            Long tenantId,
            OrderStatus status,
            Customer customer) {
        this.orderNumber = Objects.requireNonNull(orderNumber);
        this.createdAt = Objects.requireNonNull(createdAt);
        this.tenantId = Objects.requireNonNull(tenantId);
        this.status = Objects.requireNonNull(status);
        this.customer = Objects.requireNonNull(customer);
    }

    public Long getId() { return id; }

    public String getOrderNumber() { return orderNumber; }

    public LocalDateTime getCreatedAt() { return createdAt; }

    public Long getTenantId() { return tenantId; }

    public OrderStatus getStatus() { return status; }

    public Customer getCustomer() { return customer; }

    public List<OrderLine> getLines() { return lines; }
}
```

The `createdAt` field is marked `updatable=false` to express the intent that “creation time does not change.” This is only part of the policy; immutability should be enforced in the domain/database when business rules require it, keeping in mind that SQL outside the ORM can still update the column unless blocked at the database level.

### 4.4. OrderLine

```java
package demo.domain;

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

    @Column(name = "sku", nullable = false, length = 60)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(PurchaseOrder order, String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
        this.order = order;
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() { return id; }

    public String getSku() { return sku; }

    public int getQuantity() { return quantity; }
}
```

### 4.5. Illustrative DDL

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(80) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL,
    tenant_id BIGINT NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_purchase_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    sku VARCHAR(60) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT fk_order_line_order
        FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

Identity syntax varies across DBMSs. The keyset examples do not depend on a specific ID generation mechanism, provided the ID is **unique, comparable, and stable**.

---

## 5. Simplest Case: Keyset by ID

Suppose a list is sorted by ascending ID:

```jpql
SELECT o
FROM PurchaseOrder o
ORDER BY o.id ASC
```

First page:

```java
List<PurchaseOrder> firstPage = em.createQuery(
    "SELECT o FROM PurchaseOrder o ORDER BY o.id ASC",
    PurchaseOrder.class)
    .setMaxResults(20)
    .getResultList();
```

After retrieving the last element with ID = 120, the next page is:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.id > :lastId
ORDER BY o.id ASC
```

Java:

```java
List<PurchaseOrder> next = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.id > :lastId
    ORDER BY o.id ASC
    """,
    PurchaseOrder.class)
    .setParameter("lastId", 120L)
    .setMaxResults(20)
    .getResultList();
```

### 5.1. With Descending ID

If:

```jpql
ORDER BY o.id DESC
```

then “after the cursor” means **smaller** IDs:

```jpql
WHERE o.id < :lastId
ORDER BY o.id DESC
```

### 5.2. Comparison Operator Cheat Sheet

| Single-Key Sort | Continue After Last Key |
|---|---|
| `id ASC` | `id > :lastId` |
| `id DESC` | `id < :lastId` |

Do not switch to `>=` or `<=` out of habit: an inclusive comparison typically causes the last item of the old page to reappear on the new page.

### 5.3. When Is ID Alone Enough?

Sorting by ID works when the business specifically wants ID order. However, **increasing IDs do not necessarily mean increasing creation time** in every architecture:

- Batch imports can insert historical data with newer IDs.
- Random UUIDs carry no chronological order.
- Distributed systems can generate keys out of commit order.
- Sequence/identity values and transaction commit order are not strictly identical.

If the UI asks for “newest by creation time,” sort by the appropriate timestamp first and use ID as the tie-breaker.

---

## 6. A Timestamp Alone Is Not Enough for a Cursor

Suppose the sort is:

```jpql
ORDER BY o.createdAt DESC
```

and three Orders share `createdAt = 2026-11-07T15:00:00`:

```text
Order#108
Order#107
Order#106
```

With `pageSize = 2`, the page might return 108 and 107. If the cursor stores only the last timestamp:

```jpql
WHERE o.createdAt < :lastCreatedAt
```

Order#106 is skipped because its timestamp is **equal to** the cursor.

If changed to:

```jpql
WHERE o.createdAt <= :lastCreatedAt
```

Orders 108 and 107 can appear again on the next page.

### 6.1. A Total Order Is Required

Add the primary key:

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

For every Order, `(createdAt, id)` is unique because `id` is unique. The cursor must store **both values**.

### 6.2. A Cursor Is Not “Just Store the Date”

The cursor represents the **exact stopping point in the sort order**. If the order is `(timestamp DESC, id DESC)`, saving only the timestamp loses position among same-timestamp records.

### 6.3. The Tie-Breaker Must Be Stable

A secondary key that is unique yet frequently mutates will shift items across the list. An immutable primary key is usually far better than a mutable ordering attribute.

---

## 7. Two-Key Seek Condition: DESC/DESC

Given:

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

an item `o` comes **after** cursor `(lastCreatedAt, lastId)` when:

1. `o.createdAt` is **less than** `lastCreatedAt`; **or**
2. Timestamps are **equal**, and `o.id` is **less than** `lastId`.

JPQL:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE
    o.createdAt < :lastCreatedAt
    OR (
        o.createdAt = :lastCreatedAt
        AND o.id < :lastId
    )
ORDER BY o.createdAt DESC, o.id DESC
```

Visualization:

```text
ORDER BY createdAt DESC, id DESC

  2026-11-08 10:00  ID 110
  2026-11-08 10:00  ID 109
  2026-11-07 15:00  ID 108
  2026-11-07 15:00  ID 107  <-- CURSOR
  --------------------------------------
  2026-11-07 15:00  ID 106  <-- belongs to next page
  2026-11-06 08:30  ID 105
  2026-11-05 12:00  ID 104
```

The first branch selects older timestamps; the second selects smaller IDs **within the same timestamp**.

### 7.1. Always Use Explicit Parentheses

Wrong or error-prone:

```jpql
WHERE o.status = :status
  AND o.createdAt < :lastCreatedAt
  OR o.createdAt = :lastCreatedAt AND o.id < :lastId
```

Because of operator precedence, the part after `OR` may no longer be constrained by `o.status = :status`, exposing an Order with the wrong status on the page.

Correct:

```jpql
WHERE o.status = :status
  AND (
      o.createdAt < :lastCreatedAt
      OR (
          o.createdAt = :lastCreatedAt
          AND o.id < :lastId
      )
  )
```

With an added tenant filter:

```jpql
WHERE o.tenantId = :tenantId
  AND o.status = :status
  AND (
      o.createdAt < :lastCreatedAt
      OR (
          o.createdAt = :lastCreatedAt
          AND o.id < :lastId
      )
  )
```

**Business filters always wrap outside the entire seek predicate.**

---

## 8. Two-Key Seek Condition: ASC/ASC

Given:

```jpql
ORDER BY o.createdAt ASC, o.id ASC
```

advancing to subsequent items in ascending order requires:

```jpql
WHERE
    o.createdAt > :lastCreatedAt
    OR (
        o.createdAt = :lastCreatedAt
        AND o.id > :lastId
    )
```

### 8.1. Same-Direction Two-Key Table

| ORDER BY | “After Cursor” Predicate |
|---|---|
| `createdAt ASC, id ASC` | `createdAt > cursorTime OR (createdAt = cursorTime AND id > cursorId)` |
| `createdAt DESC, id DESC` | `createdAt < cursorTime OR (createdAt = cursorTime AND id < cursorId)` |

Never invert signs mechanically based on “next page” counting 1, 2, 3. Comparison signs follow **the sort direction of each key**.

---

## 9. Seek Condition with Mixed ASC/DESC Directions

Suppose business rules require:

```jpql
ORDER BY o.priority ASC,
         o.createdAt DESC,
         o.id ASC
```

Here `priority` is a non-NULL integer in an extended entity representing business priority. Let the cursor contain `(lastPriority, lastCreatedAt, lastId)`.

To move after the cursor:

1. Larger priority → because priority is `ASC`.
2. Or equal priority and smaller `createdAt` → because timestamp is `DESC`.
3. Or equal priority and equal timestamp, and larger ID → because ID is `ASC`.

JPQL:

```jpql
WHERE
    o.priority > :lastPriority
    OR (
        o.priority = :lastPriority
        AND o.createdAt < :lastCreatedAt
    )
    OR (
        o.priority = :lastPriority
        AND o.createdAt = :lastCreatedAt
        AND o.id > :lastId
    )
```

This is the expanded form of **lexicographical comparison** across multiple columns.

### 9.1. General Pattern

For sort keys `k1, k2, ..., kn`, selecting rows after the cursor uses:

```text
(k1 after cursor.k1)

OR
(k1 = cursor.k1 AND k2 after cursor.k2)

OR
(k1 = cursor.k1 AND k2 = cursor.k2
    AND k3 after cursor.k3)

...

OR
(k1 = ... = cursor.kn-1 AND kn after cursor.kn)
```

Where:

- For `ASC` keys, “after” uses `>`.
- For `DESC` keys, “after” uses `<`.

### 9.2. Can Enums Use Greater-Than / Less-Than Directly?

Do not assume ordering comparisons `>`/`<` on enums are portable in JPQL the way integers are. If the UI requires a fixed business order such as `ACTIVE` before `SUSPENDED`, choose an explicit **sortable scalar key** (e.g., an integer `priorityRank`) or a designed `CASE` expression, and keep `ORDER BY`, cursor, and predicate consistent.

If using a `CASE` sort rank, the seek predicate must also use **the exact corresponding rank expression**, making the query harder to maintain and potentially impacting index usage. Never sort by one expression and seek by another.

---

## 10. Why Tuple Comparison Is Not the Default Portable JPQL Solution

In some DBMSs, SQL supports:

```sql
WHERE (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
```

However:

- Row-value/tuple comparisons vary in support across dialects.
- Portable JPQL does not offer an equivalent universal tuple-comparison syntax across all providers.
- A plain tuple comparison cannot directly express **mixed ASC/DESC directions** without transforming keys.
- `NULL` handling becomes even trickier.

Thus, for portable JPQL/Criteria, `OR + AND + =` expressions are explicit and direct.

If a specific database handles tuple comparison efficiently and the project accepts native SQL, a custom implementation can be evaluated—with explicit documentation of DBMS dependency and semantic testing.

---

## 11. First Query Without a Cursor

At the start of a list, the application has no prior keys. The simplest approach is a **separate query** without a seek predicate:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
  AND o.status = :status
ORDER BY o.createdAt DESC, o.id DESC
```

With `:tenantId = 1`, `:status = PAID`, and `setMaxResults(3)`, we get:

```text
[110, 109, 107]
```

Once a cursor exists:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
  AND o.status = :status
  AND (
      o.createdAt < :lastCreatedAt
      OR (
          o.createdAt = :lastCreatedAt
          AND o.id < :lastId
      )
  )
ORDER BY o.createdAt DESC, o.id DESC
```

Returns:

```text
[106, 105, 103]
```

### 11.1. Should You Use One Query with an Optional Cursor?

You may encounter:

```jpql
WHERE
    (:lastCreatedAt IS NULL OR
       o.createdAt < :lastCreatedAt OR
       (o.createdAt = :lastCreatedAt AND o.id < :lastId))
```

However, this often causes:

- Type-inference or parameter-binding problems with `NULL` parameters.
- Complex `OR` predicates that are harder for optimizers to plan well.
- Ambiguity if a valid cursor has a `NULL` timestamp.
- Confusing intent: is only the timestamp null, or is the cursor absent altogether?

For performance-sensitive keyset queries, it is usually better to **build separate queries for no-cursor vs with-cursor**, or use Criteria to append the seek predicate only when `cursor != null`.

---

## 12. What Data Should a Cursor Carry?

A basic cursor:

```java
package demo.dto;

import java.time.LocalDateTime;

public record OrderCursor(
    LocalDateTime createdAt,
    Long id
) {}
```

Do not store only:

```text
id
```

when the primary sort is a timestamp. Do not store only:

```text
createdAt
```

when timestamps can collide.

### 12.1. Display DTO Must Include Sort Keys Needed to Build the Cursor

```java
package demo.dto;

import java.time.LocalDateTime;

public record OrderCard(
    Long id,
    String orderNumber,
    LocalDateTime createdAt,
    String customerName
) {}
```

`createdAt` might not be displayed in the UI, yet the query/projection still needs it to build the next cursor accurately. The API can omit exposing raw timestamp fields on each item if embedded inside an opaque cursor, while the backend retains the value read from the database.

### 12.2. Always Use the Value Returned by the Database

If the database column has lower timestamp precision than Java (for example, milliseconds vs nanoseconds generated in the app), never construct a cursor from a **caller-guessed timestamp**. Take the cursor from the actual values returned by the query and mapping.

If serialization rounds or truncates microseconds/nanoseconds, the next query will compare against a different boundary than the one sorted on, leading to skipped or duplicated rows. Cursor encoding must preserve the full precision of sortable keys.

---

## 13. Fetching pageSize + 1 to Determine hasNext

In cursor-based APIs, many UIs do not need the total Order count; they only need:

- The page items.
- Whether more items follow this page?
- A cursor to fetch the next page.

Instead of running `COUNT(*)`, query **at most `pageSize + 1` rows**:

```text
pageSize = 3
maxResults = 4

Database/provider returns:
  [110, 109, 107, 106]

Content sent to client:
  [110, 109, 107]

hasNext:
  true (because a 4th item was retrieved)

nextCursor:
  taken from Order#107
  NOT from Order#106
```

### 13.1. Why Isn't the Cursor Taken from the 4th Record?

If the cursor used Order#106 (which was only peeked and not returned), the next call would ask for keys **less than Order#106**, skipping Order#106 completely.

Always use the **last element actually included in `content`**, which is Order#107.

### 13.2. What If Row Count <= pageSize?

`hasNext = false` per the query result at the observed time. If the query retrieves exactly `pageSize` rows and no `(pageSize + 1)`-th row, it is the last page under the current snapshot/visibility.

Of course, new data may arrive after the request; `hasNext` is not a promise across all future points in time.

### 13.3. Skip COUNT If the UI Does Not Need It

Keyset pages fit infinite scroll well: instead of reporting `totalElements`, return `nextCursor` or `null`. If the UI needs an exact total, run a **separate** count query; counting does not change the seek predicate and carries its own cost.

---

## 14. Complete JPQL Implementation: OrderCard and KeysetSlice

Define the page return type:

```java
package demo.dto;

import java.util.List;
import java.util.Objects;

public record KeysetSlice<T>(
    List<T> content,
    boolean hasNext,
    OrderCursor nextCursor
) {
    public KeysetSlice {
        content = List.copyOf(Objects.requireNonNull(content));
        if (!hasNext && nextCursor != null) {
            throw new IllegalArgumentException(
                "nextCursor must be null when hasNext is false");
        }
        if (hasNext && (content.isEmpty() || nextCursor == null)) {
            throw new IllegalArgumentException(
                "Next cursor required for nonempty next page");
        }
    }
}
```

Page-reading service:

```java
package demo.service;

import demo.domain.OrderStatus;
import demo.dto.KeysetSlice;
import demo.dto.OrderCard;
import demo.dto.OrderCursor;

import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;

import java.util.List;
import java.util.Objects;

public final class OrderSeekReader {

    private static final int MAX_PAGE_SIZE = 100;

    public KeysetSlice<OrderCard> next(
            EntityManager em,
            Long tenantId,
            OrderStatus status,
            OrderCursor after,
            int pageSize) {

        Objects.requireNonNull(em, "em");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(status, "status");

        if (pageSize <= 0 || pageSize > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException(
                "Invalid page size");
        }

        if (after != null &&
                (after.createdAt() == null || after.id() == null)) {
            throw new IllegalArgumentException(
                "Incomplete cursor");
        }

        String selectAndFilter = """
            SELECT NEW demo.dto.OrderCard(
                o.id,
                o.orderNumber,
                o.createdAt,
                c.displayName
            )
            FROM PurchaseOrder o
            JOIN o.customer c
            WHERE o.tenantId = :tenantId
              AND o.status = :status
            """;

        String seekClause = after == null
            ? ""
            : """
              AND (
                  o.createdAt < :lastCreatedAt
                  OR (
                      o.createdAt = :lastCreatedAt
                      AND o.id < :lastId
                  )
              )
              """;

        String orderClause = """
            ORDER BY o.createdAt DESC, o.id DESC
            """;

        TypedQuery<OrderCard> query = em.createQuery(
            selectAndFilter + seekClause + orderClause,
            OrderCard.class
        );

        query.setParameter("tenantId", tenantId);
        query.setParameter("status", status);

        if (after != null) {
            query.setParameter("lastCreatedAt", after.createdAt());
            query.setParameter("lastId", after.id());
        }

        List<OrderCard> fetched = query
            .setMaxResults(pageSize + 1)
            .getResultList();

        boolean hasNext = fetched.size() > pageSize;

        List<OrderCard> content = hasNext
            ? List.copyOf(fetched.subList(0, pageSize))
            : List.copyOf(fetched);

        OrderCursor nextCursor = null;

        if (hasNext) {
            OrderCard last = content.get(content.size() - 1);
            nextCursor = new OrderCursor(
                last.createdAt(),
                last.id()
            );
        }

        return new KeysetSlice<>(
            content, hasNext, nextCursor
        );
    }
}
```

### 14.1. Why Use a DTO Projection?

The query selects:

```jpql
SELECT NEW demo.dto.OrderCard(
    o.id, o.orderNumber, o.createdAt, c.displayName
)
```

returning only the data needed for display and cursor construction. There is no need to materialize `o.lines` or hand managed entities to controllers/serializers.

### 14.2. Why Doesn't JOIN Customer Multiply Roots?

`o.customer` is to-one, so with a required Customer and valid FK, each Order matches exactly one Customer. Joining a collection such as `o.lines` would produce multiple rows per Order; `pageSize + 1` would then fail to count root items accurately unless cardinality is handled separately.

### 14.3. Why Concatenate Two Query Strings?

When `after == null`, no seek clause is added and no cursor parameters are bound. When a cursor is provided, the exact typed seek condition is appended. This avoids optional `:cursor IS NULL OR ...` predicates and is generally clearer and easier to optimize.

### 14.4. Why Doesn't the Code Count Total Elements?

The `KeysetSlice` contract only specifies `content`, `hasNext`, and `nextCursor`. If an application needs `totalElements`, define a dedicated count query with **the exact same business filters** and decide when to invoke it. Do not compute totals just because traditional `Page` DTOs happen to have that field.

### 14.5. Scope Limitations of This Snippet

The snippet focuses on the query algorithm and omits:

- HTTP-layer cursor encoding and signing.
- Tenant ID extraction from security context.
- Timeouts/authorization checks.
- Framework transaction boundaries.
- Handling data mutations across requests.
- Dynamic sort options or nullable timestamps.

These concerns are covered in the sections below.

---

## 15. End-to-End Keyset API Flow Diagram

```text
Client GET /orders?status=PAID&limit=3
             |
             v
          No cursor
             |
             v
    Query ORDER BY createdAt DESC, id DESC
         maxResults = 4
             |
             v
   SQL: [110, 109, 107, 106]
             |
             +-- content = [110, 109, 107]
             |
             +-- peek #106 => hasNext=true
             |
             +-- cursor = keys of #107
             |
             v
     Response + nextCursor
             |
             v
Client GET /orders?status=PAID&cursor=...
             |
             v
Decode/validate cursor (time,id,filter...)
             |
             v
 WHERE time < cursor.time
    OR (time = cursor.time AND id < cursor.id)
             |
             v
   SQL: [106, 105, 103, 102]
             |
             +-- content = [106,105,103]
             |
             +-- cursor = keys of #103
             |
             v
          Continue...
```

This is a **cursor-sequential** API, not an API for “jumping directly to page 1,000” via a numeric page index.

---

## 16. Criteria API: Expressing the Same Conditions with CriteriaBuilder

When filters are dynamic, the Criteria API lets you assemble queries using typed JPA expressions instead of manual JPQL string concatenation.

Key imports:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;
import jakarta.persistence.criteria.Path;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
```

### 16.1. Core Seek Predicate

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);

Path<LocalDateTime> createdAt =
    root.get("createdAt");

Path<Long> id = root.get("id");

Predicate timeBefore = cb.lessThan(
    createdAt,
    cursor.createdAt()
);

Predicate sameTimeAndSmallerId = cb.and(
    cb.equal(createdAt, cursor.createdAt()),
    cb.lessThan(id, cursor.id())
);

Predicate seek = cb.or(
    timeBefore,
    sameTimeAndSmallerId
);
```

This is equivalent to:

```jpql
createdAt < :lastCreatedAt
OR (createdAt = :lastCreatedAt AND id < :lastId)
```

### 16.2. Adding Business Filters

```java
Predicate tenantFilter =
    cb.equal(root.get("tenantId"), tenantId);

Predicate statusFilter =
    cb.equal(root.get("status"), status);

cq.select(root)
  .where(cb.and(
      tenantFilter,
      statusFilter,
      seek
  ))
  .orderBy(
      cb.desc(createdAt),
      cb.desc(id)
  );
```

Keyset limiting:

```java
List<PurchaseOrder> rows = em.createQuery(cq)
    .setMaxResults(pageSize + 1)
    .getResultList();
```

Never call `setFirstResult(...)` on a keyset query. The goal is to **filter by key**, not skip positions.

---

## 17. Complete Criteria API with DTO Projection

You can use `CriteriaBuilder.construct()` to return DTOs directly instead of entities.

```java
public KeysetSlice<OrderCard> nextWithCriteria(
        EntityManager em,
        Long tenantId,
        OrderStatus status,
        OrderCursor cursor,
        int pageSize) {

    if (pageSize <= 0 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid size");
    }

    if (cursor != null &&
            (cursor.createdAt() == null || cursor.id() == null)) {
        throw new IllegalArgumentException("Invalid cursor");
    }

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<OrderCard> cq =
        cb.createQuery(OrderCard.class);

    Root<PurchaseOrder> order =
        cq.from(PurchaseOrder.class);

    Join<PurchaseOrder, Customer> customer =
        order.join("customer", JoinType.INNER);

    Path<LocalDateTime> createdAt =
        order.get("createdAt");

    Path<Long> id =
        order.get("id");

    List<Predicate> filters = new ArrayList<>();

    filters.add(
        cb.equal(order.get("tenantId"), tenantId));

    filters.add(
        cb.equal(order.get("status"), status));

    if (cursor != null) {
        Predicate seek = cb.or(
            cb.lessThan(createdAt, cursor.createdAt()),
            cb.and(
                cb.equal(createdAt, cursor.createdAt()),
                cb.lessThan(id, cursor.id())
            )
        );
        filters.add(seek);
    }

    cq.select(cb.construct(
        OrderCard.class,
        id,
        order.get("orderNumber"),
        createdAt,
        customer.get("displayName")
    ));

    cq.where(filters.toArray(Predicate[]::new));

    cq.orderBy(
        cb.desc(createdAt),
        cb.desc(id)
    );

    List<OrderCard> fetched = em.createQuery(cq)
        .setMaxResults(pageSize + 1)
        .getResultList();

    boolean hasNext = fetched.size() > pageSize;

    List<OrderCard> content = hasNext
        ? List.copyOf(fetched.subList(0, pageSize))
        : List.copyOf(fetched);

    OrderCursor next = null;
    if (hasNext) {
        OrderCard last = content.get(content.size() - 1);
        next = new OrderCursor(last.createdAt(), last.id());
    }

    return new KeysetSlice<>(content, hasNext, next);
}
```

To compile this method in a class, include imports for `Customer`, `PurchaseOrder`, `OrderStatus`, `OrderCard`, `OrderCursor`, `KeysetSlice`, and the Criteria/JDK types listed earlier. The method illustrates the complete filtering/seeking/projection flow; transactions and REST encoding are managed by surrounding layers.

### 17.1. Why Is Criteria Well Suited to Dynamic Filters?

If `status`, `fromTime`, or `customerId` are optional, simply append predicates conditionally:

```java
if (status != null) {
    filters.add(cb.equal(order.get("status"), status));
}

if (fromTime != null) {
    filters.add(
        cb.greaterThanOrEqualTo(
            createdAt,
            fromTime
        )
    );
}
```

In the sample code, `tenantId` is a mandatory filter; never omit it just because the UI omitted a parameter. Tenant must come from a trusted authentication/authorization context rather than trusting a client query parameter.

### 17.2. Do Not Use Criteria to “Forget” Sort Order

If you build a seek predicate for `createdAt DESC, id DESC` yet `cq.orderBy(...)` only sorts by `createdAt`, you reintroduce non-deterministic ordering on timestamp ties. Both **`ORDER BY` and the seek predicate** must use the exact same sort keys and directions.

### 17.3. Typed Paths Prevent Type Mismatches

`Path<LocalDateTime>` and `Path<Long>` clarify comparison types. When a project uses the JPA static metamodel, string attribute names like `"createdAt"` can be replaced with generated metamodel attributes for refactoring safety. That improves maintainability without changing the algorithm.

---

## 18. Comparing JPQL and the Criteria API

| Aspect | JPQL | Criteria API |
|---|---|---|
| Representation | Readable query string | Programmatic Java expression tree |
| Seek predicate | `OR/AND/</=` in JPQL | `cb.or/and/lessThan/equal` |
| Dynamic filters | String fragments or multiple query variants | Add `Predicate` items to a list |
| DTO projection | `SELECT NEW ...` | `cb.construct(...)` |
| Type safety | Validated by provider at parse/execution | Generic types plus optional metamodel support |
| Readability of query logic | Often clearer for static queries | Can become verbose with many predicates |
| Building multiple sort variants | Requires careful string fragment management | Build matching `Order` and seek predicates |
| Final SQL | Generated by provider | Generated by provider |
| Automatically improves speed? | No | No |
| Automatically avoids N+1? | No | No |

**Choose based on query dynamism and team standards**, not because Criteria is “faster than” JPQL. Ultimately the provider compiles both down to SQL.

---

## 19. Multi-Column Seek Conditions in Criteria

For `priority ASC, createdAt DESC, id ASC`, the equivalent Criteria code is:

```java
Path<Integer> priority = root.get("priority");
Path<LocalDateTime> createdAt = root.get("createdAt");
Path<Long> id = root.get("id");

Predicate branch1 = cb.greaterThan(
    priority,
    cursor.priority()
);

Predicate branch2 = cb.and(
    cb.equal(priority, cursor.priority()),
    cb.lessThan(createdAt, cursor.createdAt())
);

Predicate branch3 = cb.and(
    cb.equal(priority, cursor.priority()),
    cb.equal(createdAt, cursor.createdAt()),
    cb.greaterThan(id, cursor.id())
);

Predicate seek = cb.or(
    branch1,
    branch2,
    branch3
);

cq.where(cb.and(businessFilter, seek));

cq.orderBy(
    cb.asc(priority),
    cb.desc(createdAt),
    cb.asc(id)
);
```

This snippet assumes an **extended** entity/cursor with `priority`. It demonstrates the general algorithm rather than compiling standalone against the Section 4 `PurchaseOrder` entity.

### 19.1. Avoiding Bugs When Multiple Sort Options Exist

If the API allows clients to pick arbitrary sort fields/directions, seek predicate generation grows complex. You need:

1. An **allowlist** of valid sort keys.
2. Each sort key paired with its Java/SQL type and direction.
3. A cursor storing the exact values of the active sort keys.
4. `ORDER BY` and seek predicate constructed from **the same sort descriptor**.
5. A unique tie-breaker always appended at the end if not already present.
6. Changing sort options invalidates prior cursors.
7. Explicit null semantics and collation defined for each field.

Never let clients pass raw JPQL strings concatenated directly into `ORDER BY`.

---

## 20. Querying Backward to the Previous Page

Some UIs include a **Previous** button. With the standard list order:

```jpql
ORDER BY o.createdAt DESC, o.id DESC
```

suppose the current page begins with an Order having keys `(firstCreatedAt, firstId)`. Items **preceding** that key have a larger timestamp, or the same timestamp with a larger ID:

```jpql
WHERE
    o.createdAt > :firstCreatedAt
    OR (
        o.createdAt = :firstCreatedAt
        AND o.id > :firstId
    )
```

However, to fetch **the items closest to the current page** and assemble the preceding page, you generally must reverse `ORDER BY` during the query:

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
  AND o.status = :status
  AND (
      o.createdAt > :firstCreatedAt
      OR (
          o.createdAt = :firstCreatedAt
          AND o.id > :firstId
      )
  )
ORDER BY o.createdAt ASC, o.id ASC
```

Then:

1. Fetch at most `pageSize + 1` rows.
2. Determine whether additional items exist even further back (`hasPrevious`).
3. Keep only the `pageSize` items closest to the cursor.
4. **Reverse that list** in Java so the response still matches `createdAt DESC, id DESC`.

### 20.1. Concrete Example

Full list:

```text
[110, 109, 108, 107, 106, 105, 104, 103, 102]
```

Currently viewing page:

```text
[106, 105, 104]
```

First item is `#106`. Querying before cursor `#106` with reversed `ASC` sorting finds the closest items:

```text
[107, 108, 109, 110, ...]
```

With page size 3 plus one peek row:

```text
fetched   = [107, 108, 109, 110]
content   = [107, 108, 109]
reversed  = [109, 108, 107]
```

That is the page immediately preceding the current one in the canonical order.

### 20.2. Why Not Just Flip Comparison Signs While Keeping ORDER BY DESC?

If you query rows `> firstCursor` while keeping `DESC`, the DB returns from the **very top of the list** instead of the adjacent page. Reversing the sort retrieves items **closest to the boundary**.

### 20.3. Cursors for Both Directions

A response supporting bidirectional navigation can return:

- `prevCursor` built from the **first item** of `content`.
- `nextCursor` built from the **last item** of `content`.
- `hasPrevious` and `hasNext` computed from their respective query boundaries.

If you are only building a one-way “Load more” API, avoid complicating it with backward pagination.

---

## 21. Comparisons Involving NULL Need an Explicit Policy

A major pitfall in keyset pagination is nullable sort keys. For instance:

```java
private LocalDateTime shippedAt; // null if not yet shipped.
```

If you want:

```jpql
ORDER BY o.shippedAt DESC
```

different databases place `NULL` first or last depending on dialect and sort direction. Meanwhile:

```jpql
WHERE o.shippedAt < :lastShippedAt
```

never selects rows where `shippedAt` is `NULL`, because comparing against `NULL` evaluates to `UNKNOWN`.

### 21.1. Easiest Option: Choose NOT NULL Sort Keys

Whenever possible, use:

```text
createdAt NOT NULL
id NOT NULL UNIQUE
```

This keeps seek predicates simple, allows direct index usage, and avoids branching over null cases.

### 21.2. If Nullable Sorting Is Mandatory: Define NULL Placement Explicitly

For example, **NULLS LAST**:

```jpql
ORDER BY
    CASE WHEN o.shippedAt IS NULL THEN 1 ELSE 0 END ASC,
    o.shippedAt DESC,
    o.id DESC
```

The logical ordering is:

1. Group `shippedAt IS NOT NULL`, sorted by `shippedAt DESC` and `id DESC`.
2. Group `shippedAt IS NULL`, sorted by `id DESC`.

The cursor must capture the **NULL/non-NULL group** along with the relevant keys.

### 21.3. Seeking When Cursor Is in the Non-NULL Group

With `lastShippedAt != null`:

```jpql
WHERE
    o.shippedAt < :lastShippedAt
    OR (
        o.shippedAt = :lastShippedAt
        AND o.id < :lastId
    )
    OR o.shippedAt IS NULL
```

This selects remaining non-null records after the cursor, followed by the null group at the end.

### 21.4. Seeking When Cursor Is in the NULL Group

With `lastShippedAt == null`:

```jpql
WHERE o.shippedAt IS NULL
  AND o.id < :lastId
```

Never pass `:lastShippedAt = null` into `o.shippedAt < :lastShippedAt` expecting the comparison to work.

### 21.5. Watch Interaction with Filters and Ordering

If the query also filters by `o.tenantId = :tenantId`, both seek branches must sit inside `AND (...)` alongside the filter. And `ORDER BY` must match identically across all pages.

### 21.6. Performance Cost of CASE Sort Rank

`CASE WHEN shippedAt IS NULL THEN ...` can force expression evaluation and prevent direct use of a simple index. Consider a persisted rank column, an expression index, or a DBMS-specific normalization key if workload demands it; databases optimize this differently.

---

## 22. Sorting by Strings: Collation and Normalization

Suppose:

```jpql
ORDER BY c.displayName ASC, c.id ASC
```

The cursor holds `(displayName, id)`. String ordering is determined by database collation:

- Case-sensitive or case-insensitive.
- Accent-sensitive (e.g., Vietnamese diacritics) or insensitive.
- Unicode normalization.
- Locale rules.
- Whitespace and trailing spaces.
- Binary vs linguistic comparison.

### 22.1. Cursor Must Share ORDER BY Semantics

If database `ORDER BY` uses a case-insensitive collation while Java logic compares strings with `String.compareTo()`, results will diverge. Keep string comparisons inside the database query using the same expression and collation as `ORDER BY`.

### 22.2. CASE/Case Normalization Must Match

If sorting with:

```jpql
ORDER BY LOWER(c.displayName) ASC, c.id ASC
```

the seek predicate must also use **`LOWER(c.displayName)`**:

```jpql
WHERE LOWER(c.displayName) > :lastNormalizedName
   OR (
       LOWER(c.displayName) = :lastNormalizedName
       AND c.id > :lastId
   )
```

The cursor must preserve or derive a normalized value compatible with the database. Java's default-locale lowercase may differ from database `LOWER`/collation; when precision is critical, consider a persisted, application-controlled sortable normalized column.

### 22.3. Strings Can Mutate

If a user updates a Customer's name while paginating by name, that Customer's position shifts. Keyset does not prevent this automatically. Evaluate whether the sort key is stable enough for the business flow.

---

## 23. Timestamp Precision, Timezones, and Serializing Cursors

With `LocalDateTime`, databases typically store timestamps without timezone metadata. The system must standardize which timezone those timestamps represent (for instance, UTC convention for `createdAt`).

### 23.1. Never Substitute Client Time for Database-Stored Time

Broken cursor logic:

```java
OrderCursor cursor = new OrderCursor(
    LocalDateTime.now(), lastOrder.getId());
```

`now()` does not match `lastOrder.createdAt` and can skip or duplicate rows.

Correct:

```java
OrderCursor cursor = new OrderCursor(
    lastOrder.getCreatedAt(),
    lastOrder.getId());
```

### 23.2. Preserve Full Precision

If the DB stores microseconds while the JSON encoder truncates to seconds:

```text
DB:     2026-11-05T09:00:00.123456
Cursor: 2026-11-05T09:00:00
```

the next seek compares against the wrong boundary relative to `ORDER BY`. Use a serialization format preserving full precision, or an opaque token preserving typed values.

### 23.3. Timezone Conversions

If the API uses `OffsetDateTime` or `Instant` instead of `LocalDateTime`, align database, JDBC, and JSON conversions consistently. Never mix user local time with UTC keys without explicit conversion.

### 23.4. Do Not Treat Timestamps as Unique Keys

Even microsecond timestamps can collide under batch inserts, clock resolution limits, or concurrent events. An ID tie-breaker is still mandatory.

---

## 24. Cursors at the HTTP Layer: Should Not Be Arbitrary Raw Strings

An API might receive:

```http
GET /api/orders?status=PAID&limit=20&cursor=eyJ2IjoxLC4uLn0
```

A token might encode:

```json
{
  "version": 1,
  "direction": "next",
  "sort": "createdAt:desc,id:desc",
  "lastCreatedAt": "2026-11-07T15:00:00.000000",
  "lastId": 107,
  "tenantId": 1,
  "filterFingerprint": "some-server-computed-digest"
}
```

This is purely **illustrative logical content**; do not expose `tenantId` or sensitive filter metadata as plain Base64 JSON if doing so violates security policy.

### 24.1. Base64 Is Not Tamper Protection

A plain Base64-encoded cursor is trivial to decode and alter. If the backend blindly trusts `tenantId`, sort order, or filters from the token without verification, a user can tamper with the cursor to access unauthorized data ranges.

Best practices:

- Always take tenant/authorization strictly from a trusted identity context.
- Validate cursor version, field types, and bounds.
- Bind the cursor to the current filter, sort, and direction.
- Use HMAC signing or authenticated encryption when tamper resistance or confidentiality is needed.
- Manage server-side secrets with key rotation.
- Enforce a TTL if cursors should expire.
- Bound maximum token size and reject malformed inputs.

### 24.2. Filter Fingerprint

If the first page used:

```text
tenant=1
status=PAID
skuPrefix=A-
orderBy=createdAt DESC,id DESC
```

a subsequent request must not switch `status` to `NEW` while reusing the old cursor as if it continued the same list.

One pattern:

1. Canonicalize request filters and sort parameters.
2. Compute a fingerprint (or embed inside a signed cursor).
3. Compare against the cursor's fingerprint.
4. On mismatch, reject the cursor and require restarting pagination.

### 24.3. Must All Filters Be Encoded Inside the Cursor?

Not necessarily. The API can require the client to resend filters on each call while the token carries only a fingerprint. Still, the server must compute the fingerprint from **authenticated/validated filters**, never from a client-supplied tenant parameter.

### 24.4. Cursor Versioning

When sort order or payload structure evolves, older cursors may become incompatible. A `version` field lets the server reject obsolete tokens cleanly or handle backward compatibility explicitly rather than misreading data silently.

---

## 25. Do Not Paginate Over Child JOIN Rows When Items Are Root Entities

An API requirement:

> Find Orders that have at least one Line whose SKU starts with `A-`, paginated via keyset by `(createdAt, id)`.

Wrong when roots are accidentally multiplied:

```jpql
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE l.sku LIKE :prefix
ORDER BY o.createdAt DESC, o.id DESC
```

An Order with multiple matching Lines appears multiple times in the result list. When fetching `pageSize + 1`, row count no longer matches Order count, corrupting `hasNext` and the cursor.

### 25.1. Use EXISTS Instead of JOIN to Filter Roots

```jpql
SELECT o
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
  AND o.status = :status
  AND EXISTS (
      SELECT l.id
      FROM OrderLine l
      WHERE l.order = o
        AND l.sku LIKE :prefix
  )
  AND (
      o.createdAt < :lastCreatedAt
      OR (
          o.createdAt = :lastCreatedAt
          AND o.id < :lastId
      )
  )
ORDER BY o.createdAt DESC, o.id DESC
```

For the first page, omit the seek clause just as before.

`EXISTS` qualifies roots having matching children without generating one outer row per matching child logically.

### 25.2. Correctness When an Order Has Multiple Matching Lines

```text
Order#1001:
  A-01
  A-02
  A-03

EXISTS:
  Condition is TRUE once for Order#1001.

Does not emit 3 root rows.
```

### 25.3. EXISTS Is Not Guaranteed to Always Beat JOIN DISTINCT in Speed

The database may optimize `EXISTS` into a semi-join or another plan. Measure `EXPLAIN`, selectivity, indexes, and row counts. Still, for “has at least one child,” `EXISTS` clearly models **root-level granularity**.

### 25.4. Multiple Conditions on the Same Child

If one Line must simultaneously have SKU A and quantity >= 2:

```jpql
AND EXISTS (
    SELECT l.id
    FROM OrderLine l
    WHERE l.order = o
      AND l.sku LIKE :prefix
      AND l.quantity >= :minQuantity
)
```

Do not split into two separate `EXISTS` clauses if the rule requires **the same Line** to match both conditions; two `EXISTS` predicates can be satisfied by two different Lines.

---

## 26. Combining Criteria API and EXISTS

A Criteria subquery:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<OrderCard> cq =
    cb.createQuery(OrderCard.class);

Root<PurchaseOrder> order =
    cq.from(PurchaseOrder.class);

Subquery<Long> subquery =
    cq.subquery(Long.class);

Root<OrderLine> line =
    subquery.from(OrderLine.class);

subquery.select(line.get("id"));

subquery.where(
    cb.equal(line.get("order"), order),
    cb.like(line.get("sku"), skuPrefix)
);

Predicate hasMatchingLine = cb.exists(subquery);
```

Import:

```java
import jakarta.persistence.criteria.Subquery;
```

Then add to `filters`:

```java
filters.add(hasMatchingLine);
```

and keep the corresponding seek predicate on `order.createdAt` and `order.id`.

### 26.1. Why Not Use a To-Many JOIN and Deduplicate After Pagination?

If a Criteria query joins `lines` and produces duplicate roots, deduplicating via Java `distinct()` after `setMaxResults(pageSize + 1)` will distort `hasNext` or shorten pages. Design the query so **each root occupies one logical slot** from the start.

### 26.2. Criteria Root Separation Between Subquery and Outer Query

`line` is the subquery `Root`; `order` is the outer query `Root`. The predicate `line.order = order` correlates them. Do not replace either with unrelated roots and accidentally test whether **any Line in the entire database** matches.

---

## 27. Keyset for Simple DTOs: Avoid Unnecessary Graph Fetching

If the UI only needs:

```text
orderId
orderNumber
createdAt
customerName
```

a DTO projection is natural:

```jpql
SELECT NEW demo.dto.OrderCard(
    o.id,
    o.orderNumber,
    o.createdAt,
    c.displayName
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE o.tenantId = :tenantId
  AND o.status = :status
  AND (
      o.createdAt < :lastCreatedAt
      OR (
          o.createdAt = :lastCreatedAt
          AND o.id < :lastId
      )
  )
ORDER BY o.createdAt DESC, o.id DESC
```

### 27.1. No Need to Select Full Entities for a Handful of Columns

Returning managed `PurchaseOrder` entities for serialization risks N+1 on lazy associations or failures after context closure. DTOs control loaded columns while keeping cursor keys intact.

### 27.2. If Collections Are Needed, Do Not Pair JOIN FETCH Directly with Page Limits

For example:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
LEFT JOIN FETCH o.lines
ORDER BY o.createdAt DESC, o.id DESC
```

followed by `setMaxResults(pageSize + 1)` triggers non-portable **collection fetch pagination**: multi-line Orders generate multiple SQL rows and risk in-memory pagination, warnings, or heavy overhead.

### 27.3. Keyset Alone Does Not Cure Collection Fetch Pagination

Even with a valid seek predicate, if the row limit applies to JOIN rows before root assembly, collections can be truncated or page counts wrong. Separate root paging from collection fetching.

---

## 28. Two-Step Strategy: Keyset IDs First, Then Fetch Graph

When the API needs each Order with all of its `OrderLine`s:

**Step 1: Fetch root IDs** in keyset order:

```jpql
SELECT o.id, o.createdAt
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
  AND o.status = :status
  AND (
      o.createdAt < :lastCreatedAt
      OR (
          o.createdAt = :lastCreatedAt
          AND o.id < :lastId
      )
  )
ORDER BY o.createdAt DESC, o.id DESC
```

Limit to `pageSize + 1`. The `(id, createdAt)` pairs provide everything needed to compute `hasNext` and build the cursor.

**Step 2: Fetch only the Orders belonging to `content`**, excluding the extra peek row:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN FETCH o.customer
LEFT JOIN FETCH o.lines
WHERE o.id IN :ids
```

**Step 3: Reorder roots to match the Step 1 ID order**:

```java
Map<Long, PurchaseOrder> byId = new HashMap<>();

for (PurchaseOrder order : fetched) {
    byId.put(order.getId(), order);
}

List<PurchaseOrder> ordered = new ArrayList<>();

for (Long id : pageIds) {
    PurchaseOrder order = byId.get(id);
    if (order != null) {
        ordered.add(order);
    }
}
```

### 28.1. Why Restore Ordering?

SQL `WHERE id IN (...)` makes no guarantee to return rows in the Java `List` order. With keyset pagination, response order is critical for the cursor to advance correctly. Reorder by `pageIds` or apply an appropriate `ORDER BY`.

### 28.2. Do Not Fetch the Extra Peek Row

If `pageSize + 1` fetches 21 IDs while only 20 Orders belong in the response, Step 2 should fetch only the 20 content IDs; the 21st ID was solely for checking `hasNext`. Fetching it adds zero correctness while pulling extra child rows.

### 28.3. Handle Empty ID Lists

Never execute JPQL `WHERE id IN :ids` with `ids = []` if the provider/database rejects empty `IN` syntax. When Step 1 returns zero IDs, immediately return empty content and `hasNext = false`.

### 28.4. Concurrent Changes Between the Two Queries

An Order may be deleted or change status between Step 1 and Step 2, causing the second query to return fewer items than `pageIds`. Apply transaction isolation or a consistency policy fitting your use case; two-step keyset does not create a snapshot automatically.

---

## 29. Separate Child DTO Query Instead of JOIN FETCH

Another option keeps root content as DTOs and queries children separately:

**Root page query:**

```jpql
SELECT NEW demo.dto.OrderCard(
    o.id,
    o.orderNumber,
    o.createdAt,
    c.displayName
)
FROM PurchaseOrder o
JOIN o.customer c
WHERE ...
ORDER BY o.createdAt DESC, o.id DESC
```

**Child query:**

```jpql
SELECT NEW demo.dto.OrderLineCard(
    l.order.id,
    l.id,
    l.sku,
    l.quantity
)
FROM OrderLine l
WHERE l.order.id IN :ids
ORDER BY l.order.id, l.id
```

Sample DTO:

```java
package demo.dto;

public record OrderLineCard(
    Long orderId,
    Long lineId,
    String sku,
    int quantity
) {}
```

Then group `OrderLineCard` instances by `orderId` in Java and attach them to each Order's nested DTO.

### 29.1. Benefits

- Does not materialize the entity graph.
- Avoids collection fetch pagination altogether.
- Selects only required DTO columns.
- Can add aggregates (line count, total) cleanly.
- One child query fetches all Lines for an entire root page, avoiding N+1.

### 29.2. Costs

- Adds an extra SQL statement.
- Requires grouping/reordering in application code.
- Needs a consistency policy across statements.
- Unsuitable if the caller needs a managed entity graph to mutate in the same unit of work.

**Do not optimize mechanically by minimizing query count:** two small, focused queries often beat one giant JOIN fetch.

---

## 30. Matching Indexes to Filters and ORDER BY

Suppose the keyset query always runs:

```jpql
WHERE o.tenantId = :tenantId
  AND o.status = :status
  AND (o.createdAt < :time OR
       (o.createdAt = :time AND o.id < :id))
ORDER BY o.createdAt DESC, o.id DESC
```

An index to consider:

```sql
CREATE INDEX idx_order_tenant_status_time_id
ON purchase_orders (
    tenant_id,
    order_status,
    created_at DESC,
    id DESC
);
```

Rationale:

- `tenant_id` and `order_status` are equality filters.
- `created_at` and `id` match the sort/seek keys.
- The database can use the index to locate the boundary after the cursor and read only the needed rows.

### 30.1. Is Index Usage Guaranteed?

No. The optimizer may pick another plan depending on:

- Tenant/status distribution.
- Cardinality and selectivity.
- Remaining rows past the cursor.
- Table statistics.
- Row width and index coverage.
- Joins and additional `WHERE` predicates.
- DBMS version and hints/configuration.

Inspect `EXPLAIN`/actual execution plans on the deployment database.

### 30.2. Column Order Matters in Composite Indexes

When filtering by equality on `tenant_id` and `status`, placing them ahead of sort keys is usually a reasonable starting point. However, if `status` has high cardinality or query filters vary dynamically, the optimal index layout may differ.

### 30.3. Is DESC in Indexes Portable?

Syntax, reverse-scan capability, and optimization of mixed composite directions vary across DBMSs. DDL here is illustrative; verify on your target engine.

### 30.4. Both Offset and Keyset Can Use Indexes

Do not claim that offset pagination “cannot use an index.” It can scan an index in sort order, yet still has to skip an offset-proportional number of entries. Keyset seeks to eliminate that skipping via boundary predicates.

---

## 31. Performance and Execution Plans

A proper comparison should measure:

| Metric | Meaning |
|---|---|
| SQL duration | Time spent by the DB executing the query |
| Rows examined | Number of rows/index entries the DB had to inspect |
| Rows returned | Number of rows actually transmitted back |
| Sort/temporary operations | Whether external sorting/hashing outside an index was needed |
| Round trips | How many SQL statements JPA emitted |
| Memory/GC | Whether a large entity graph was materialized |
| Endpoint latency | Total time from request receipt to DTO serialization |
| Correctness | Zero duplicate/missing IDs on a static dataset |
| Concurrent behavior | Whether insert/update/delete behavior honors the API contract |

### 31.1. A Large JOIN Can Still Make Keyset Slow

If the root query yields 20 Orders yet JOIN-fetches 20,000 Lines, SQL row counts remain large. Keyset optimizes **selecting ordered roots**, not bounding how many children each root owns.

### 31.2. OR Predicates Can Still Have Overhead

`createdAt < :time OR (createdAt = :time AND id < :id)` is portable and explicit, yet the optimizer still has to evaluate an `OR`. Some databases exploit composite indexes on this pattern seamlessly, while others benefit from a query rewrite or native tuple comparison. Measure the plan before picking a vendor-specific implementation.

### 31.3. Control Caching in Benchmarks

If the persistence context already holds all Customers or the second-level cache is warm, SQL counts and timings will differ from cold requests. Benchmark both cold and warm cases as appropriate, with realistic data sizes and production provider settings.

---

## 32. Concurrently Changing Data: What Keyset Helps With and What It Doesn't

Suppose the initial sequence is:

```text
[110, 109, 108, 107, 106, 105, 104]
```

Page 1:

```text
[110, 109, 108]
cursor = 108
```

Before page 2 loads, a new Order#111 is inserted at the top:

```text
[111, 110, 109, 108, 107, 106, 105, 104]
```

**Offset page 2** (`OFFSET 3`) would repeat `#108`. **Keyset** with `id < 108` (for `id DESC`) still starts at `#107`, avoiding duplicate `#108` caused by an insert ahead of the cursor.

### 32.1. Protection Against Drift from Pre-Cursor Inserts

This is keyset's major advantage in feeds: page position is anchored by the last seen key rather than “skip N current rows.”

### 32.2. What If a Record Mutates Its Sort Key?

If Order#105 has its `createdAt` updated to a time newer than the cursor, it moves from the “unseen” side to the “already passed” side. Subsequent seeks may never see it.

If Order#109 was already seen and has its `createdAt` updated to an older timestamp, it can appear again on a later page.

**Keyset does not guarantee exactly-once delivery when sort keys mutate.**

### 32.3. Soft Deletes, Status Changes, Tenant Membership

If an Order flips from `status = PAID` to `CANCELLED` between requests, it vanishes from the filtered set; flipping the other way makes it appear late. If authorization changes, the server must still re-verify permissions on every call.

### 32.4. Snapshots When Immutable Traversal Is Required

For exports, batch jobs, or reconciliation requiring strong consistency:

- A suitable snapshot transaction for reasonably bounded jobs.
- A dataset version or snapshot ID.
- A staged table listing IDs to process.
- Filtering by `createdAt <= :snapshotBoundary` if business rules guarantee immutability—though that alone won't stop updates/deletes.
- Idempotency/deduplication policies during processing.

Simply putting a timestamp in a cursor never turns a query sequence into an immutable snapshot.

---

## 33. “High-Water Mark” and Point-in-Time Bounds

A feed API may capture an **upper boundary** on the first request:

```jpql
WHERE o.createdAt <= :upperBoundary
```

and preserve that predicate across subsequent seeks so newer Orders are excluded.

However:

- Late-arriving Orders inserted with a backdated `createdAt` before `upperBoundary` can still show up.
- Existing Orders can still be deleted or change status.
- `createdAt` is not equivalent to commit timestamp.
- If timestamps are mutable, the record set is not fixed.
- Replica lag can affect visibility.

A high-water mark is simply a **key-based bound**; useful in many scenarios, yet not equivalent to a database snapshot or transaction isolation.

### 33.1. When Is It Useful?

If data is append-only, `createdAt` is immutable, and commit/arrival semantics are well-behaved, `upperBoundary` stabilizes traversal of a bounded feed. Document those assumptions clearly in the API contract.

---

## 34. When Is totalElements Needed Alongside a Cursor?

Some UIs still display:

```text
Showing 20 / 10,000 transactions
```

Then run a separate count query:

```jpql
SELECT COUNT(o)
FROM PurchaseOrder o
WHERE o.tenantId = :tenantId
  AND o.status = :status
```

### 34.1. Total Set Count vs Remaining Count?

Decide the semantics explicitly:

- **Total matching the filter:** count excludes the seek predicate.
- **Records remaining after the cursor:** count includes the seek predicate.
- **Total as of the initial snapshot:** requires strong snapshot guarantees or a snapshot-bound count cache.

Never label a remaining count as `totalElements` without documenting it explicitly.

### 34.2. Count Is Not Needed for hasNext

`pageSize + 1` detects whether rows follow the current page without a full-table `COUNT`.

### 34.3. Count Can Be Very Expensive

If the first page fetches 20 rows rapidly via an index while `COUNT` scans millions of rows, the endpoint slows down solely for decorative metadata. For infinite scroll, cursor/slice pagination is usually far better than exact total counts.

---

## 35. REST Response and Cursor Example

A response:

```json
{
  "items": [
    {
      "id": 110,
      "orderNumber": "ORD-110",
      "createdAt": "2026-11-08T10:00:00"
    },
    {
      "id": 109,
      "orderNumber": "ORD-109",
      "createdAt": "2026-11-08T10:00:00"
    },
    {
      "id": 107,
      "orderNumber": "ORD-107",
      "createdAt": "2026-11-07T15:00:00"
    }
  ],
  "hasNext": true,
  "nextCursor": "opaque-signed-token"
}
```

The backend parses the token into `OrderCursor(createdAt, id)`, validates version/filter/tenant/sort, and executes the matching JPA query.

### 35.1. Do Not Force Clients to Construct Cursors from Arbitrary Items

When an API uses opaque cursors, clients should only pass back tokens issued by the server. Even if clients are allowed to send raw cursor values, the server must still validate inputs and enforce permission filters—a cursor is never an authorization token.

### 35.2. An Invalid Cursor Is an Input Error, Not a Random JPA Error

Examples:

- Missing ID.
- Malformed timestamp format.
- Unsupported cursor version.
- Expired cursor.
- Sort mismatch against the request.
- Filter fingerprint mismatch.
- Tampered token or invalid signature.

Return an appropriate HTTP error (such as `400 Bad Request` for an invalid cursor) per your API contract rather than letting provider `IllegalArgumentException` traces leak internal details.

### 35.3. Stateless HTTP

Cursors allow clients to continue cleanly without storing `pageIndex` in server session state. That said, servers can still opt for server-side cursors/sessions when snapshots or large state cannot safely fit into a token—a separate architectural trade-off.

---

## 36. Spring Data JPA and Keyset Pagination

In Spring Data JPA, traditional `Pageable` is typically tied to offset/page indices. You can implement a custom repository/service using `EntityManager` with `setMaxResults` and seek predicates as shown earlier.

Some Spring Data versions include `Scroll`/`Window` APIs and keyset scrolling support at the framework level. **Availability and exact API names depend on the Spring Data version**, so do not assume every Spring Data JPA project exposes the identical interface.

### 36.1. Clean Custom Repository

A custom repository interface:

```java
public interface OrderSeekRepository {
    KeysetSlice<OrderCard> nextPage(
        Long tenantId,
        OrderStatus status,
        OrderCursor after,
        int pageSize
    );
}
```

The implementation injects `@PersistenceContext EntityManager` and invokes the JPQL or Criteria query described above.

### 36.2. Service Holding a Read-Only Transaction

```java
@Service
public class OrderFeedService {

    private final OrderSeekRepository repository;

    public OrderFeedService(OrderSeekRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public KeysetSlice<OrderCard> getNext(
            Long tenantId,
            OrderStatus status,
            OrderCursor cursor,
            int size) {

        return repository.nextPage(
            tenantId, status, cursor, size);
    }
}
```

Import Spring's `@Service` and `@Transactional`. Never treat `readOnly = true` as guaranteeing identical snapshots across requests; it is a transaction intent/hint, while isolation must be configured and understood explicitly.

### 36.3. When to Use Framework Scrolling APIs?

If your framework version provides keyset scrolling matching your contract, it can reduce boilerplate. Still verify:

- Sort keys are fully included in projections.
- A unique tie-breaker is appended.
- `NULL` behavior is handled properly.
- Any joins, projections, or associations in use are supported.
- Cursors bind properly to filters and security context.
- Forward/backward directions match requirements.
- Page size bounds and SQL logs look clean.

Understanding underlying JPQL/Criteria principles makes it straightforward to diagnose framework behavior and avoid APIs that “sound right” while querying at the wrong granularity.

---

## 37. Keyset and Caching

JPA's first-level cache holds loaded entities within the same persistence context. Second-level and query caches can also change observed SQL.

When using DTO projections:

- The provider typically skips full entity graph materialization.
- Selected columns are read straight from the database.
- Cursor accuracy still depends on transaction visibility and database state.

When using entity queries:

- An already-managed entity in a long-lived context may hold stale state.
- Query filtering/ordering uses database state, while Java object state in the context might not refresh automatically.
- Keep persistence context lifecycles scoped tightly—never share one across multiple requests.

### 37.1. Never Build Cursors from Out-of-Date Stale Objects

If a timestamp or sort key changed in the database while a managed entity holds stale state, deriving a cursor from stale Java fields misaligns with what SQL just sorted on. Direct DTO projection of key columns or fresh contexts are easier to reason about in read APIs.

### 37.2. Query Caches Do Not Replace Consistency Policies

Caching can help performance or complicate freshness guarantees. Keyset is solely a sort-key traversal mechanism; it does not invalidate caches automatically.

---

## 38. Unique Keys, Immutability, and Edge-Case Types

### 38.1. IDs Must Be Unique and Comparable

With `Long id`, less-than/greater-than comparison is straightforward. With UUIDs:

- Random UUIDs may be stored or ordered differently as binary vs text across databases.
- Portable JPQL does not guarantee every provider supports `>`/`<` on UUIDs identically to numeric IDs.
- When seeking is needed, pick a sortable unique key or a tested vendor-specific strategy.

An opaque identifier lacking a stable, portable total order **does not automatically qualify as a valid keyset tie-breaker**.

### 38.2. Primary Keys Must Remain Immutable

An entity's JPA primary key should never change once persisted, and both database and application must uphold that rule. Changing an identifier invalidates previously issued cursors.

### 38.3. Soft Deletes

If `deleted = false` is part of the filter, include it on every page. If an Order is soft-deleted after already being viewed, it drops out of the set—which is valid business behavior.

### 38.4. Missing Unique Tie-Breakers

If two Orders share `createdAt` and `priority` with no `id` in the sort, **ordering is incomplete**. You cannot construct a unique cursor from tied values without risking skips or duplicates.

---

## 39. Keyset When Sorting by a Collection Value

Suppose you want Orders sorted by the smallest SKU among their Lines.

Semantically broken:

```jpql
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
ORDER BY l.sku ASC, o.id ASC
```

An Order has many SKUs; there is no single `l.sku` representing the Order in `ORDER BY`. SQL `DISTINCT` and pagination cannot guarantee a clean root ordering here.

### 39.1. Define an Aggregate Sort Key

Example:

```jpql
SELECT o.id, MIN(l.sku)
FROM PurchaseOrder o
LEFT JOIN o.lines l
GROUP BY o.id
ORDER BY MIN(l.sku) ASC, o.id ASC
```

Each root gets one group and one `MIN(l.sku)` value. The cursor must store both the `MIN` value and `id`, plus handle `NULL` when an Order has no Lines.

### 39.2. Aggregate Keys Can Mutate

If a new Line with an even smaller SKU is added to an Order, `MIN(l.sku)` changes and the Order shifts position between requests. Keyset cannot stop that movement.

### 39.3. When Should You Use a Dedicated Reporting Table?

For very large grouped queries, keyset over aggregates may require native SQL, a reporting view, or a materialized summary table keyed by Order. Evaluate summary freshness and consistency trade-offs before committing.

---

## 40. Keyset with JOIN DISTINCT and GROUP BY

Keyset pagination must operate on **one row per logical list item**.

If a content query uses `GROUP BY` on `Customer` and seeks by `totalSpent DESC, customerId DESC`, the cursor must store:

```text
(totalSpent, customerId)
```

and the condition must sit in the aggregate-appropriate clause (usually `HAVING`, or an outer query over a grouped derived table in native SQL).

Conceptual example:

```text
SELECT Customer + SUM(Order.amount)
GROUP BY Customer
HAVING SUM(Order.amount) < :lastTotal
   OR (SUM(Order.amount) = :lastTotal
       AND Customer.id < :lastId)
ORDER BY SUM(Order.amount) DESC, Customer.id DESC
```

Support for expressions inside `HAVING`, return types of `SUM`, and query plans depend on the provider and database. Test complex reports in portable JPQL carefully; never assume `WHERE SUM(...) < ...` is valid, as aggregates are not allowed directly in `WHERE`.

### 40.1. Counting Groups When Totals Are Needed

If the API needs the total number of items in a grouped report, `COUNT(o)` on the `PurchaseOrder` source is not the number of groups. Counting groups is a separate problem requiring an equivalent query or a native SQL derived-table count.

### 40.2. Keyset Does Not Require Root Entities

Keyset can paginate DTO groups just as well, provided:

- Every row/group has deterministic sort keys.
- Groups have a unique tie-breaker.
- The cursor holds all key values.
- Predicates evaluate on group-level semantics.
- The SQL/JPQL provider supports the needed expressions.

---

## 41. When Is Keyset Pagination Not Appropriate?

No single pagination strategy fits every UI.

### 41.1. Jumping Directly to Arbitrary Page N

A back-office UI requiring:

```text
Page 1, 2, 3, ... 500
Jump to page 320
```

fits offset pagination more naturally because the client knows `pageIndex`. Keyset requires boundary keys near that target position, so arbitrary page jumps are unsupported without auxiliary index/cursor maps.

### 41.2. Sorting by Volatile Scores

If items are ordered by a “hot score” updated every second, items repeatedly cross cursor boundaries. Keyset cannot prevent duplicates or gaps on mutable rankings.

### 41.3. Sorting by Expressions Hard to Compare Portably

Sorting by JSON fields, full-text relevance scores, vendor functions, or random UUIDs may not map cleanly to `<`/`>` in JPQL. Native SQL may fit better once semantics and indexing are verified.

### 41.4. Exact Totals and Numbered Pages Required

When UX centers on `Page 1/100` with exact `totalElements`, keyset can still be used yet does not replace `COUNT` or direct page links. Weigh real value before adding cursor complexity.

### 41.5. Small Datasets

With a few hundred rows and rare deep pages, offset pagination is simple, fast enough, and easy to maintain. Do not build complex HMAC-signed cursor machinery for negligible gain.

---

## 42. Distinguishing Algorithmic Bugs from Implementation Bugs

| Symptom | Likely Cause | Fix |
|---|---|---|
| Last item repeats on next page | Using `<=`/`>=` | Use strict inequalities |
| Items with matching timestamps skipped | Timestamp-only cursor | Add unique tie-breaker |
| Wrong status/tenant Orders returned | Missing parentheses around `OR` | Wrap seek predicate in `AND (...)` with filters |
| Next page starts in wrong direction | Comparison sign opposite sort direction | `>` for ASC, `<` for DESC |
| Next page skips one item | Cursor built from extra peek row | Build cursor from last returned `content` item |
| `hasNext` inaccurate | To-many JOIN multiplying root rows | Use `EXISTS` or paginate root keys first |
| SQL `ORDER BY` has only `createdAt` | Ties non-deterministic | Add `id` tie-breaker |
| Mixed sort order fails | Same comparison sign used for all keys | Build lexicographical predicate per direction |
| `NULL` rows disappear | `<`/`>` against `NULL` yields `UNKNOWN` | Use explicit NULL groups/branches |
| Repeats/skips after rename | Mutable sort key or collation mismatch | Use stable sort keys or snapshot policy |
| Cursor fails after serialization | Truncated timestamp precision | Encode full key precision |
| Cursor reused across changed filters | Missing filter/sort binding | Compute and validate fingerprint |
| Cursor tampered with | Unsigned Base64 only | Use HMAC or authenticated encryption |
| User sees another tenant's data | Trusting `tenantId` from cursor/request | Enforce server-side authorization filters |
| Deep pages slow | Missing composite index or bad plan | Check `EXPLAIN` and align composite index |
| N+1 despite working keyset | Lazy associations touched during DTO mapping | Use DTO projections or explicit fetch plans |
| Truncated child collections | Limit applied to collection fetch join | Paginate IDs first, then fetch collections |
| Previous page returns items too far back | Reversed predicate without reversing `ORDER BY` | Reverse sort during backward query, then reverse list |
| `IN` query scrambles item order | `IN` preserves no order | Reorder by page IDs |
| Concurrent dataset changes cause duplicates | Mutable keys or concurrent writes | Use snapshots or idempotent processing |
| Tests pass yet production breaks | Test data lacked timestamp ties | Add rows with identical sort keys |
| UUID cursors behave strangely | No portable sortable comparison | Pick an appropriate sortable key or native strategy |

---

## 43. Lab A — Single-Key Keyset

1. Create 30 Orders with IDs 1 through 30.
2. Query `ORDER BY id DESC` with `setMaxResults(5)`.
3. Record the first five IDs.
4. Use the last ID as the cursor.
5. Query `WHERE id < :lastId`.
6. Continue until no results remain.
7. Merge all pages and confirm zero duplicate or missing IDs on the static dataset.
8. Switch to `<=` and observe the last item repeating.
9. Flip the sort to `id ASC` and switch comparison to `>`.

## 44. Lab B — Timestamp Ties

1. Create 10 Orders, at least 5 sharing the exact same `createdAt`.
2. Query sorted solely by `createdAt DESC`.
3. Use page size 2.
4. Use a timestamp-only cursor and observe rows sharing the timestamp being skipped.
5. Change the sort to `createdAt DESC, id DESC`.
6. Change the cursor to `(lastCreatedAt, lastId)`.
7. Implement the two-branch seek predicate.
8. Verify traversing all 10 Orders yields zero duplicates or gaps on static data.
9. Explain why a unique tie-breaker is mandatory.

## 45. Lab C — JPQL and pageSize + 1

1. Define the `OrderCard` DTO.
2. Write the first-page query and the after-cursor query.
3. Choose `pageSize = 3` and call `setMaxResults(4)`.
4. Compute `hasNext`.
5. Exclude the extra record from the response.
6. Generate `nextCursor` from the last returned item.
7. Continue through the final page.
8. Verify the final page has `hasNext = false` and `nextCursor = null` per the example contract.
9. Intentionally test taking the cursor from the peek row and note the skipped item.

## 46. Lab D — Criteria API Equivalent

1. Use `CriteriaBuilder` and `CriteriaQuery<OrderCard>`.
2. Create `Root<PurchaseOrder>` and join `Customer`.
3. Create typed `Path` references for `createdAt` and `id`.
4. When a cursor is present, build `cb.or(cb.lessThan(...), cb.and(cb.equal(...), cb.lessThan(...)))`.
5. Add tenant and status filters.
6. Apply `cq.orderBy(cb.desc(createdAt), cb.desc(id))`.
7. Set `setMaxResults(pageSize + 1)`.
8. Cross-check IDs and pages against JPQL on the same dataset.
9. Test an optional filter and confirm the no-cursor query contains no spurious predicate.
10. Compare generated SQL on a real provider.

## 47. Lab E — Mixed Sort Directions

1. Add a non-null, immutable `priority: Integer` field in a test model.
2. Sort by `priority ASC, createdAt DESC, id ASC`.
3. Insert data containing tied priorities and tied timestamps.
4. Build a three-field cursor.
5. Write the three corresponding `OR` branches.
6. Build those three `Predicate` branches using the Criteria API.
7. Traverse the entire dataset.
8. Intentionally flip one comparison operator to observe the failure.
9. Explain the lexicographical comparison algorithm.

## 48. Lab F — Querying the Previous Page

1. Use the dataset with IDs 110..101.
2. Traverse three pages in `DESC` order.
3. On page two, take the first element as `beforeCursor`.
4. Apply `createdAt > ... OR (... AND id > ...)`.
5. Reverse `ORDER BY` to `ASC, ASC`.
6. Limit to `pageSize + 1`.
7. Reverse the content list back to `DESC`.
8. Confirm it matches the exact preceding page.
9. Test the first-page boundary and partial pages smaller than `pageSize`.

## 49. Lab G — NULLS LAST

1. Create a test entity with a nullable `shippedAt`.
2. Sort using `CASE` so non-nulls precede `NULL`s.
3. For a non-null cursor, include the “older date or same date with smaller ID” branch plus `IS NULL`.
4. For a `NULL` cursor, use `IS NULL AND id < :lastId`.
5. Verify no `NULL` row is dropped across the group transition.
6. Compare SQL on two DBMSs with different default `NULL` placement rules.
7. Measure performance when `ORDER BY` uses `CASE`.
8. Explain why `NOT NULL` sort keys are much easier to implement.

## 50. Lab H — Cursor Validation

1. Construct a cursor payload with version, sort, keys, and filter fingerprint.
2. Encode in your chosen format.
3. Sign with HMAC using a server-side secret or library-supported integrity mechanism.
4. Tamper with `lastId` in the token and confirm the request is rejected.
5. Change the `status` filter while keeping the old token.
6. Replay a tenant 1 cursor while authenticated as tenant 2.
7. Test unparseable timestamps or truncated precision.
8. Enforce a max token size and expiration policy.
9. Never treat plain Base64 encoding as authentication.

## 51. Lab I — To-Many JOIN and EXISTS

1. Create an Order with 10 SKU A Lines alongside many other Orders.
2. Query with `JOIN` on `lines` and `pageSize + 1`.
3. Observe duplicate roots or wrong page counts.
4. Switch to `EXISTS`.
5. Confirm each Order occupies exactly one slot in the results.
6. Combine tenant/status/seek filters with proper parentheses.
7. Compare execution plans.
8. Do not assume `EXISTS` is always faster; evaluate indexes and selectivity.

## 52. Lab J — Two-Step Graph Fetch

1. Paginate Order IDs with a seek predicate.
2. Use `pageSize + 1` to determine `hasNext`.
3. Take only the `content` IDs, discarding the peek row.
4. Fetch `Orders + Customer + Lines` via `WHERE id IN :ids`.
5. Do not paginate the fetch query.
6. Reorder according to the ID list.
7. Verify Line collections are complete.
8. Simulate an Order deleted between the two queries.
9. Evaluate an appropriate transaction/isolation policy.
10. Compare DTO projections vs fetching the full graph.

## 53. Lab K — Indexing and Performance

1. Populate a large Orders table with realistic tenant/status/time distributions.
2. Create a composite index on `(tenant_id, order_status, created_at DESC, id DESC)`.
3. Run offset pagination at page 0, depth 10,000, and depth 100,000.
4. Run keyset pagination at equivalent depths using cursors.
5. Record execution plans and rows examined.
6. Compare SQL latency and endpoint latency.
7. Repeat with an `EXISTS` child filter added.
8. Test alternative index layouts and inspect optimizer choices.
9. Never draw conclusions from a single run or tiny dataset.

## 54. Lab L — Mutating Data

1. Fetch the first page ordered by `createdAt DESC, id DESC`.
2. Insert a new Order positioned ahead of the cursor.
3. Fetch the next page via offset and note the duplicate risk.
4. Fetch the next page via keyset and compare.
5. Update an unseen Order's `createdAt` so it moves before the cursor.
6. Observe the risk of skipping that item.
7. Update an already-seen Order so it moves after the cursor.
8. Observe the risk of seeing it again.
9. Propose a snapshot/idempotency policy for batch processing.
10. Distinguish “cursor stability under pre-boundary inserts” from “snapshot consistency.”

---

## 55. Production Design Checklist

| Question | What to Finalize |
|---|---|
| Is each list item a root, tuple, or group? | Each item must have well-defined sort keys |
| Is `ORDER BY` complete? | Total order with a unique tie-breaker |
| Are all sort keys comparable in JPQL? | Check type, nullability, collation, UUIDs |
| Can any sort key be `NULL`? | Explicit NULL placement and branches |
| Do seek operators match each ASC/DESC direction? | ASC uses `>`, DESC uses `<` moving forward |
| Does the cursor include every sort key? | Never timestamp-only when ties can happen |
| Is the cursor taken from the last content item? | Never from the extra peek row |
| Is `pageSize` bounded? | Reject zero, negative, or oversized limits |
| Do you query `size + 1` to compute `hasNext`? | Avoid unnecessary full-table `COUNT` |
| Are filters optional? | Use query variants or Criteria predicates properly |
| Do tenant/permission filters come from trusted context? | Never trust raw tokens or client parameters |
| Does the cursor bind version/filter/sort? | Prevent cross-list cursor reuse |
| Does the token have integrity or encryption if needed? | Plain Base64 is insufficient |
| Is timestamp precision preserved? | Prevent skipped or duplicated rows |
| Are sort keys immutable? | Analyze effects of updates/reordering |
| Could a to-many JOIN multiply roots? | Use `EXISTS` or paginate root keys first |
| Is a collection fetched alongside a limit? | Never do so directly |
| Does fetching IDs with `IN` need reordering? | Always establish explicit ordering |
| Is a snapshot required? | Isolation, high-water mark, or snapshot job |
| Is backward paging required? | Reverse comparisons and reverse sort order |
| Is jumping to arbitrary page N required? | Offset may fit better |
| Is there a matching composite index? | Check `EXPLAIN` and execution plan |
| Were SQL rows and latency measured? | Do not optimize purely by annotations |
| Were ties, nulls, and concurrent writes tested? | Cover full edge cases |
| Are cursor expiration and old versions handled? | Clear API evolution path |

---

## 56. Common Misconceptions

### 56.1. “Keyset Only Needs WHERE id < lastId”

True only when primary sorting is `id DESC` (or an ID carrying equivalent ordering). When primary sorting is `createdAt DESC`, you must use `(createdAt, id)` with a two-branch predicate.

### 56.2. “Timestamps Are Unique Enough Without an ID”

Timestamps can collide. Without a tie-breaker, timestamp-only cursors can skip or duplicate records sharing a timestamp.

### 56.3. “Both ASC and DESC Use Less-Than”

False. Advancing past a cursor uses `>` for `ASC` and `<` for `DESC`. With mixed directions, each key uses its own comparison direction.

### 56.4. “Use `<=` So Nothing Gets Skipped”

Using `<=` usually repeats the last already-returned item. You need strict inequality on the complete lexicographical key.

### 56.5. “With a Cursor You Don't Need ORDER BY”

False. A cursor only has meaning **within a deterministic ordering**. Omitting `ORDER BY` lets the SQL plan return arbitrary row orders.

### 56.6. “pageSize + 1 Is Just an Extra Row You Can Ignore”

The peek row is essential for computing `hasNext`; however, it **must never be used for `nextCursor`**, because it was not returned to the client.

### 56.7. “Keyset Automatically Prevents N+1”

No. Fetch plans and JPA associations are independent concerns. You still need DTO projections, to-one fetch joins, batching, or two-step child loading.

### 56.8. “Keyset Automatically Fixes Collection JOIN FETCH Pagination”

No. Fetching collections while limiting SQL JOIN rows still risks in-memory pagination or truncated collections. Paginate roots first.

### 56.9. “A Base64 JSON Cursor Is Safe Enough”

No. Base64 provides neither tamper protection nor secrecy. Apply validation, authorization checks, and integrity/confidentiality controls as needed.

### 56.10. “A Cursor for Status PAID Works for NEW Too”

No. A cursor marks a position within a specifically filtered and sorted result set. Changing filters invalidates that position.

### 56.11. “LocalDateTime.now() Works Just as Well as createdAt for Cursors”

No. A cursor must record the actual sort-key values of the last returned row.

### 56.12. “Keyset Guarantees Zero Duplicates Even When Data Mutates”

No. If sort keys are updated, records can cross cursor boundaries. Exactly-once traversal requires a snapshot or idempotent processing.

### 56.13. “Keyset Supports Jumping Straight to Page 1,000 Effortlessly”

Not naturally. Cursors require boundary keys; offset pagination is better suited for direct numeric page navigation when workload permits.

### 56.14. “Criteria API Is Faster Than JPQL Because It Is Java”

No. The provider compiles both into SQL; performance depends on query plans, indexes, and data.

### 56.15. “Testing 100 Orders with Distinct Timestamps Is Enough”

No. You must test **tied sort keys, nulls, and mixed directions** to uncover algorithmic bugs.

---

## 57. Review Questions

1. How does keyset pagination differ from offset pagination in locating the next page?
2. For `ORDER BY id DESC`, what is the seek condition for the next page?
3. For `ORDER BY id ASC`, which comparison operator is right?
4. Why shouldn't you use `<=` to move forward?
5. Why is `createdAt` alone rarely sufficient as a cursor?
6. What role does a unique tie-breaker play?
7. For `createdAt DESC, id DESC`, what is the two-branch seek predicate?
8. Why can omitting parentheses around `OR` break tenant/status filters?
9. What values must a cursor hold when `ORDER BY` has three keys?
10. How do you construct a general lexicographical seek predicate?
11. For `priority ASC, createdAt DESC, id ASC`, which operators go into each branch?
12. Why aren't tuple comparisons portable by default in JPQL?
13. Why split the first-page query from the after-cursor query?
14. Is `setFirstResult()` needed in a keyset query?
15. How does querying `pageSize + 1` rows determine `hasNext`?
16. Which record supplies the cursor when an extra peek row is read?
17. If exactly `pageSize` rows are fetched, how do you set `hasNext`?
18. Which Criteria API methods represent comparisons, `AND`, and `OR`?
19. Why doesn't Criteria prevent bugs automatically if `orderBy` diverges from `seek`?
20. When is Criteria `cb.construct` useful?
21. Why can a query joining `lines` distort `hasNext`?
22. How does `EXISTS` keep each Order in a single logical slot?
23. In two-step keyset loading, why doesn't the fetch query take pagination limits?
24. Why doesn't `IN :ids` guarantee order?
25. Why fetch only content IDs and exclude the extra peek row?
26. How does keyset reduce offset drift when new records are inserted at the top?
27. Under what conditions can keyset still duplicate or skip items due to mutable sort keys?
28. Is a high-water timestamp equivalent to a database snapshot?
29. How can database `NULL` placement rules affect keyset pagination?
30. How do you write seek predicates for cursors in a `NULLS LAST` group?
31. Why do `LocalDateTime` and timestamp precision impact cursor correctness?
32. When sorting by `LOWER(name)`, must seeking also use `LOWER(name)`?
33. Why does database collation matter when comparing strings?
34. Is a Base64-encoded cursor automatically tamper-proof?
35. What filter/sort metadata should a cursor be bound to?
36. Why must `tenantId` never be trusted blindly from a cursor?
37. How might Spring Data `Pageable` and scrolling APIs vary across versions?
38. Does keyset pagination always require a total `COUNT`?
39. When a count is needed, how do full-set count and remaining count differ?
40. What does a composite index on `(tenant, status, createdAt, id)` help optimize?
41. Why should `EXPLAIN` be checked on the target database?
42. When is keyset pagination not worth the extra complexity over offset?
43. If sorting by `MIN(line.sku)`, what must the cursor contain?
44. Why are aggregate sort keys prone to shifting?
45. How does a backward page query differ from a forward query in predicate and `ORDER BY`?
46. Why not just flip the comparison signs without reversing `ORDER BY` for the previous page?
47. How do you verify on a static dataset that zero items are skipped or duplicated?
48. Which metrics should you track when comparing offset vs keyset?
49. Why aren't random UUIDs automatically portable sortable cursor keys?
50. For auditing workflows requiring exact once-over traversal, what mechanisms are needed beyond keyset?

---

## 58. Quick Reference Table

| Goal | JPQL / Criteria |
|---|---|
| Advance on ascending ID | `WHERE id > :lastId ORDER BY id ASC` |
| Advance on descending ID | `WHERE id < :lastId ORDER BY id DESC` |
| After `(time, id)` DESC/DESC | `time < :t OR (time = :t AND id < :id)` |
| After `(time, id)` ASC/ASC | `time > :t OR (time = :t AND id > :id)` |
| Mixed ASC/DESC | Lexicographical OR branches, each key matching its direction |
| Criteria descending check | `cb.lessThan(path, cursorValue)` |
| Criteria ascending check | `cb.greaterThan(path, cursorValue)` |
| Criteria equality check | `cb.equal(path, cursorValue)` |
| Assemble seek predicate | `cb.or(..., cb.and(...))` |
| Compute `hasNext` without `COUNT` | `setMaxResults(pageSize + 1)` |
| Build right cursor | Keys from last returned item |
| Ensure stable ordering | Sort keys + unique ID |
| Filter by child without root multiplication | `WHERE EXISTS (subquery)` |
| Need nested child collection | Paginate IDs first, then fetch children by IDs |
| Avoid N+1 on lists | DTO projection or explicit fetch plan |
| Nullable cursor key | Explicit NULL ordering and dedicated predicate branches |
| Cursor HTTP API | Encode + validate + bind filters/sort/tenant |
| Previous page query | Reverse seek comparisons, reverse `ORDER BY`, reverse content |
| Arbitrary page N navigation | Consider offset pagination |
| Mutable datasets | Snapshot/consistency/idempotency policies |
| Speed optimization | Index aligned with filter/sort + `EXPLAIN` |

### Summary Flow Diagram

```text
                  FIRST PAGE REQUEST
                         |
                         v
                 FILTER + ORDER BY
                   (createdAt DESC,
                    id DESC)
                         |
                         v
                 setMaxResults(N+1)
                         |
                         v
                 N items + extra?
                         |
              +----------+----------+
              |                     |
         hasNext=false         hasNext=true
              |                     |
       nextCursor=null      Cursor from Nth item
                                    |
                                    v
                         NEXT PAGE REQUEST
                                    |
                                    v
                         VALIDATE CURSOR
                         + tenant/filters/sort
                                    |
                                    v
                         SEEK PREDICATE:
                         time < :lastTime
                         OR (time=:lastTime
                             AND id < :lastId)
                                    |
                                    v
                         SAME ORDER BY
                                    |
                                    v
                          N ITEMS + EXTRA
                                    |
                                    v
                              REPEAT
```

**Final principle:** Designing keyset pagination with JPQL or Criteria does not begin by picking an API named “cursor”; it starts from a **completely deterministic data ordering**. Sort by stable, unique keys, store sufficient values in the cursor, express the **“after” lexicographical condition** with direction-matched `OR`/`AND` branches, and fetch `pageSize + 1` rows to detect further pages without necessarily running `COUNT`. On complex data, keep filters, authorization, and sorting consistent, handle `NULL`/collation/precision properly, avoid paginating over rows multiplied by collection JOINs, and verify on a real database. Keyset advances efficiently and avoids certain offset-drift bugs, yet it **does not replace transaction isolation, snapshots, or policies for concurrently mutated records**.
