# `TupleTransformer` and `ResultListTransformer` Within Supported Hibernate APIs

In the **Results and Pagination** chapter, an important question is not only "what data does the query fetch?" but also "what Java structure are the SQL results converted into?". Hibernate can return entities, scalars, `Object[]`, `Tuple`, DTOs, or application-constructed structures. For some complex queries, flat SQL results do not directly match the DTO required by the application layer.

Hibernate provides two notable result-transformation hooks in its query API:

- **`TupleTransformer<R>`**: transforms **each individual tuple/result row** into a Java object `R`.
- **`ResultListTransformer<R>`**: receives the **list of result elements** and can process the list as a whole—such as deduplicating elements or merging flat row DTOs sharing the same key.

Both are **Hibernate-specific APIs**, not part of the standard `jakarta.persistence.TypedQuery` contract. Behavior and setter signatures may vary across Hibernate release series; therefore, the examples here follow the **Hibernate ORM 6.x** API style and should be verified against the Javadoc of your application's exact version before going to production.

Key distinction:

> `TupleTransformer` decides **what each row becomes**; `ResultListTransformer` decides **how the list of those elements is processed**. Neither makes SQL shorter on its own, neither limits the data the database must return, and neither replaces SQL-level pagination.

This lesson covers the API contract, DTO mapping, aliases, deduplication, assembling one-to-many relationships, safe pagination, count queries, native SQL, Hibernate version compatibility, and testing.

## 1. Flat SQL Results vs. Desired Java Results

Suppose an order listing screen only needs:

```text
Order ID | Order code | Total | Customer name
----------------------------------------------
101      | ORD-101    | 250   | An
102      | ORD-102    | 500   | Bình
```

An HQL query returns four columns:

```hql
select o.id, o.orderCode, o.totalAmount, c.fullName
from PurchaseOrder o
join o.customer c
order by o.id
```

Without a projection or transformer, a common result shape has elements per row such as:

```java
Object[] tuple = {101L, "ORD-101", new BigDecimal("250"), "An"};
```

Whereas the desired Java interface is:

```java
public record OrderRow(
    Long orderId,
    String orderCode,
    BigDecimal totalAmount,
    String customerName
) {}
```

Converting `Object[]` to `OrderRow` can be done manually in a loop, via an HQL constructor projection, or using `TupleTransformer`. Which option to pick depends on transformation complexity and API capabilities.

### 1.1. Two Transformation Stages

```mermaid
flowchart LR
    A["HQL / JPQL / Native query"] --> B["SQL + JDBC ResultSet"]
    B --> C["Single row: Object[] + aliases[]"]
    C --> D["TupleTransformer<R>"]
    D --> E["R1, R2, R3, ..."]
    E --> F["ResultListTransformer<R>"]
    F --> G["Final List<R>"]
```

For example:

- `TupleTransformer`: `(id, code, amount, name) -> new OrderRow(...)`.
- `ResultListTransformer`: removes `OrderRow` entries with duplicate keys or merges objects carrying partial data for the same order.

Do not infer from this pipeline that `ResultListTransformer` automatically groups data by key. **Your transformer code itself must define the grouping rules, order preservation, and duplicate-row handling.**

## 2. Data Model Used in This Lesson

Suppose there are three entities:

```java
@Entity
@Table(name = "customer")
public class Customer {

    @Id
    private Long id;

    @Column(nullable = false)
    private String fullName;

    protected Customer() {}

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
}
```

```java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    private Long id;

    @Column(nullable = false)
    private String orderCode;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal totalAmount;

    @Column(nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}
}
```

```java
@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private Integer quantity;

    protected OrderLine() {}
}
```

Each class is placed in its own file with the corresponding `jakarta.persistence.*`, `java.util.*`, `java.math.BigDecimal`, and `java.time.Instant` imports. The illustrative code assumes entities are mapped and backed by appropriate fixtures and transaction/persistence context boundaries.

Relational model:

```mermaid
erDiagram
    CUSTOMER ||--o{ PURCHASE_ORDER : places
    PURCHASE_ORDER ||--o{ ORDER_LINE : contains
    CUSTOMER {
        BIGINT id PK
        STRING full_name
    }
    PURCHASE_ORDER {
        BIGINT id PK
        BIGINT customer_id FK
        STRING order_code
        DECIMAL total_amount
        TIMESTAMP created_at
    }
    ORDER_LINE {
        BIGINT id PK
        BIGINT order_id FK
        STRING sku
        INTEGER quantity
    }
```

## 3. Distinguishing Standard JPA APIs from Hibernate Extensions

Jakarta Persistence provides:

```java
jakarta.persistence.EntityManager
jakarta.persistence.Query
jakarta.persistence.TypedQuery<T>
jakarta.persistence.Tuple
jakarta.persistence.criteria.CriteriaBuilder
```

These APIs **do not require** a provider to implement `setTupleTransformer` or `setResultListTransformer`.

Hibernate adds types in its own packages:

```java
org.hibernate.Session
org.hibernate.query.Query
org.hibernate.query.TupleTransformer
org.hibernate.query.ResultListTransformer
```

In Hibernate 6.x, the core contracts can be conceptually expressed as:

```java
@FunctionalInterface
public interface TupleTransformer<T> {
    T transformTuple(Object[] tuple, String[] aliases);
}
```

and:

```java
@FunctionalInterface
public interface ResultListTransformer<T> {
    List<T> transformList(List<T> resultList);
}
```

These are the conceptual signatures of the functional interfaces. Before calling the setters, verify the **method signatures and generic return types on the exact `org.hibernate.query.Query` in your running Hibernate ORM version**.

### 3.1. What Does "Within Supported API Scope" Mean?

"Within supported API scope" has several layers:

1. **Version:** are the setters and types available in the Hibernate version running?
2. **Query implementation:** can the query be obtained as `org.hibernate.query.Query` or the corresponding `NativeQuery` type?
3. **Result shape:** does the tuple have the columns and aliases expected by the transformer?
4. **Execution method:** what are the semantics of `getResultList()`, `getSingleResult()`, stream/scroll, or combining with pagination?
5. **Framework:** does a Spring Data/JPA repository let you access the Hibernate query to configure transformers?

Code using `Session.createQuery(...)` may be valid, yet cannot be pasted directly onto a JPA `TypedQuery` without going through an appropriate provider API.

## 4. `TupleTransformer`: Transforming Each Tuple into a DTO

Example using Hibernate `Session`:

```java
import org.hibernate.Session;
import java.math.BigDecimal;
import java.util.List;

public record OrderRow(
    Long orderId,
    String orderCode,
    BigDecimal totalAmount,
    String customerName
) {}

Session session = entityManager.unwrap(Session.class);

List<OrderRow> rows = session.createQuery(
    """
    select o.id, o.orderCode, o.totalAmount, c.fullName
    from PurchaseOrder o
    join o.customer c
    order by o.id
    """,
    Object[].class
)
.setTupleTransformer((tuple, aliases) ->
    new OrderRow(
        (Long) tuple[0],
        (String) tuple[1],
        (BigDecimal) tuple[2],
        (String) tuple[3]
    )
)
.getResultList();
```

For each row returned by the query, the transformer creates an `OrderRow`. The result is a `List<OrderRow>`, eliminating the need to loop over `List<Object[]>` in caller code.

### 4.1. Interpreting Tuple Positions

With the `SELECT` list above:

| Position | HQL expression | Expected Java type |
|---:|---|---|
| `tuple[0]` | `o.id` | `Long` |
| `tuple[1]` | `o.orderCode` | `String` |
| `tuple[2]` | `o.totalAmount` | `BigDecimal` |
| `tuple[3]` | `c.fullName` | `String` |

If an expression is inserted into the middle of the `SELECT` list without updating the transformer, code can assign the wrong field or throw `ClassCastException`.

Therefore, positional tuple mapping makes sense for tightly controlled queries backed by integration tests. With many columns, alias-based mapping or constructor projections can be easier to maintain.

### 4.2. A Transformer Is Not a Hibernate Entity Mapper

`OrderRow` here is a DTO/record. It does not automatically become a managed entity, and Hibernate does not dirty-check it.

```java
OrderRow row = rows.get(0);
// No automatic dirty checking or persistence on row.
```

If a DTO needs to be edited and saved to the database, the service must load or reference the appropriate entity, run business validation, and apply changes within a transaction. Never use transformers as a substitute for the entity lifecycle.

## 5. Aliases in `TupleTransformer`

`transformTuple(Object[] tuple, String[] aliases)` lets you read the names of selected elements.

HQL with explicit aliases:

```hql
select
    o.id as orderId,
    o.orderCode as code,
    o.totalAmount as amount,
    c.fullName as customerName
from PurchaseOrder o
join o.customer c
```

In this case, `aliases` can contain values such as:

```text
["orderId", "code", "amount", "customerName"]
```

Use explicit aliases when mapping by name. Do not assume an expression without `as` will always produce the alias you expect.

### 5.1. Helper Mapping Aliases to Values

```java
import java.util.HashMap;
import java.util.Map;

static Map<String, Object> aliasValues(
        Object[] tuple,
        String[] aliases) {

    Map<String, Object> values = new HashMap<>();

    if (aliases == null || aliases.length != tuple.length) {
        throw new IllegalArgumentException(
            "Tuple and alias metadata do not match"
        );
    }

    for (int i = 0; i < tuple.length; i++) {
        String alias = aliases[i];

        if (alias == null || alias.isBlank()) {
            throw new IllegalArgumentException(
                "Missing alias for column position " + i
            );
        }

        if (values.containsKey(alias)) {
            throw new IllegalArgumentException(
                "Duplicate result alias: " + alias
            );
        }

        values.put(alias, tuple[i]);
    }

    return values;
}
```

This intentionally **fails early** on missing or duplicate aliases. It fits when the application mandates explicit aliases for all selections.

`HashMap` permits `null` values, unlike some immutable map factories that disallow `null`. However, alias names from native SQL may be normalized in uppercase/lowercase by the database or driver; do not assume every provider preserves case identically to HQL.

### 5.2. Using the Helper Inside the Transformer

```java
List<OrderRow> rows = session.createQuery(
    """
    select o.id as orderId,
           o.orderCode as code,
           o.totalAmount as amount,
           c.fullName as customerName
    from PurchaseOrder o
    join o.customer c
    """,
    Object[].class
)
.setTupleTransformer((tuple, aliases) -> {
    Map<String, Object> values = aliasValues(tuple, aliases);

    return new OrderRow(
        (Long) values.get("orderId"),
        (String) values.get("code"),
        (BigDecimal) values.get("amount"),
        (String) values.get("customerName")
    );
})
.getResultList();
```

Advantage: `SELECT` column ordering can change while mapping remains alias-driven. Trade-off: aliases are still strings, prone to typos, collisions, or drift when queries are edited.

## 6. Positional Mapping vs. Alias Mapping: Which to Choose?

| Criterion | Based on `tuple[index]` | Based on `aliases` |
|---|---|---|
| Code | Concise, direct | Longer, needs a helper |
| Dependent on `SELECT` order | Yes | Less so |
| Dependent on alias names | No | Yes |
| Unaliased fields | Unaffected | Requires fallback or error |
| Native SQL/Dialect alias case | Less dependent | Requires checking JDBC metadata |
| Tests | Verify order and types | Verify aliases, types, and duplicates |
| Best suited for | Short, stable queries | Wide projections with alias conventions |

Neither is universally superior. If a query only needs three columns, an HQL constructor projection is often simpler than both.

## 7. `TupleTransformer` with JPA `EntityManager`

`EntityManager.createQuery(...)` returns a JPA `TypedQuery`, which lacks `setTupleTransformer` in the standard interface.

If working through the JPA API, you can unwrap the query to the corresponding Hibernate type:

```java
import jakarta.persistence.TypedQuery;
import org.hibernate.query.Query;
import org.hibernate.query.TupleTransformer;

TypedQuery<Object[]> jpaQuery =
    entityManager.createQuery(
        """
        select o.id, o.orderCode, o.totalAmount
        from PurchaseOrder o
        """,
        Object[].class
    );

Query<Object[]> hibernateQuery =
    jpaQuery.unwrap(Query.class);

List<OrderRow> rows = hibernateQuery
    .setTupleTransformer((tuple, aliases) ->
        new OrderRow(
            (Long) tuple[0],
            (String) tuple[1],
            (BigDecimal) tuple[2],
            null
        )
    )
    .getResultList();
```

This snippet follows the Hibernate 6.x style; exact generic inference or overloads may require adjustment for your project's release series. More importantly, unwrapping **ties the code to Hibernate**, so you cannot expect arbitrary JPA providers to support the same call.

### 7.1. Another Option: Unwrapping `Session`

```java
Session session = entityManager.unwrap(Session.class);
```

Then use `session.createQuery(...)` if the application architecture allows a Hibernate dependency. Avoid opening a separate `Session` outside the current unit of work just to call a transformer. `unwrap(Session.class)` typically accesses the `Session` bound to the current `EntityManager`.

### 7.2. Questions to Verify per Version

- Does `setTupleTransformer` exist on `org.hibernate.query.Query`/`SelectionQuery` in that version?
- What generic type does the setter return on the query?
- Does `createQuery(hql, Object[].class)` match the result shape?
- Do native queries require `NativeQuery` or dedicated result mappings?
- Does a repository framework execute the query eagerly before extensions are configured?

Read the Javadoc for your exact Hibernate version before applying it. Do not change the import to `jakarta.persistence.Query` and assume the two interfaces are identical.

## 8. `ResultListTransformer`: Processing the List After Elements Are Built

While a tuple transformer operates on **each row**, a list transformer receives the entire list:

```java
@FunctionalInterface
public interface ResultListTransformer<T> {
    List<T> transformList(List<T> resultList);
}
```

Applications can use it to:

- Deduplicate DTOs by key.
- Keep the first record per business key.
- Merge multiple "one-row" DTOs into a single DTO containing a collection.
- Re-sort results after a transformation per an explicit contract.
- Normalize lists when SQL does not directly express the desired shape.

However, **keeping the same generic type `T` is important**. A list transformer normally accepts `List<T>` and returns `List<T>`; do not treat it as an arbitrary `List<A> -> List<B>` conversion. If you need to convert tuples into DTOs, apply `TupleTransformer<DTO>` first.

### 8.1. Example: Deduplicating by Order ID

```java
List<OrderRow> uniqueOrders = session.createQuery(
    """
    select o.id, o.orderCode, o.totalAmount, c.fullName
    from PurchaseOrder o
    join o.customer c
    join o.lines l
    order by o.id
    """,
    Object[].class
)
.setTupleTransformer((tuple, aliases) ->
    new OrderRow(
        (Long) tuple[0],
        (String) tuple[1],
        (BigDecimal) tuple[2],
        (String) tuple[3]
    )
)
.setResultListTransformer(list -> {
    Map<Long, OrderRow> byOrderId =
        new LinkedHashMap<>();

    for (OrderRow row : list) {
        byOrderId.putIfAbsent(row.orderId(), row);
    }

    return new ArrayList<>(byOrderId.values());
})
.getResultList();
```

`LinkedHashMap` preserves the order in which keys are first encountered. Only one `OrderRow` is returned per order ID. Joining `o.lines` in the query can produce multiple SQL rows for the same order.

**Note:** the example uses an inner join on `lines`, so orders **without lines** are filtered out in SQL. A transformer cannot recover roots already excluded by a `JOIN`. If the business needs orders without lines, use `left join` or a different query.

### 8.2. Choosing the Right Deduplication Key

Do not blindly rely on `OrderRow.equals` when the goal is one entry per order. An order might be selected alongside varying secondary columns across rows. The right key is usually the root identifier or a well-defined business key.

If keys can be null, define explicit semantics rather than collapsing all ID-less roots into one entry.

## 9. Combining Both Transformers: Building a One-to-Many DTO

This scenario clearly highlights the difference between the two APIs.

The SQL join returns a flat shape:

```text
order_id | order_code | line_id | sku   | quantity
---------------------------------------------------
101      | ORD-101    | 1       | A-001 | 2
101      | ORD-101    | 2       | B-002 | 1
102      | ORD-102    | 3       | C-003 | 5
103      | ORD-103    | NULL    | NULL  | NULL
```

The application wants:

```text
OrderWithLines(101, "ORD-101", [Line(1,...), Line(2,...)])
OrderWithLines(102, "ORD-102", [Line(3,...)])
OrderWithLines(103, "ORD-103", [])
```

DTO definitions:

```java
public record LineView(
    Long lineId,
    String sku,
    Integer quantity
) {}

public record OrderWithLines(
    Long orderId,
    String orderCode,
    List<LineView> lines
) {}
```

`OrderWithLines` is a record, but `lines` in this example is a mutable `ArrayList` while merging rows. Treat the intermediate result as an **internal builder DTO**, not a strictly immutable value object; when returning from an API, you can wrap a snapshot via `List.copyOf(...)` if needed.

### 9.1. Tuple Transformer Creates One Temporary DTO per SQL Row

```java
List<OrderWithLines> grouped = session.createQuery(
    """
    select o.id, o.orderCode,
           l.id, l.sku, l.quantity
    from PurchaseOrder o
    left join o.lines l
    order by o.id, l.id
    """,
    Object[].class
)
.setTupleTransformer((tuple, aliases) -> {
    Long orderId = (Long) tuple[0];
    String orderCode = (String) tuple[1];

    OrderWithLines row =
        new OrderWithLines(
            orderId,
            orderCode,
            new ArrayList<>()
        );

    // LEFT JOIN: when no child exists -> line columns are NULL.
    if (tuple[2] != null) {
        row.lines().add(new LineView(
            (Long) tuple[2],
            (String) tuple[3],
            (Integer) tuple[4]
        ));
    }

    return row;
})
.setResultListTransformer(list -> {
    Map<Long, OrderWithLines> byId =
        new LinkedHashMap<>();

    for (OrderWithLines current : list) {
        OrderWithLines existing = byId.get(current.orderId());

        if (existing == null) {
            byId.put(current.orderId(), current);
        } else {
            existing.lines().addAll(current.lines());
        }
    }

    return new ArrayList<>(byId.values());
})
.getResultList();
```

Here:

1. Each SQL row creates a temporary `OrderWithLines` with 0 or 1 line.
2. The list transformer iterates over all temporary DTOs.
3. Rows sharing the same `orderId` are merged into one object.
4. `LinkedHashMap` preserves the order in which orders first appear.
5. An order with no lines still gets a DTO with an empty list thanks to `LEFT JOIN` and the `lineId != null` check.

### 9.2. Why Not Create a `LineView` for NULL Tuples?

With a `LEFT JOIN`, an order without lines still produces an SQL row whose child columns are all `NULL`. Always calling `new LineView(null, null, null)` would insert a nonexistent "phantom line" into the DTO.

Always check the **child's ID** to determine whether a real child exists—never check just `sku`, because other fields might be nullable in the domain.

### 9.3. Why Use `LinkedHashMap` Instead of `HashMap`?

`HashMap` makes no guarantee about iteration order. When an API returns a list sorted by `order by`, `LinkedHashMap` preserves root ordering by first appearance in the results.

Still, **output order must be defined directly in SQL/HQL**. Never rely on a database's default ordering without `ORDER BY`.

## 10. Limitation of Merging: One Root with Multiple To-Many Branches

Suppose a query joins simultaneously:

```text
PurchaseOrder
  ├── lines        (4)
  └── discounts    (3)
```

The join can produce `4 × 3 = 12` rows for one order. If the list transformer simply calls `addAll(lines)` on every row, each line could be added three times.

This is **join multiplication**, not a bug in Hibernate transformers.

### 10.1. Deduplicate Children by Key

You can use a `LinkedHashMap<Long, LineView>` or `LinkedHashSet<Long>` inside an accumulator to retain children keyed by `lineId`.

Conceptual example:

```java
Map<Long, LinkedHashMap<Long, LineView>> linesByOrder =
    new LinkedHashMap<>();

for (FlatRow row : rows) {
    linesByOrder.computeIfAbsent(
        row.orderId(),
        ignored -> new LinkedHashMap<>()
    );

    if (row.lineId() != null) {
        linesByOrder.get(row.orderId()).putIfAbsent(
            row.lineId(),
            new LineView(row.lineId(), row.sku(), row.quantity())
        );
    }
}
```

`FlatRow` here is an illustrative intermediate DTO if the application chooses to process outside a transformer. If you still use `ResultListTransformer<OrderWithLines>`, make sure the accumulator matches that type consistently. Do not mix query result types without checking the generic contract.

### 10.2. Splitting Queries May Be More Efficient

If SQL returns many repeated rows from joining multiple collections, issuing separate queries by root ID can be more efficient:

1. Query the list of root IDs.
2. Query `lines` for those root IDs.
3. Query `discounts` for those root IDs.
4. Assemble in Java by ID.

Statement count increases, yet total row count and transferred bytes can drop sharply. **One SQL statement does not mean a fast query**, and a list transformer does not erase the cost of rows already returned by the database and JDBC.

## 11. `ResultListTransformer` Is Not an SQL Transformation

Consider:

```java
.setResultListTransformer(list -> ...)
```

This lambda runs **after** result elements have been processed to construct the list per the API contract. It is not passed to the SQL optimizer and cannot make the database:

- Skip unnecessary rows just because Java will deduplicate them.
- Limit the number of children per parent.
- Compute `COUNT(DISTINCT ...)`.
- Return page two by root immediately after grouping.
- Stop joining tables that multiply rows.

Those requirements must be solved through query design, SQL/Dialect features, pagination, projections, subqueries, or multi-step data-fetching plans.

### 11.1. Processing Layers to Distinguish

| Layer | Example operation | Where cost occurs |
|---|---|---|
| SQL | `JOIN`, `WHERE`, `ORDER BY`, `LIMIT` | Database |
| JDBC | Receiving rows, reading columns, network transfer | Driver / application |
| Tuple transform | `Object[] -> OrderRow` | Java, per row |
| List transform | Deduplicating/grouping `List<OrderRow>` | Java, across the list |
| Serialization | `OrderRow -> JSON` | API / server |

Optimizing at the wrong layer can keep SQL statement counts low while blowing up Java heap, CPU, or network bandwidth.

## 12. Pagination Is the Most Critical Limitation with List Transformers

This is the easiest place to introduce correctness bugs.

Suppose an order-line SQL join produces:

```text
Order 101 -> 10 rows (10 lines)
Order 102 -> 1 row
Order 103 -> 1 row
Order 104 -> 5 rows
```

The application executes:

```java
session.createQuery(hql, Object[].class)
       .setTupleTransformer(...)
       .setResultListTransformer(...)
       .setFirstResult(0)
       .setMaxResults(10)
       .getResultList();
```

If the limit applies to **10 flat rows**, those 10 rows may all belong to Order 101. After grouping, the final list has only one parent, even though the request asked for "10 orders".

Worse yet, if an offset slices between lines of the same order, the DTO can end up **missing children**. The transformer cannot reconstruct SQL rows that were never fetched.

### 12.1. Why Not "Transform First, Then Limit"?

With SQL/JDBC pagination, the database and Hibernate normally select a subset of rows before the list transformer groups them. Never design an API assuming Hibernate will load the entire database, group all parents, and then paginate roots accurately afterward.

Certain entity fetch-plan queries have version-specific collection pagination handling, but **do not apply that assumption to DTO transformers over flat results**.

### 12.2. Risk Summary Table

| Pre-transformation SQL result | `setMaxResults(10)` | Order DTO count after grouping |
|---|---|---|
| 10 rows, one order per row | 10 rows | 10 |
| 10 rows of the same order | 10 rows | 1 |
| 5 rows of order A + 5 rows of order B | 10 rows | 2 |
| First 5 rows of an order with 20 lines | 5 rows | 1 DTO **missing lines** |

Paginating by **root entity**, rather than post-join rows, must be designed explicitly.

## 13. Safe Two-Phase Pagination

When an API needs **N orders per page** along with their lines, a clean approach is:

1. Select a page of **order IDs** in the database (without joining collections).
2. Fetch orders and lines for that page's **set of IDs**.
3. Merge rows by `orderId`.
4. Order the DTOs according to the page's ID list.
5. Compute total orders with a separate count query if the API requires it.

### 13.1. Phase One: Query the Page of IDs

```java
List<Long> pageIds = session.createQuery(
    """
    select o.id
    from PurchaseOrder o
    where o.totalAmount >= :minAmount
    order by o.createdAt desc, o.id desc
    """,
    Long.class
)
.setParameter("minAmount", minAmount)
.setFirstResult(pageIndex * pageSize)
.setMaxResults(pageSize)
.getResultList();
```

Remember to validate `pageIndex >= 0`, keep `pageSize` within allowed limits, and guard against integer overflow when computing the offset. For brevity, this snippet assumes validated inputs.

### 13.2. Phase Two: Fetch Rows Belonging to That Page

```java
if (pageIds.isEmpty()) {
    return List.of();
}

List<OrderWithLines> orders = session.createQuery(
    """
    select o.id, o.orderCode,
           l.id, l.sku, l.quantity
    from PurchaseOrder o
    left join o.lines l
    where o.id in :ids
    order by o.id, l.id
    """,
    Object[].class
)
.setParameter("ids", pageIds)
.setTupleTransformer((tuple, aliases) -> {
    OrderWithLines row = new OrderWithLines(
        (Long) tuple[0],
        (String) tuple[1],
        new ArrayList<>()
    );

    if (tuple[2] != null) {
        row.lines().add(new LineView(
            (Long) tuple[2],
            (String) tuple[3],
            (Integer) tuple[4]
        ));
    }

    return row;
})
.setResultListTransformer(list -> {
    Map<Long, OrderWithLines> merged =
        new LinkedHashMap<>();

    for (OrderWithLines row : list) {
        OrderWithLines current = merged.get(row.orderId());

        if (current == null) {
            merged.put(row.orderId(), row);
        } else {
            current.lines().addAll(row.lines());
        }
    }

    return new ArrayList<>(merged.values());
})
.getResultList();
```

### 13.3. Returning DTOs in the Order of the ID Page

`IN :ids` **does not guarantee** the database returns rows in the exact order of `pageIds`. Here, for example, the second query orders by ID whereas the initial page ordered by timestamp.

You can reorder them:

```java
Map<Long, Integer> rank = new HashMap<>();

for (int i = 0; i < pageIds.size(); i++) {
    rank.put(pageIds.get(i), i);
}

orders.sort(
    Comparator.comparingInt(
        row -> rank.get(row.orderId())
    )
);
```

This assumes every order in `orders` has an ID present in `pageIds`. Under concurrent data mutations between the two queries, an order might disappear; the API should have an appropriate transaction isolation/consistency policy.

### 13.4. A Note on Consistency Between the Two Phases

Under `READ_COMMITTED` isolation, another transaction can modify or delete orders or lines between the two queries. Phase two may observe a newer snapshot than phase one.

If the business requires a consistent snapshot, choose an appropriate transaction isolation level or protocol. Do not assume two phases automatically share a single snapshot across all DBMSs.

## 14. Count Queries Must Be Independent of Transformers

A paginated API often returns:

```json
{
  "page": 0,
  "size": 10,
  "totalElements": 128,
  "items": []
}
```

`totalElements` is normally the **total number of matching root orders**, not:

- The SQL row count after joins.
- The `Object[]` count before the list transformer.
- The remaining DTO count after `setMaxResults`.
- The number of lines in an order.

Separate count query:

```java
Long total = session.createQuery(
    """
    select count(o)
    from PurchaseOrder o
    where o.totalAmount >= :minAmount
    """,
    Long.class
)
.setParameter("minAmount", minAmount)
.getSingleResult();
```

If the count query joins a collection to filter by children, you may need `count(distinct o.id)` or `exists` to avoid inflating the count.

### 14.1. Example: Counting Roots with a Child Condition

```hql
select count(distinct o.id)
from PurchaseOrder o
join o.lines l
where l.sku = :sku
```

Or expressed using `exists`:

```hql
select count(o)
from PurchaseOrder o
where exists (
    select 1
    from OrderLine l
    where l.order = o
      and l.sku = :sku
)
```

These two forms can yield different execution plans; verify against your actual DBMS. **A list transformer never replaces a count query**, because the count must span the entire filtered dataset, not just the current page.

## 15. Distinguishing SQL `DISTINCT`, Hibernate Deduplication, and List Transformers

These operations all touch duplicates, yet they are not synonymous.

**SQL/HQL `DISTINCT`**:

```hql
select distinct o.id, o.orderCode
from PurchaseOrder o
join o.lines l
```

Eliminates duplicate rows based on *all expressions in `SELECT`*. Adding `l.id` makes rows differ by line ID so they are no longer collapsed.

**Hibernate root entity deduplication**: For certain entity fetch-join queries, Hibernate ensures each entity identity appears per version-specific semantics. This does not automatically apply identically to arbitrary scalar/DTO projections.

**`ResultListTransformer`**: the application defines duplicates explicitly by `orderId` or business key.

| Mechanism | Layer | Deduplication key |
|---|---|---|
| `DISTINCT` | SQL/database or query translation | Selected expressions per SQL semantics |
| Entity identity mapping | ORM/persistence context | Identifier/entity instance per provider semantics |
| `ResultListTransformer` | Java result list | Application-written logic |

Do not slap `distinct` onto a query and assume SQL rows from a one-to-many join disappear. Likewise, do not use a list transformer to hide an accidental join that multiplies rows expensively.

## 16. HQL Constructor Projection: A Better Choice for Simple Transformations

Not every query needs a transformer. For flat DTOs with a clear constructor:

```java
public record OrderRow(
    Long orderId,
    String orderCode,
    BigDecimal totalAmount,
    String customerName
) {}
```

You can write:

```java
List<OrderRow> rows = session.createQuery(
    """
    select new com.example.dto.OrderRow(
        o.id,
        o.orderCode,
        o.totalAmount,
        c.fullName
    )
    from PurchaseOrder o
    join o.customer c
    order by o.id
    """,
    OrderRow.class
).getResultList();
```

Advantages:

- Result is typed directly in HQL.
- No manual `Object[]` handling.
- No need for `TupleTransformer` just to invoke a constructor.
- Reads like the response definition itself.
- The provider may validate constructor result types during query compilation depending on capabilities/version.

If the constructor signature changes, the query still needs integration testing. Still, for flat DTOs, constructor expressions require less code than tuple transformers.

### 16.1. When Is a Transformer Preferable to Constructor Projection?

- When handling DBMS-returned scalar types that differ from the DTO.
- When complex alias-based mapping is needed.
- When turning scattered columns into value objects using Java logic.
- When native SQL queries require custom result mapping.
- When each row needs processing before list-level grouping.
- When the mapping cannot be expressed cleanly via constructor expressions or standard JPA mappings.

Do not use a transformer simply because "it is more flexible"; the extra API brings more code and version lock-in risk.

## 17. `jakarta.persistence.Tuple` as the Standard JPA Choice

If you want to access multi-column results by alias without depending on Hibernate transformers:

```java
import jakarta.persistence.Tuple;

List<Tuple> rows = entityManager.createQuery(
    """
    select o.id as orderId,
           o.totalAmount as amount
    from PurchaseOrder o
    """,
    Tuple.class
).getResultList();

for (Tuple row : rows) {
    Long id = row.get("orderId", Long.class);
    BigDecimal amount = row.get("amount", BigDecimal.class);
}
```

`Tuple` belongs to Jakarta Persistence and suits queries selecting multiple expressions. The application can map `Tuple` to DTOs in a normal Java loop.

Differences:

- `TupleTransformer` runs mapping as a hook inside the Hibernate query pipeline.
- `Tuple` + external mapping keeps the application closer to standard JPA APIs.
- Both require verifying aliases, data types, and row counts when joins are present.

Do not confuse the name `TupleTransformer` with `Tuple`: one is a **transformation callback**, while the other is a standard **result type**.

## 18. Native SQL and Transformers

Another scenario is a native SQL query requiring custom mapping. Example:

```sql
SELECT
    o.id AS order_id,
    o.order_code AS code,
    o.total_amount AS amount
FROM purchase_order o
WHERE o.id = ?;
```

In Hibernate 6.x, this can be approached as:

```java
List<OrderRow> rows = session.createNativeQuery(
    """
    select o.id as order_id,
           o.order_code as code,
           o.total_amount as amount
    from purchase_order o
    where o.id = :id
    """,
    Object[].class
)
.setParameter("id", orderId)
.setTupleTransformer((tuple, aliases) ->
    new OrderRow(
        ((Number) tuple[0]).longValue(),
        (String) tuple[1],
        (BigDecimal) tuple[2],
        null
    )
)
.getResultList();
```

**Note:** exact `createNativeQuery` overloads, result `Class` types, and transformer availability depend on the Hibernate series. Check the API for your project's version; when differences arise, obtain the supported `NativeQuery`/`Query` type rather than using unsafe casts.

### 18.1. Native Queries Often Have Data Type Differences

An SQL `BIGINT` column may be represented by JDBC/Hibernate as `Long` or another `Number` depending on query mapping, dialect, and driver. Therefore, `((Number) tuple[0]).longValue()` can be more resilient than `(Long) tuple[0]` when the column represents a long integer.

However, **do not cast everything to `Number` and assume it is safe**:

- Values can be `null`.
- Large decimals can lose precision if converted via `double`.
- `BigDecimal` conversions require clear semantics.
- Date/time columns may return types needing explicit mapping.
- A DBMS may return JSON/arrays/binaries as driver-specific objects.

When standard Java types are known, use `addScalar`/basic result mapping or `@SqlResultSetMapping` instead of guessing types via casts.

### 18.2. Alias Case and Duplicate Columns

In native SQL, drivers/dialects can change alias casing (uppercase/lowercase) and handle duplicate column names differently. For example, `order_id` may behave differently from `ORDER_ID` on certain DBMSs/modes.

If the application maps by alias:

1. Declare explicit, unique aliases.
2. Log or inspect `aliases` in integration tests.
3. Do not build rules relying on an alias casing that only one driver version happens to return.
4. If portability is required, consider positional mapping or explicit mapping metadata.
5. Never take aliases from user input and concatenate them directly into SQL.

## 19. Combining Transformers and `@SqlResultSetMapping`

Jakarta Persistence provides `@SqlResultSetMapping` to map native SQL results into entities, scalars, or constructor results depending on configuration.

Conceptual example:

```java
@SqlResultSetMapping(
    name = "OrderRowMapping",
    classes = @ConstructorResult(
        targetClass = OrderRow.class,
        columns = {
            @ColumnResult(name = "order_id", type = Long.class),
            @ColumnResult(name = "code", type = String.class),
            @ColumnResult(name = "amount", type = BigDecimal.class),
            @ColumnResult(name = "customer_name", type = String.class)
        }
    )
)
```

A complete mapping must be placed on a valid entity annotation target and paired with a query returning the matching aliases.

`@SqlResultSetMapping` is the standard JPA option when native SQL needs statically declared constructor mapping. `TupleTransformer` is handy for dynamic mapping logic or transformations that cannot be expressed naturally with annotations.

You do not need to combine both; usually pick one clear strategy to avoid overcomplicating the result pipeline.

## 20. Transformers and Managed Entity Results

If HQL returns an entity:

```hql
select o from PurchaseOrder o
```

Hibernate manages the entity by persistence context and identifier. `TupleTransformer` is most commonly used when a query returns scalars/tuples to build DTOs.

Transformer hooks can be used on other result shapes when supported by the API, but you should not mutate entity fields inside a transformer and treat that as a safe replacement for service/domain logic.

Keep in mind:

- Managed entities have Hibernate's lifecycle, dirty checking, and fetch behavior.
- DTOs created by a transformer do not automatically become managed.
- Traversing associations on an entity inside a transformer can trigger extra lazy SQL queries.
- Instantiating a new entity via a constructor inside a transformer does not make it managed.
- If entities must be updated, perform updates inside a transaction/service with validation and appropriate optimistic locking.

Transformers are **tools for shaping read results**, not places to write data or trigger business side effects.

## 21. Do Not Perform I/O or Updates Inside a Transformer

A tuple transformer is invoked repeatedly—potentially hundreds or thousands of times depending on the result set. Never place operations like these inside it:

```java
.setTupleTransformer((tuple, aliases) -> {
    // Do not do this:
    // emailService.sendEmail(...);
    // remoteApi.call(...);
    // entityManager.persist(...);
    return mapRow(tuple);
})
```

Reasons:

- Invocation counts are hard to control if the query changes.
- I/O adds per-row latency.
- Side effects can happen before the transaction commits.
- An exception mid-list leaves partial side effects already executed.
- Query retries can duplicate side effects.
- Hard to test/cache and surprising for maintainers.

Keep transformers **pure, deterministic, and free of side effects**, focused solely on data transformation. If post-query actions are required, perform them in the service layer with proper transaction/outbox/idempotency protocols.

## 22. Null Handling Must Match the Domain

With HQL:

```hql
select o.id, c.fullName
from PurchaseOrder o
left join o.customer c
```

Customer name can be `null` if the association is optional or the database holds special records. A transformer:

```java
new OrderRow(
    (Long) tuple[0],
    null,
    null,
    (String) tuple[1]
)
```

is valid if `customerName` is allowed to be null. However, if the DTO contract requires non-null, handle it explicitly:

- Change the join to `INNER` if you only want orders that have a customer.
- Use `coalesce` when a valid business fallback exists.
- Raise an error if null represents invalid data state.
- Make the DTO field nullable and display a fallback in the UI.

Do not blindly call `String.valueOf(tuple[i])`, as it converts `null` into the literal string `"null"`.

### 22.1. Aggregates Can Return Null

`SUM(...)` can normally return `NULL` when no rows match. For example:

```java
BigDecimal sum = (BigDecimal) tuple[1];
```

Decide whether `null` means "no data" or should become `BigDecimal.ZERO`. Keep this handling consistent across query, DTO, and API.

### 22.2. LEFT JOIN and Null Children

When assembling order-line trees, check `lineId` before creating a child. Never add a child with a null ID just to occupy a slot for a `LEFT JOIN` row.

## 23. Generics and Casts: Avoid Losing Type Safety

The two hooks can form a pipeline:

```text
Query<Object[]>
   -- TupleTransformer<OrderRow> -->
Query<OrderRow>
   -- ResultListTransformer<OrderRow> -->
List<OrderRow>
```

Crucially, **the query's generic type after tuple transformation changes to the DTO type**. Never cast an entire raw list to a new type without a transformer guaranteeing each element matches that type.

Anti-pattern:

```java
@SuppressWarnings("unchecked")
List<OrderRow> rows =
    (List<OrderRow>) (List<?>) rawResults;
```

This cast only suppresses warnings without mapping values; accessing elements can still throw `ClassCastException`.

### 23.1. Do Not Abuse ResultListTransformer to Change the List Type a Second Time

`ResultListTransformer<T>` operates on `List<T>`. If you want `List<OrderSummary>` from `List<OrderRow>`, either:

- Create a `TupleTransformer<OrderSummary>` from the start if possible; or
- Map in the service layer after receiving `List<OrderRow>`.

Never try to return `List<OrderSummary>` from a `ResultListTransformer<OrderRow>` using raw types or unsafe casts.

## 24. Ordering Before and After a List Transformer

When a list transformer deduplicates or merges elements, the final element order depends on:

- `ORDER BY` in HQL/SQL.
- List traversal order.
- The collection or map implementation used in the transformer.
- Whether additional sorting runs in Java.

Example:

```java
Map<Long, OrderRow> byId = new LinkedHashMap<>();

for (OrderRow row : list) {
    byId.putIfAbsent(row.orderId(), row);
}
```

`LinkedHashMap` keeps the order in which each key is first seen. Without an SQL `ORDER BY`, that order can shift across runs or execution plan changes.

### 24.1. Keep a Tie-Breaker for Pagination

```hql
order by o.createdAt desc, o.id desc
```

When multiple orders share the same `createdAt`, adding `id` as a tie-breaker makes ordering deterministic. Even if a list transformer sorts in Java, SQL pagination still needs deterministic order **before limiting rows**.

### 24.2. Sorting After Pagination Cannot Fix a Broken Page

If the database already returned 20 rows covering the wrong or incomplete parents due to a join, calling `list.sort(...)` will not recover parents or lines excluded from the result set.

## 25. Memory and Streaming: Do Not Group Unbounded Lists

`ResultListTransformer` requires the list of elements provided to it per the API's execution path. Using it to merge hundreds of thousands or millions of tuples in a single query can cause:

- Holding many temporary DTOs on the heap.
- Allocating huge `ArrayList` and `HashMap` structures.
- GC pressure and latency spikes.
- High Java transformation time.
- Reading all data from the database before grouping begins.

For large datasets, consider:

- Database-side aggregation or projection.
- Paginating roots first and loading children in groups.
- Querying separate branches with bounded sizes.
- Hibernate streaming/scrolling APIs when supported by the use case and provider.
- Chunked processing with rules ensuring parents and children are not split across chunk boundaries.

### 25.1. Do Not Assume `ResultListTransformer` Behaves Identically with Stream/Scroll

`getResultList()`, `getResultStream()`, and `scroll()` have different execution paths and materialization characteristics depending on Hibernate version. `ResultListTransformer` inherently takes **a `List`**, so do not assume it behaves identically to `getResultList()` when consuming row-by-row via streams.

If list-level grouping is needed, choose an execution path confirmed by your version's documentation and write integration tests. If true streaming is needed, design an accumulator that consumes ordered rows sequentially with bounded memory rather than relying on a full-dataset list transformer.

### 25.2. Streaming Does Not Automatically Limit Database Work

Using streams can avoid keeping every element in Java memory, but it does not mean the DBMS scans fewer rows or the driver buffers nothing. Fetch size, cursor support, transaction lifetime, and driver configuration all matter.

## 26. Performance: Measure Rather Than Counting Lines of Java

Replacing a manual DTO mapping loop with a tuple transformer may leave the **SQL statement count unchanged**, because HQL/SQL still fetches the same data. The benefit lies primarily in code organization and result mapping.

Using a list transformer to deduplicate may reduce the final Java DTO count, yet:

- The database still produces all joined rows.
- JDBC still transfers and reads those rows.
- The tuple transformer still runs per row.
- The list transformer still spends time grouping.

Metrics to monitor:

| Metric | Meaning |
|---|---|
| SQL statement count | Detects N+1 and extra queries |
| ResultSet row count | Reveals join multiplication |
| Rows scanned / execution plan | DBMS cost |
| DTO count before/after list transform | Shrinkage factor in Java |
| Bytes transferred / response size | Data volume |
| Heap / allocations | Temporary DTO creation cost |
| p50 / p95 latency | User impact |
| Count query latency | Cost of computing `totalElements` |

Never call a transformer a "query optimization" solely because the post-transform list is shorter.

## 27. Query Cache and Transformers

Hibernate's query cache has specific result-caching and invalidation rules depending on configuration. Never assume a post-list-transformer `List<DTO>` is cached and reused identically to entity results across all configurations.

Questions to verify:

- Is the query cache enabled?
- Is the query result type scalar, tuple, or entity?
- Is the transformer deterministic and free of side effects?
- Does the cache store raw row representations or transformed objects on that query path and version?
- Does the second-level cache eliminate extra SQL?
- When upgrading Hibernate, does transformed result caching behavior change?

If an endpoint needs DTO caching at the application tier, cache a **well-defined API output** with explicit TTL/invalidation independent of Hibernate's query cache.

## 28. `ResultListTransformer` with Multi-Level Nested DTOs

A structure like:

```text
Customer
  └── Orders
       └── Lines
```

is significantly harder to assemble from one large join than `Order -> Lines`. Joining three levels means every row must carry customer ID, order ID, and line ID. The transformer must:

1. Key customers by `customerId`.
2. Key orders inside each customer by `orderId`.
3. Key lines inside each order by `lineId`.
4. Handle `LEFT JOIN` nulls at each level.
5. Preserve deterministic ordering.
6. Prevent child duplication when joining multiple branches.
7. Never split across parent groups when paginating.

An internal multi-map accumulator is fine, provided the API output uses clean DTO types without exposing temporary maps to the service layer.

### 28.1. Consider Separate Queries for Deep Graphs

When multiple collections with high cardinality are needed, "everything in one query plus a transformer" can create a Cartesian product. A multi-query strategy keyed by root IDs makes it much easier to bound row counts and optimize each branch independently.

## 29. Compatibility Between Hibernate 5 and Hibernate 6+

Legacy projects may use `org.hibernate.transform.ResultTransformer` with two methods:

```java
Object transformTuple(Object[] tuple, String[] aliases);

List transformList(List collection);
```

In earlier Hibernate lines, one transformer API combined row-level and list-level transformation. Hibernate 6 introduced/separated these contracts into `TupleTransformer` and `ResultListTransformer`, expressing the two responsibilities cleanly.

Some legacy APIs/adapters may still exist, be deprecated, or have version-specific compatibility bridges. **Do not copy `setResultTransformer` verbatim from Hibernate 5 tutorials into a Hibernate 6/7 project and assume it is the modern standard.**

### 29.1. Modernizing Your Mental Model

| Intent in legacy code | Modern API direction |
|---|---|
| Each row into a DTO | `TupleTransformer<DTO>` |
| Deduplicate at the end | `ResultListTransformer<DTO>` |
| Both steps | Combine both transformers if query API supports |
| Just calling a DTO constructor | Consider HQL `select new ...` |
| Accessing multiple scalars by name | JPA `Tuple` or alias transformer |
| Native SQL with fixed mapping | `@SqlResultSetMapping` or scalar mapping |

Do not upgrade merely by changing imports. Verify result shapes, generics, aliases, pagination, and how your framework invokes queries.

### 29.2. Exact Version API Is the Real Boundary

Before adopting code, check:

- `org.hibernate.Version.getVersionString()` at runtime.
- Resolved `hibernate-core` dependency version.
- `org.hibernate.query.Query` and `NativeQuery` Javadoc for that series.
- Signatures of `setTupleTransformer` and `setResultListTransformer`.
- Execution methods (`getResultList`/`getSingleResult`/`stream`) required by the use case.
- Dialect/DBMS/driver behavior if using native SQL.
- Actual Spring Data/framework execution path if using repository abstractions.

A snippet that compiles on one series is not guaranteed to compile on another.

## 30. `getSingleResult()` and List-Level Transformation

`TupleTransformer` expresses per-row mapping and can fit queries returning a single tuple, whereas `ResultListTransformer` has a contract operating on `List<T>`.

Never build business logic assuming a list-level transformer will necessarily execute with `getResultList()` semantics when calling `getSingleResult()`. Check the Javadoc and test the execution path of your actual Hibernate version.

If a use case truly needs a single DTO, prefer an appropriately bounded query with a constructor projection or a simple tuple transformer. Do not use a list transformer to merge multiple rows and then call `getSingleResult()` to "collapse many rows into one" without knowing how the API handles duplicates and cardinality.

## 31. Using Transformers in Spring Data JPA

Spring Data JPA normally manages queries through repository interfaces and projection facilities. To configure Hibernate-specific transformers, an application may need a custom repository implementation using `EntityManager` and unwrapping the query.

Structural example:

```java
@Repository
public class OrderReadRepository {

    @PersistenceContext
    private EntityManager em;

    public List<OrderRow> findRows() {
        Session session = em.unwrap(Session.class);

        return session.createQuery(
            """
            select o.id, o.orderCode,
                   o.totalAmount, c.fullName
            from PurchaseOrder o
            join o.customer c
            order by o.id
            """,
            Object[].class
        )
        .setTupleTransformer((tuple, aliases) ->
            new OrderRow(
                (Long) tuple[0],
                (String) tuple[1],
                (BigDecimal) tuple[2],
                (String) tuple[3]
            )
        )
        .getResultList();
    }
}
```

`@Repository` and `@PersistenceContext` come from Spring/Jakarta imports. This method intentionally uses Hibernate APIs; you cannot replace it with an arbitrary DTO-returning repository query method and expect Spring to apply a list transformer automatically.

### 31.1. When Is a Custom Repository Unnecessary?

- Spring Data interface- or class-based projections already satisfy the need.
- A JPQL constructor expression is clear enough.
- The query returns a single entity or scalar.
- DTO mapping can happen in the service without fetching excess data.

Pick a transformer when it **solves a concrete need** not handled more cleanly by built-in APIs.

## 32. Common Errors

| Symptom | Possible cause | Fix |
|---|---|---|
| `setTupleTransformer` missing in IDE | Variable typed as `jakarta.persistence.Query`/`TypedQuery` | Use Hibernate API or unwrap properly |
| Fails to compile due to generics | Mismatched query type before/after transform | Check setter return type for your version |
| `ClassCastException` on `tuple[i]` | JDBC/selection type differs from expected | Check Java types, mappings, and use safe conversions |
| `ArrayIndexOutOfBoundsException` | `SELECT` has fewer columns than transformer expects | Verify result shape and test |
| Null alias | Expression has no alias or metadata differs | Add `as` or map by index |
| Alias casing changed | Native SQL / driver / Dialect | Inspect actual `aliases` |
| Duplicate DTOs | To-many join multiplies rows | SQL `DISTINCT`, `EXISTS`, or proper list grouping |
| DTO missing children on last page | Pagination sliced flat rows | Two-phase paging by root IDs |
| Wrong count | Counted SQL rows instead of root IDs | Separate count query with `distinct`/`exists` |
| List transformer skipped on stream | Different API execution path | Check version and use supported path |
| Duplicate children after grouping | Multiple collection joins multiplied rows | Deduplicate child IDs or split queries |
| Root without children vanished | Used `inner join` | Use `left join` if required by domain |
| `NULL` row creates a "phantom child" | Child ID not checked | Instantiate child only when ID is non-null |
| Heap grows sharply | Grouping huge dataset in memory | Pagination, streaming, or grouped aggregation |
| DTO mutated but DB not updated | DTO is not a managed entity | Update via entity/service inside a transaction |
| HQL constructor and transformer mapping diverge | Inconsistent query/DTO contract | Pick one clear mapping path |

## 33. Testing Workflow for Transformers

An integration test should run against Hibernate and an appropriate database, rather than only mocking the callback.

### 33.1. Diverse Fixtures

Create:

- An order with zero lines.
- An order with one line.
- An order with multiple lines.
- Two orders for the same customer.
- Two lines with the same SKU but different IDs.
- A case with permitted nullable values.
- Enough data to expose pagination cutting across parent groups.

Example fixture:

```text
ORD-101: lines [1, 2, 3]
ORD-102: lines []
ORD-103: lines [4]
ORD-104: lines [5, 6, 7, 8]
```

### 33.2. Testing Tuple Mapping

Verify that `ORD-101`'s DTO has the exact expected:

- `orderId`.
- `orderCode`.
- `totalAmount`.
- `customerName`.

Try changing `SELECT` column order in a dedicated test if mapping by alias; if mapping by index, keep the query fixed and write tests verifying the columns.

### 33.3. Testing List Grouping

Verify:

- DTO count equals order count.
- `ORD-101` has three lines with no duplicates.
- `ORD-102` has an empty list, not `LineView(null, ...)`.
- Root and child ordering matches `ORDER BY`.
- Duplicate rows do not duplicate children if another branch is joined.

### 33.4. Testing Pagination

Use page size 2 where the first order has 10 lines. If a grouping query directly applies `setMaxResults(2)` on flat rows, results will break. Ensure two-phase paging is implemented, then verify:

- The page has exactly two orders when enough data exists.
- No order has its collection cut off mid-way.
- `totalElements` counts orders, not line rows.
- Order from page IDs is preserved after the `IN` query.

### 33.5. NativeQuery Boundary Tests

For native SQL:

- Verify actual aliases.
- Verify `id`, amount, and timestamp types.
- Verify `NULL` handling.
- Test specifically against PostgreSQL/MySQL/SQL Server/Oracle if multiple DBMSs are supported.

Passing on H2 does not prove JDBC aliases and types will match production DBMSs.

## 34. Practice Exercise A — Write a `TupleTransformer` for a Flat DTO

Requirements:

- Query `PurchaseOrder` and `Customer`.
- Select ID, order code, total amount, and customer name.
- Return `List<OrderRow>`.
- Do not instantiate managed `PurchaseOrder` entities if only DTOs are needed.

Starter code:

```java
List<OrderRow> rows = session.createQuery(
    """
    select o.id, o.orderCode,
           o.totalAmount, c.fullName
    from PurchaseOrder o
    join o.customer c
    order by o.id
    """,
    Object[].class
)
.setTupleTransformer((tuple, aliases) -> {
    // TODO: create OrderRow from tuple.
    return new OrderRow(
        (Long) tuple[0],
        (String) tuple[1],
        (BigDecimal) tuple[2],
        (String) tuple[3]
    );
})
.getResultList();
```

Questions:

1. In this case, can `TupleTransformer` be replaced by an HQL constructor projection?
2. If the `SELECT` order changes, what risk does positional mapping face?
3. Does this DTO have dirty checking?
4. If the query returns many rows, does the transformer reduce JDBC row count?

Hint: constructor projection is usually cleaner; positional mapping depends on order; DTOs are not managed; transformers do not reduce SQL rows returned.

## 35. Practice Exercise B — Deduplicate DTOs After a Join

Requirements:

- Query orders joined with lines.
- Each order appears only once in the output.
- Preserve ascending order ID order.
- Exclude orders without lines if using inner join; switch to left join if you want to keep them.

Hint:

```java
.setResultListTransformer(list -> {
    Map<Long, OrderRow> unique = new LinkedHashMap<>();

    for (OrderRow row : list) {
        unique.putIfAbsent(row.orderId(), row);
    }

    return new ArrayList<>(unique.values());
})
```

Question: on which columns could `DISTINCT` replace this deduplication? If `line.id` is added to `SELECT`, would `DISTINCT` still yield one row per order?

## 36. Practice Exercise C — Grouping Orders and Lines

Fixture:

```text
Order 10: line 1, line 2
Order 11: no lines
Order 12: line 3
```

Requirements:

1. Write a `LEFT JOIN` fetching order ID, code, line ID, SKU, and quantity.
2. `TupleTransformer` converts each row into `OrderWithLines` holding 0 or 1 line.
3. `ResultListTransformer` uses `LinkedHashMap` to group by order ID.
4. Confirm Order 11 still gets a DTO with `lines=[]`.
5. Explain how to avoid duplicate lines if the query also joins `discounts`.

Hint: instantiate `LineView` only when line ID is non-null; with multiple to-many joins, use a child ID set/map or split queries.

## 37. Practice Exercise D — Fixing Broken Pagination

A developer wrote:

```java
query.setFirstResult(20)
     .setMaxResults(20)
     .setResultListTransformer(groupByOrderId)
     .getResultList();
```

The query fetches `PurchaseOrder JOIN OrderLine`.

Questions:

1. What unit are offset/limit counting?
2. Why might the page end up with only two orders?
3. Could part of an order's lines be lost?
4. Why can't a better `groupByOrderId` fix this?
5. Write the two-phase workflow: page IDs first, then fetch children.

Hint: pagination runs on flat SQL rows; the list transformer only processes rows already received. Paginate root IDs first, then query associations for the page's IDs.

## 38. Practice Exercise E — Upgrading from Legacy Hibernate

Legacy code has:

```java
query.setResultTransformer(oldTransformer);
```

`oldTransformer` implemented both `transformTuple` and `transformList`.

Requirements:

- Identify the runtime Hibernate version and corresponding Javadoc.
- Separate row-level logic into `TupleTransformer`.
- Separate dedup/grouping into `ResultListTransformer`.
- Avoid raw casts to bypass generic mismatches.
- Test `getResultList`, aliases, native queries, and pagination after upgrading.
- Preserve functional semantics with regression tests.

Do not conclude the API migration succeeded merely because the code compiles; query shapes and pagination must also be verified.

## 39. Checklist for Deciding to Use Transformers

Before adding a transformer to a repository:

- [ ] I am on a Hibernate version that supports this API.
- [ ] The query variable is typed as Hibernate `Query`/`NativeQuery`, not solely JPA `TypedQuery`.
- [ ] I genuinely need custom mapping instead of HQL constructor projection or JPA `Tuple`.
- [ ] `SELECT` order/aliases are controlled and covered by tests.
- [ ] Java types, `NULL`s, and native SQL alias casing are verified.
- [ ] `TupleTransformer<R>` returns the exact type `R` expected by the query and list transformer.
- [ ] `ResultListTransformer<R>` preserves `List<R>` semantics without unsound casts.
- [ ] Dedup/grouping keys on the right identifier, not accidental object identity.
- [ ] The query has deterministic `ORDER BY` when output order matters.
- [ ] With collection joins, I am not paginating directly on flat rows expecting parent pages.
- [ ] The count query counts roots accurately, independent of the list transformer.
- [ ] SQL statements, rows, bytes, heap, and latency have been measured for large datasets.
- [ ] The transformer contains no side effects or business I/O.
- [ ] Integration tests run against the target Hibernate version and DBMS.
- [ ] If using Spring Data, a custom repository or projection path was chosen deliberately.

## 40. Summary

`TupleTransformer` and `ResultListTransformer` are Hibernate-specific tools for handling results when standard entity or DTO projections fall short.

Key points to remember:

1. **`TupleTransformer` processes each tuple**: builds a Java object from `Object[]` and `aliases[]`.
2. **`ResultListTransformer` processes the list of same-typed elements**: suitable for deduplicating or merging flat DTOs.
3. **Chain both hooks when needed**: turn each row into a temporary DTO, then group by root ID.
4. **Do not confuse transformers with standard JPA APIs**: `TypedQuery` lacks Hibernate setters; use `Session` or unwrap properly.
5. **Check Javadoc for your exact Hibernate version**: especially setters, generics, native queries, and execution methods.
6. **Prefer HQL constructor projection or JPA `Tuple`** for simple cases and portability.
7. **Aliases and tuple types are contracts to test**; never rely on auto-generated alias names or blind casts.
8. **`LEFT JOIN` requires checking for null child IDs** so phantom elements are not created.
9. **List transformers do not reduce SQL rows/bytes returned**, nor replace SQL `DISTINCT`/`EXISTS` or optimizer work.
10. **Never paginate roots by applying limits to flat rows of a to-many join.** Use two-phase page IDs then fetch/group if full collections are needed.
11. **Count queries must count roots accurately**, never treating post-transform `list.size()` as the total result count.
12. **Do not use list transformers on unbounded datasets**; measure heap and latency and consider controlled streaming or chunking.

When you understand each layer's boundary—SQL produces rows, the tuple transformer produces elements, and the list transformer organizes the list—you can build complex read DTOs with predictable behavior. API boundaries, pagination, and data-volume costs must be designed alongside the query itself, not patched afterward with a Java callback.
