# JOIN FETCH by Use Case

When an entity has relationships to other entities, Hibernate can load those relationships in multiple ways. Loading a list of orders and then reading each order's customer one by one can emit many SQL queries. Setting every association to `EAGER` can cause a seemingly simple query to pull in a large object graph. **`JOIN FETCH`** is a JPQL/HQL tool to request loading an association right inside the query that fetches the root entity.

Example:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o " +
    "join fetch o.customer",
    PurchaseOrder.class
).getResultList();
~~~

The query fetches orders and requests loading each order's `customer` immediately. Hibernate usually executes this with an SQL `JOIN`, allowing code to use the customer's name within the same persistence context without issuing a separate lazy query per order.

However, `JOIN FETCH` is not the default choice for every relationship. It can multiply result rows when joining collections, cause problems with pagination, combine poorly across multiple collections, or cause a query to load more data than the use case needs. This lesson presents **`JOIN FETCH` by use case** in the **Fetching** chapter of the *Data Persistence Relational Access ORM Hibernate* module.

Examples use Jakarta Persistence (`jakarta.persistence.*`), Hibernate ORM, and JPQL. Notes on HQL, batch fetching, and Hibernate settings are clearly marked as Hibernate-specific features. Illustrative SQL may vary by dialect, mapping, and version.

## 1. How do a regular JOIN and JOIN FETCH differ?

A regular `JOIN` serves query conditions or retrieves data in projections. It does not automatically request that the association be initialized in entity results.

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o " +
    "join o.customer c " +
    "where c.active = true",
    PurchaseOrder.class
).getResultList();
~~~

Here the alias `c` is used to filter orders by customer status. The primary result remains `PurchaseOrder`. The `o.customer` association is not necessarily fetched just because the query has a `JOIN`; it still follows the mapping and provider's fetch plan.

`JOIN FETCH` explicitly states that the association must be retrieved alongside the root entity:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o " +
    "join fetch o.customer " +
    "where o.customer.active = true",
    PurchaseOrder.class
).getResultList();
~~~

Meaning:

- `select o`: the query result is the `PurchaseOrder` entity.
- `join fetch o.customer`: requests initializing the `customer` association for returned orders.
- `where ...`: filter condition on the root entity set.

**`JOIN FETCH` is not a cascade operation.** It does not propagate persist/remove to related entities. Nor does it alter entity lifecycle, save data, or create new relationships.

| Syntax | Primary purpose | Association requested to be loaded? |
| --- | --- | --- |
| `join o.customer c` | Join to filter, sort, or project data | Not automatically requested |
| `join fetch o.customer` | Join and fetch association | Yes |
| `left join o.customer c` | Keep root entity even if association is absent | Not automatically requested |
| `left join fetch o.customer` | Keep root entity and fetch association if present | Yes |
| `select new ...` | Return DTO/projection | Selects chosen columns, no entity graph needed |

## 2. Running data model

Suppose a store has customers, purchase orders, order lines, and products:

~~~text
Customer 1 ───── N PurchaseOrder
PurchaseOrder 1 ───── N OrderLine
OrderLine N ───── 1 Product
~~~

Simplified SQL:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(160) NOT NULL,
    active BOOLEAN NOT NULL
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL
);

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT,
    order_code VARCHAR(40) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(15, 2) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id),
    FOREIGN KEY (product_id) REFERENCES products(id)
);
~~~

Illustrative mapping:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    // Other attributes and methods.
}
~~~

~~~java
@Entity
@Table(name = "order_lines")
public class OrderLine {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "product_id")
    private Product product;

    private int quantity;
    private BigDecimal unitPrice;
}
~~~

These entities use `LAZY` to illustrate how fetch plans can vary by use case. In JPA, the default fetch for `@ManyToOne` and `@OneToOne` is `EAGER`, whereas `@OneToMany` and `@ManyToMany` default to `LAZY`. In real applications, explicitly declaring `LAZY` for to-one associations often helps avoid unintended association loading, though effectiveness still depends on the provider and proxy/enhancement configuration.

## 3. Use case 1 — Order list needing customer name

This is a classic use case for a to-one fetch join. The list page displays order codes and customer names, without needing order lines.

If querying only the entity:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o order by o.createdAt desc",
    PurchaseOrder.class
).getResultList();

for (PurchaseOrder order : orders) {
    System.out.println(
        order.getOrderCode() + " - " +
        order.getCustomer().getDisplayName()
    );
}
~~~

If `customer` is lazy and not yet in the persistence context/cache, each `getDisplayName()` call may initialize a separate reference. With N orders and many distinct customers, this risks N+1.

Using `JOIN FETCH`:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o " +
    "left join fetch o.customer " +
    "order by o.createdAt desc",
    PurchaseOrder.class
).getResultList();
~~~

The SQL can look like:

~~~sql
SELECT o.*, c.*
FROM purchase_orders o
LEFT JOIN customers c ON c.id = o.customer_id
ORDER BY o.created_at DESC;
~~~

When the results return, each order's `customer` association has been fetched with the query. Accessing customer names does not require a separate lazy `SELECT` per order if the state was completely loaded.

### Should you use INNER or LEFT JOIN FETCH?

- `join fetch` equals an inner join: keeps only orders with a matching customer.
- `left join fetch` keeps orders even without a customer, if the mapping/schema allows null associations.

If `customer_id` is nullable or the business requires keeping all orders, `LEFT JOIN FETCH` is usually better. If the association is mandatory and data guarantees a customer exists, `INNER JOIN FETCH` clearly expresses the required link condition.

Do not pick `INNER` merely thinking it is faster. It changes **the returned root entity set**.

## 4. Use case 2 — Order detail needing products

When displaying a single order, you may need its order lines and product names:

~~~java
PurchaseOrder order = em.createQuery(
    "select o from PurchaseOrder o " +
    "left join fetch o.lines " +
    "where o.id = :id",
    PurchaseOrder.class
)
.setParameter("id", orderId)
.getSingleResult();
~~~

The `lines` collection is fetched with the order. However, each `OrderLine.product` may still be lazy. If code subsequently loops over lines and reads product names:

~~~java
for (OrderLine line : order.getLines()) {
    System.out.println(line.getProduct().getName());
}
~~~

N+1 can occur again for products.

### Nested fetching

With Hibernate HQL, you can declare an alias on a fetch join to fetch the next-level association:

~~~java
PurchaseOrder order = em.createQuery(
    "select o from PurchaseOrder o " +
    "left join fetch o.lines line " +
    "left join fetch line.product " +
    "where o.id = :id",
    PurchaseOrder.class
)
.setParameter("id", orderId)
.getSingleResult();
~~~

This is an HQL syntax supported by Hibernate; aliases on fetch joins are **not portable under standard JPQL**. If you need portable JPQL or want to express the graph cleanly, consider Entity Graph in a later section.

Illustrative SQL:

~~~sql
SELECT o.*, l.*, p.*
FROM purchase_orders o
LEFT JOIN order_lines l ON l.order_id = o.id
LEFT JOIN products p ON p.id = l.product_id
WHERE o.id = ?;
~~~

For a specific order with a moderate line count, a nested fetch join can be an easy-to-follow choice. With thousands of lines or deep collections, weigh result set size and the data actually needed for display.

## 5. Use case 3 — Single entity detail needing only one association

If a use case retrieves a single order by ID and needs the customer, a simple fetch join usually suffices:

~~~java
PurchaseOrder order = em.createQuery(
    "select o from PurchaseOrder o " +
    "join fetch o.customer " +
    "where o.id = :id",
    PurchaseOrder.class
)
.setParameter("id", orderId)
.getSingleResult();
~~~

You can use `em.find` with an Entity Graph if you prefer the lookup-by-ID API:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
~~~

Both approaches express a fetch plan, differing in query form:

- JPQL `JOIN FETCH` fits when the query needs extra predicates, sorting, or specific joins.
- Entity Graph is useful when decoupling the fetch plan from JPQL and reusing it across different queries/entity loads.
- Entity Graph does not guarantee the provider emits a single SQL `JOIN`; the provider is free to choose a loading strategy as long as it fulfills the fetch requirement.

If only a few fields are needed for display, a DTO projection can be lighter than loading the whole entity.

## 6. Use case 4 — Order list that may lack a customer

If the association is optional:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

use:

~~~java
select o
from PurchaseOrder o
left join fetch o.customer
~~~

`LEFT JOIN FETCH` preserves orders even when `customer_id` is `NULL` or there is no matching customer row (when data lacks an FK constraint). The corresponding association field will be `null` per mapping.

If using:

~~~java
select o
from PurchaseOrder o
join fetch o.customer
~~~

orders without a customer are excluded from results. This is sometimes right for a "orders with customers only" report, yet wrong if the use case expects all orders.

**`INNER`/`LEFT` is a decision about business results, not merely SQL phrasing.**

## 7. Use case 5 — Filtering by association while still loading the full collection

Suppose you need to find orders that have at least one line with product ID 7, yet when returning each order you want **all of its order lines**.

A clear approach uses `EXISTS` to filter the root and fetch-joins the collection:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines " +
    "where exists (" +
    "  select 1 from OrderLine candidate " +
    "  where candidate.order = o " +
    "    and candidate.product.id = :productId" +
    ")",
    PurchaseOrder.class
)
.setParameter("productId", 7L)
.getResultList();
~~~

The `EXISTS` condition selects orders with matching lines; the fetch join retrieves the `lines` collection for the selected orders. This avoids a design pitfall: filtering a fetch-joined collection directly and then accidentally treating the initialized collection as **the complete collection**, when in fact it only holds elements matching the condition.

### Why shouldn't you filter the fetched association directly?

The following HQL might look tempting:

~~~hql
select o
from PurchaseOrder o
join fetch o.lines line
where line.product.id = :productId
~~~

It may return the right root entities matching the condition, yet the collection populated from the `WHERE`-filtered joined rows may contain only those filtered lines. An initialized collection holding incomplete data can easily mislead downstream domain logic.

Rule of thumb: **use separate `JOIN`/`EXISTS` to filter roots; fetch-join the full association as needed**. If the use case genuinely wants a subset of lines, return a DTO/projection or query `OrderLine` separately rather than pretending it is the entity's complete collection.

## 8. Use case 6 — Filtering by a to-one attribute and still fetching the to-one

With to-one relationships, filtering by an association's attribute while fetching the association generally carries far less cardinality risk than collections:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o " +
    "join fetch o.customer " +
    "where o.customer.active = true " +
    "order by o.createdAt desc",
    PurchaseOrder.class
).getResultList();
~~~

The query returns orders with active customers and loads the customer at the same time.

If `customer` is optional and you want to retain orders without a customer, conditions need care alongside `LEFT JOIN`. A condition placed in `WHERE` can eliminate rows with a `NULL` customer:

~~~sql
LEFT JOIN customers c ON ...
WHERE c.active = true
~~~

A `WHERE` predicate on `c` gives `LEFT JOIN` virtually an `INNER` effect for `NULL` rows. If you want to retain orders without customers and only include customers when active, consider `ON` conditions / provider syntax or a separate query/DTO; portable JPQL fetch joins restrict expressing `ON` conditions on fetched associations. Do not change semantics merely by changing the join keyword without checking null logic.

## 9. Use case 7 — Fetching one collection in a root list

Fetch-joining a collection increases SQL rows by collection element count.

Suppose there are 3 orders:

| Order | Line count |
| --- | ---: |
| 101 | 2 |
| 102 | 3 |
| 103 | 0 |

Query:

~~~jpql
select o
from PurchaseOrder o
left join fetch o.lines
~~~

The SQL result set can contain:

| order_id | line_id |
| ---: | ---: |
| 101 | 1 |
| 101 | 2 |
| 102 | 3 |
| 102 | 4 |
| 102 | 5 |
| 103 | NULL |

Order row 101 appears twice at the SQL level because it has two lines. Hibernate merges the rows into the same root entity and its collection.

### Is `DISTINCT` needed?

JPQL can be written as:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines",
    PurchaseOrder.class
).getResultList();
~~~

`DISTINCT` expresses that root entity results should not contain duplicates under query semantics. In Hibernate 6, duplicate root entities resulting from collection fetch joins are automatically eliminated in memory in many cases; `DISTINCT` is not necessarily required solely to deduplicate root instances. Older Hibernate versions and other providers may behave differently.

If `DISTINCT` is added, the provider may pass it down to SQL. Because child columns differ, SQL `DISTINCT` does not necessarily reduce joined rows; it can add sort/hash overhead. Inspect actual SQL and check your provider version.

**Do not confuse SQL row count with root entity count in the `List`.** One root can repeat across the SQL result set to represent its collection.

## 10. Use case 8 — Pagination with a to-one JOIN FETCH

Paginating with a to-one association is generally safer than with collections because each root has at most one related row for a valid to-one association.

Example:

~~~java
List<PurchaseOrder> page = em.createQuery(
    "select o from PurchaseOrder o " +
    "left join fetch o.customer " +
    "order by o.createdAt desc, o.id desc",
    PurchaseOrder.class
)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
~~~

Because `customer` is `ManyToOne`/`OneToOne`, the join usually does not multiply each order into multiple rows. Therefore, the SQL result limit can correspond to the root entity limit, provided the mapping actually guarantees to-one cardinality without multiple rows per root.

Add a stable sort tie-breaker (`o.id`) to avoid nondeterministic ordering among orders with identical `createdAt`. This is a general pagination principle, not specific to `JOIN FETCH`.

## 11. Use case 9 — Pagination with a collection JOIN FETCH

This is a case to avoid:

~~~java
List<PurchaseOrder> page = em.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines " +
    "order by o.createdAt desc",
    PurchaseOrder.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
~~~

The problem: one order can produce multiple SQL rows. If the database applies `LIMIT`/`OFFSET` to the joined result set, it can slice right through an order's lines or return fewer roots than expected. The provider must ensure collections are loaded properly, so Hibernate may have to **paginate in memory** after fetching many rows, causing heavy load and unpredictable performance.

Hibernate logs a warning when pagination is combined with a collection fetch. You can configure it to turn the warning into an error in dev/test environments:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

Verify the setting name and applicability for your Hibernate version. The goal is to avoid silently running a query that loads excessive rows and paginates in memory.

### Safer approach: two queries

**Step 1 — Fetch a page of root IDs:**

~~~java
List<Long> ids = em.createQuery(
    "select o.id from PurchaseOrder o " +
    "where o.status = :status " +
    "order by o.createdAt desc, o.id desc",
    Long.class
)
.setParameter("status", OrderStatus.PAID)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
~~~

**Step 2 — Fetch collections for that exact ID set:**

~~~java
if (ids.isEmpty()) {
    return List.of();
}

List<PurchaseOrder> fetched = em.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines " +
    "where o.id in :ids",
    PurchaseOrder.class
)
.setParameter("ids", ids)
.getResultList();
~~~

The second query may return results in a different order than the ID list, because SQL `IN` does not guarantee ordering. If page order matters, re-sort according to the original ID order:

~~~java
Map<Long, PurchaseOrder> byId = fetched.stream()
    .collect(Collectors.toMap(PurchaseOrder::getId, Function.identity()));

List<PurchaseOrder> ordered = ids.stream()
    .map(byId::get)
    .filter(Objects::nonNull)
    .toList();
~~~

This uses modern Java; import `Map`, `Collectors`, `Function`, and `Objects`. On older JDKs without `Stream.toList()`, use `collect(Collectors.toList())`.

Both queries should run inside an appropriate transaction/read consistency if stable results are needed while data changes concurrently between ID lookup and fetch. Also check the database's bind parameter limit if page sizes are very large.

### When is two-step loading a good choice?

- The page has a to-many collection to display.
- You want clear pagination by root entity.
- You need to prevent Hibernate from paginating collection fetches in memory.
- You can keep both queries in the same transaction and persistence context.

## 12. Use case 10 — Multiple collections on the same root

Suppose `PurchaseOrder` has two collections:

- `lines`: order lines.
- `notes`: order notes.

A query trying to fetch both:

~~~hql
select distinct o
from PurchaseOrder o
left join fetch o.lines
left join fetch o.notes
where o.id = :id
~~~

If an order has 5 lines and 4 notes, the SQL join can generate **5 × 4 = 20 rows** for the same root. This is Cartesian multiplication between the two collections.

Consequences:

- Heavy duplicate data over the wire.
- High CPU and memory cost to hydrate entities/collections.
- Result set size grows as the product of element counts.
- Hibernate may throw `MultipleBagFetchException` when simultaneously fetching multiple bag collections under applicable mappings.

Switching one collection from `List` to `Set` may affect `MultipleBagFetchException` in some mappings, yet **does not eliminate Cartesian explosion**. Do not use `Set` solely to bypass the exception if collection semantics require an ordered list or duplicate elements.

### Solution: fetch collections in separate queries

Within the same persistence context:

~~~java
PurchaseOrder order = em.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.lines " +
    "where o.id = :id",
    PurchaseOrder.class
)
.setParameter("id", orderId)
.getSingleResult();

em.createQuery(
    "select distinct o from PurchaseOrder o " +
    "left join fetch o.notes " +
    "where o.id = :id",
    PurchaseOrder.class
)
.setParameter("id", orderId)
.getSingleResult();
~~~

Sharing the same persistence context ensures consistent root entity identity; the second query can initialize the `notes` collection on the existing managed instance. The result is two queries with controllable cardinality instead of a large cross-product.

Another option is Entity Graph or batch/subselect fetching depending on use case and provider. **There is no rule requiring all associations to be combined into one `JOIN FETCH`.**

## 13. Use case 11 — Large collections: should you fetch join?

If an order has tens of thousands of historical lines, fetch-joining the entire collection just to display the total amount is wasteful.

Instead of:

~~~java
PurchaseOrder order = em.createQuery(
    "select o from PurchaseOrder o " +
    "left join fetch o.lines where o.id = :id",
    PurchaseOrder.class
)
.setParameter("id", id)
.getSingleResult();

BigDecimal total = order.getLines().stream()
    .map(line -> line.getUnitPrice()
        .multiply(BigDecimal.valueOf(line.getQuantity())))
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

let the database compute the sum:

~~~java
BigDecimal total = em.createQuery(
    "select sum(l.unitPrice * l.quantity) " +
    "from OrderLine l where l.order.id = :id",
    BigDecimal.class
)
.setParameter("id", id)
.getSingleResult();
~~~

Or retrieve a paginated projection per item if the UI only renders one page of lines. `JOIN FETCH` is useful when you need an object graph, not for loading giant collections merely to compute aggregates or display a few columns.

**Fetch entities when you need entity behavior/state; use projections when you need display data or aggregations.**

## 14. Use case 12 — Fetch join and DTO projection

If a screen only needs order code, creation date, and customer name, there is no need for a managed entity:

~~~java
public record OrderListItem(
    Long id,
    String orderCode,
    LocalDateTime createdAt,
    String customerName
) {
}
~~~

JPQL constructor projection:

~~~java
List<OrderListItem> rows = em.createQuery(
    "select new com.example.shop.api.OrderListItem(" +
    "o.id, o.orderCode, o.createdAt, c.displayName) " +
    "from PurchaseOrder o " +
    "left join o.customer c " +
    "order by o.createdAt desc, o.id desc",
    OrderListItem.class
).getResultList();
~~~

This is a regular `JOIN` in a projection; no `JOIN FETCH` is needed because the result is not a `PurchaseOrder` entity graph. The selected columns map directly into DTOs.

Comparison:

| Requirement | JOIN FETCH entity | DTO projection |
| --- | --- | --- |
| Need managed entity to mutate | Suitable | No |
| Need full association objects | Suitable | Only if nested DTOs are designed |
| Displaying only a few columns | May over-fetch | Usually better |
| Need dirty checking / cascading later | Yes | Does not apply directly |
| Reduce hydrated data | Not necessarily | Usually better |
| API serialization | Requires careful DTO mapping / fetch plan | Directly suitable |

Using `JOIN FETCH` does not automatically outperform a `JOIN` projection. Choose based on the use case's objective.

## 15. Use case 13 — Count queries and Spring Data pagination

When a repository returns `Page<PurchaseOrder>`, the framework typically needs a data query and a count query. Do not copy a collection `JOIN FETCH` verbatim into the count query.

Example:

~~~java
@Query(
    value = "select o from PurchaseOrder o " +
            "left join fetch o.customer " +
            "where o.status = :status " +
            "order by o.createdAt desc",
    countQuery = "select count(o) from PurchaseOrder o " +
                 "where o.status = :status"
)
Page<PurchaseOrder> findPageWithCustomer(
    OrderStatus status,
    Pageable pageable
);
~~~

This is a Spring Data JPA example; annotation/import syntax must match your version. The count query counts root entities and does not need to fetch associations to count them.

If fetch-joining a collection in a paginated query, the collection-fetch pagination issue still exists. Separating `countQuery` **does not automatically fix** the result query. Use two-step pagination or another projection/fetch plan.

With to-one fetch joins, pagination is generally safer as discussed, though you should still inspect actual queries and maintain stable sorting.

## 16. Use case 14 — Fetch joins in queries with GROUP BY or aggregates

`JOIN FETCH` is meant for queries returning entities and associations that need initialization. It usually does not fit queries returning only aggregate results:

~~~jpql
select c, count(o)
from Customer c
left join c.orders o
group by c
~~~

If the goal is counting orders per customer, there is no need to fetch the entire `orders` collection. Use a DTO:

~~~java
public record CustomerOrderCount(
    Long customerId,
    String customerName,
    Long orderCount
) {
}
~~~

~~~java
List<CustomerOrderCount> counts = em.createQuery(
    "select new com.example.shop.api.CustomerOrderCount(" +
    "c.id, c.displayName, count(o)) " +
    "from Customer c left join c.orders o " +
    "group by c.id, c.displayName",
    CustomerOrderCount.class
).getResultList();
~~~

Putting a collection fetch into an aggregate query can bloat data or violate query semantics. **When the result is a number or summary, return a summary**, rather than hydrating an entire entity graph.

## 17. Use case 15 — Fetching associations across multiple levels

A use case showing an order, its lines, and products can use nested fetching. With Hibernate HQL:

~~~hql
select distinct o
from PurchaseOrder o
left join fetch o.lines line
left join fetch line.product
where o.id = :id
~~~

Alias syntax on fetch joins is a Hibernate HQL extension; do not assume portability across every JPA provider.

An alternative uses Entity Graph:

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

Subgraph<OrderLine> lineGraph =
    graph.addSubgraph("lines");

lineGraph.addAttributeNodes("product");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
~~~

Entity Graph lets you express nested paths without HQL aliases. The provider may execute it using joins or secondary selects; inspect SQL if optimization is needed.

### Do not fetch the entire graph out of habit

If a page only needs customer name, fetching lines and products is over-fetching. Deep fetch depth can produce:

- Wide result sets and many repeated rows.
- Many managed objects in the persistence context.
- High hydration time.
- Risk of Cartesian products if multiple collections exist.
- Difficult pagination and memory control.

Fetch plans should tie to specific use cases, not a shared "load everything" setup.

## 18. Use case 16 — Filtering a collection while needing child results separately

If a use case wants "order lines with active products", you can query `OrderLine` directly:

~~~java
List<OrderLine> lines = em.createQuery(
    "select l from OrderLine l " +
    "join fetch l.product " +
    "where l.order.id = :orderId " +
    "and l.product.active = true",
    OrderLine.class
)
.setParameter("orderId", orderId)
.getResultList();
~~~

The result is matching order lines with their products fetched. There is no need to load all of `PurchaseOrder.lines` and filter in Java.

If you want the root `PurchaseOrder` while displaying only filtered lines, build a DTO containing order info and the matching lines, or query lines separately. Do not attach a filtered subset collection to an entity as if it were the complete collection if domain logic might use it for calculations, deletions, or updates.

## 19. Use case 17 — Multiple to-one associations simultaneously

Fetching multiple to-one associations usually causes far less row multiplication than fetching multiple collections:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o " +
    "left join fetch o.customer " +
    "left join fetch o.createdBy " +
    "left join fetch o.billingAddress " +
    "where o.status = :status",
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.CONFIRMED)
.getResultList();
~~~

Each valid to-one association contributes at most one row per root. Thus, multiple to-one fetch joins are often suitable when a screen needs all of that information.

Still, consider:

- Are the associations truly to-one in both data and constraints?
- Is any cardinality mis-mapped such that `JOIN` multiplies rows?
- Are all those columns necessary for the use case?
- Can nullable associations cause `INNER JOIN` to drop roots unintentionally?
- Could a DTO projection fetch only a few fields?

If actual data contains multiple matching rows on a relationship declared as to-one due to a missing unique constraint, `JOIN` can multiply rows and the ORM may encounter non-unique result errors or anomalous mapping data. To-one mappings must be backed by proper uniqueness in the database.

## 20. Use case 18 — Fetch join with ON conditions

JPQL supports join conditions in appropriate cases; however, **fetch joins are not a good place to construct partially populated associations**.

For example, wanting orders and only order lines with quantity > 1 might be for a report:

~~~java
List<OrderLineSummary> summaries = em.createQuery(
    "select new com.example.shop.api.OrderLineSummary(" +
    "o.id, o.orderCode, l.id, l.quantity) " +
    "from PurchaseOrder o " +
    "join o.lines l " +
    "where l.quantity > 1",
    OrderLineSummary.class
).getResultList();
~~~

This projection clearly shows each result is a matching row. Fetch-joining a collection and adding child `ON`/`WHERE` conditions risks leaving an association partially initialized and causing confusion about domain state.

In portable JPQL, fetch joins have syntax restrictions; certain aliases/`ON` conditions on fetch joins are only supported as HQL extensions. When a query needs complex association predicates, consider a regular join, `EXISTS`, or a DTO.

## 21. Use case 19 — JOIN FETCH with DISTINCT and ordering

When fetching a collection, the root may repeat in SQL. Example:

~~~jpql
select distinct o
from PurchaseOrder o
left join fetch o.lines
order by o.createdAt desc
~~~

Keep in mind:

- `DISTINCT` is JPQL result-level semantics.
- Hibernate 6 automatically removes duplicate root entities arising from fetch joins in many cases.
- SQL `DISTINCT` may not reduce rows if child columns differ.
- `ORDER BY o.createdAt` sorts SQL rows, though when one root has multiple children, repeated root rows share the same `createdAt`.
- If you need ordering inside the root's collection, mapping `@OrderBy` or `@OrderColumn` solves a different problem from sorting the root list.

For pagination, add a unique tie-breaker like `o.id` for stable ordering. For collection fetches, prefer two-phase pagination over relying on `DISTINCT`.

## 22. Use case 20 — Batch fetching when you do not want a JOIN

`JOIN FETCH` is not the only way to curb N+1. Hibernate supports **batch fetching** to combine multiple lazy references/collections into batched queries.

Hibernate-specific example:

~~~java
import org.hibernate.annotations.BatchSize;

@Entity
public class PurchaseOrder {
    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    @BatchSize(size = 32)
    private Customer customer;
}
~~~

Or a version-appropriate default setting:

~~~properties
hibernate.default_batch_fetch_size=32
~~~

When accessing some proxies/collections, Hibernate can load multiple IDs in one query using `IN` instead of one query per association. Batch fetching helps when:

- The root list is large and associations are accessed selectively.
- You want to keep the root query simple and avoid overly wide join result sets.
- Multiple collections/associations are unsuitable to fetch simultaneously.
- Not all associations are needed upfront.

`@BatchSize` and `hibernate.default_batch_fetch_size` are Hibernate-specific features, not standard JPA. Batch sizes must be measured against data size, bind parameter limits, and your database.

## 23. Use case 21 — Hibernate SUBSELECT fetching

Hibernate provides `FetchMode.SUBSELECT` for certain collections:

~~~java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines;
~~~

After loading a group of `PurchaseOrder`s and accessing a collection, Hibernate can use a subselect based on the original root query to load collections for that group of related entities, rather than one query per root.

This is a Hibernate extension. It is not a `JOIN FETCH` and does not guarantee a single SQL statement for the entire graph. Consider the initial root query, entity count in the persistence context, and whether subselect might load more children than the use case needs.

## 24. Use case 22 — Entity Graph or JOIN FETCH?

Both mechanisms often serve similar goals while differing in expression.

**JOIN FETCH in JPQL:**

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o " +
    "left join fetch o.customer",
    PurchaseOrder.class
).getResultList();
~~~

**Entity Graph:**

~~~java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);

graph.addAttributeNodes("customer");

List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o",
    PurchaseOrder.class
)
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
~~~

| Criterion | JOIN FETCH | Entity Graph |
| --- | --- | --- |
| Where fetch plan is declared | Directly inside JPQL/HQL | Separated via graph metadata |
| Filtering / sorting | Same query, flexible | Query still declared separately |
| Reusability | May have to repeat fetch paths | Graphs can be named and reused |
| Specific SQL | Usually expresses joins explicitly | Provider chooses strategy to satisfy graph |
| Portability | Standard JPQL fetch join; HQL has extensions | Standard JPA API |
| Collection pagination | Similar issues | Does not auto-solve if provider uses collection join |
| DTO projection | No fetch join needed | Entity graph applies to entity loads, does not replace DTO queries |

Neither option is always faster. If you need explicit control over a specific query, `JOIN FETCH` is clear. If you want to decouple the fetch plan from queries or reuse one graph across places, Entity Graph is useful.

## 25. Use case 23 — No entity graph needed: use a projection

For example, a statistics page only needs:

- Order code.
- Customer name.
- Total order lines.
- Total amount.

Do not fetch full orders, lines, and products when only a summary is needed. Use an aggregate projection:

~~~java
public record OrderSummary(
    Long orderId,
    String orderCode,
    String customerName,
    Long lineCount,
    BigDecimal total
) {
}
~~~

~~~java
List<OrderSummary> result = em.createQuery(
    "select new com.example.shop.api.OrderSummary(" +
    "o.id, o.orderCode, c.displayName, " +
    "count(l), sum(l.quantity * l.unitPrice)) " +
    "from PurchaseOrder o " +
    "left join o.customer c " +
    "left join o.lines l " +
    "group by o.id, o.orderCode, c.displayName",
    OrderSummary.class
).getResultList();
~~~

In this example, you may need to align the `count` return type with the provider/constructor (JPQL `count` is typically `Long`) and the result type of `sum`. With multi-level collections, aggregates can multiply rows if another collection is joined; split into subqueries or separate queries when needed.

Projections avoid hydrating an entity graph and return the exact data shape the UI needs. They do not participate in dirty checking like managed entities.

## 26. Use case 24 — JOIN FETCH in paginated queries with Spring Data

With Spring Data JPA, a to-one fetch example:

~~~java
@Query(
    value = "select o from PurchaseOrder o " +
            "left join fetch o.customer " +
            "where o.status = :status",
    countQuery = "select count(o) from PurchaseOrder o " +
                 "where o.status = :status"
)
Page<PurchaseOrder> findPageWithCustomer(
    OrderStatus status,
    Pageable pageable
);
~~~

The count query does not need to fetch `customer` because its goal is just counting matching roots. To-one fetches are generally more pagination-friendly than collections.

For collection fetches, avoid applying the same `Page` query pattern mechanically. Paginate root IDs first and then fetch collections by ID as in section 11, or return a paginated DTO/projection directly.

A repository method can return `Slice` when total count is unneeded; however, `Slice` does not solve pagination over collection fetches. You still must ensure limits apply to roots rather than multiplied join rows.

## 27. Use case 25 — Loading a multi-level association without loading a collection

Suppose an order detail page only needs:

- Order.
- Customer.
- Total amount.
- No list of order lines needed.

Avoid writing:

~~~hql
select distinct o
from PurchaseOrder o
left join fetch o.customer
left join fetch o.lines
left join fetch o.lines.product
where o.id = :id
~~~

just to get the customer. Unnecessarily fetching `lines` and `product` inflates the SQL result set and managed entity count.

Use a to-one fetch:

~~~jpql
select o
from PurchaseOrder o
left join fetch o.customer
where o.id = :id
~~~

Or a projection if only a few scalars are needed. **The closer the fetch plan fits the use case, the less data is transferred and hydrated.**

## 28. Use case 26 — LazyInitializationException and service boundaries

A controller receives an entity from a service, then accesses an association after the transaction closes:

~~~java
PurchaseOrder order = orderService.findOrder(orderId);
return order.getLines().stream()
    .map(line -> line.getProduct().getName())
    .toList();
~~~

If the service returns a detached entity with uninitialized collections/proxies, the controller can hit `LazyInitializationException`.

One solution is fetching the needed graph inside the service transaction and converting to a DTO:

~~~java
@Transactional(readOnly = true)
public OrderDetailDto getDetail(Long id) {
    PurchaseOrder order = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "left join fetch o.customer " +
        "left join fetch o.lines line " +
        "left join fetch line.product " +
        "where o.id = :id",
        PurchaseOrder.class
    )
    .setParameter("id", id)
    .getSingleResult();

    return OrderDetailDto.from(order);
}
~~~

This example uses Hibernate HQL fetch-join aliases for nested associations. `OrderDetailDto.from` is an illustrative mapper. In practice, if portable JPQL is needed, use Entity Graph or a projection query. If there are multiple collections, avoid combining them all into a single fetch join.

Do not rely on Open Session in View to mask unclear fetch plans; that can cause SQL to execute during serialization and make N+1 hard to predict.

## 29. Use case 27 — Interaction between fetch joins and locks

JPA allows queries with lock modes:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    "select o from PurchaseOrder o " +
    "left join fetch o.customer " +
    "where o.status = :status",
    PurchaseOrder.class
)
.setParameter("status", OrderStatus.OPEN)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getResultList();
~~~

The lock mode is applied per JPA/provider semantics; whether joined rows are locked and how SQL is generated depends on dialect and database. Do not assume a fetch join means all associations are locked identically to the root.

If you specifically need to lock `customer` or `order lines`, identify which entities/rows must be locked and run appropriate lock queries. The transaction must stay active for as long as the lock needs to be held.

## 30. Use case 28 — Fetch joins and duplicate data from mappings

A relationship is declared `@OneToOne` or `@ManyToOne`, yet the FK column in the database is not unique / does not enforce the declared cardinality. When joining, one root can match multiple child rows, causing unexpected row multiplication.

To-one mappings should have matching constraints:

~~~sql
ALTER TABLE customer_profiles
ADD CONSTRAINT uq_customer_profile_customer
UNIQUE (customer_id);
~~~

If actual data is one-to-many, map `@OneToMany` instead of declaring a to-one to mask the structure. `JOIN FETCH` merely exposes the cardinality mismatch; it does not fix data or constraints.

## 31. Rules for aliases in JPQL fetch joins

In standard JPQL, fetch join syntax is restricted and **does not allow an identification variable on a fetched association in the extended HQL manner**. Portable example:

~~~jpql
select o
from PurchaseOrder o
left join fetch o.customer
~~~

For nested fetches, many Hibernate projects use HQL aliases:

~~~hql
select o
from PurchaseOrder o
left join fetch o.lines line
left join fetch line.product
~~~

The second snippet is a Hibernate HQL extension; when targeting other providers, check the JPQL grammar/provider support and consider Entity Graph. Do not copy HQL aliases into portable projects without verifying.

## 32. Common errors and resolutions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Still seeing N+1 after regular `JOIN` | `JOIN` is not `JOIN FETCH` | Use fetch join or Entity Graph |
| Orders without customers vanish | Used `INNER JOIN FETCH` | Use `LEFT JOIN FETCH` if roots must be kept |
| Collection has incomplete data after filtering | Filtered fetched association directly | Use `EXISTS` to filter roots or DTO for subsets |
| Root entity repeats in results | Collection join produces multiple SQL rows | Understand provider/version, use `DISTINCT` when semantically needed |
| Pagination returns fewer roots or loads huge rows | Collection fetch join with `LIMIT`/`OFFSET` | Two-phase pagination or projection |
| Hibernate warns about in-memory pagination | Fetching collection while paginating | Enable fail-on-pagination and fix query |
| `MultipleBagFetchException` | Fetching multiple bags simultaneously | Split queries, batch/subselect; check collection mapping |
| Huge result set | Cartesian product across multiple collections | Do not fetch-join all collections at once |
| `LazyInitializationException` in controller | Unloaded association after context closed | Fetch in service and return DTO |
| `EAGER` still emits multiple `SELECT`s | `EAGER` does not guarantee one `JOIN` | Design explicit query/fetch plan |
| HQL works yet other provider fails | Used non-portable aliases/extensions | Standard JPQL or Entity Graph |
| Count query fails / miscounts | Copied collection fetch join into count | Count roots separately without fetch |
| Aggregate sums inflated | Joining multiple collections duplicates aggregate | Query aggregates separately / subquery / projection |
| To-one entity returns multiple results | DB does not enforce unique cardinality | Fix mapping and constraints |
| SQL too wide even though UI needs a few fields | Over-fetching entity graph | DTO projection |
| Fetch join lock does not lock desired rows | Confusing join fetch with lock propagation | Identify rows/entities to lock and check dialect |

## 33. Process for choosing JOIN FETCH

~~~mermaid
flowchart TD
    A["What related data does the use case need?"] --> B{"Only a few columns for display / aggregation?"}
    B -- "Yes" --> C["DTO/projection and regular JOIN"]
    B -- "No" --> D{"Need to-one association?"}
    D -- "Yes" --> E["JOIN FETCH to-one; choose INNER/LEFT by null semantics"]
    D -- "No" --> F{"Need one to-many collection?"}
    F -- "Yes" --> G{"Paginating roots?"}
    G -- "No" --> H["JOIN FETCH collection if cardinality is reasonable"]
    G -- "Yes" --> I["Paginate IDs first, fetch collection afterwards"]
    F -- "No / multiple collections" --> J["Entity Graph, batch/subselect, or split queries"]
    E --> K["Inspect SQL, cardinality, transaction"]
    H --> K
    I --> K
    J --> K
    C --> K
~~~

The diagram is a decision guide, not a rigid rule for every query. Consider row counts, collection sizes, data requirements, and pagination needs of the real use case.

## 34. Scenario exercises

**Exercise 1 — Order list needing customer names.** Querying `PurchaseOrder` and calling `getCustomer().getDisplayName()` causes N+1. Suitable fix?

**Answer:** Use `join fetch o.customer` or an Entity Graph containing `customer`. If only order code and customer name are needed, consider a DTO projection.

**Exercise 2 — Orders that may lack customers.** Using `join fetch o.customer` makes orders without a customer disappear. Why?

**Answer:** `INNER JOIN` drops roots lacking a matching association. Use `left join fetch` if all orders must be retained.

**Exercise 3 — One order with multiple lines.** Collection `JOIN FETCH` produces multiple SQL rows for the same order. Does Hibernate create multiple distinct `PurchaseOrder` entities?

**Answer:** No. One root entity is hydrated from the joined rows and its collection is assembled. Duplicate result semantics depend on provider/version; Hibernate 6 automatically removes many duplicate roots from fetch joins.

**Exercise 4 — Paginating 20 orders with lines.** Should `setMaxResults(20)` be applied directly to a collection fetch join?

**Answer:** No. SQL results are multiplied by line counts. Fetch a page of root IDs first, then fetch the collection by IDs in a second query.

**Exercise 5 — Fetching two collections simultaneously.** An order has 8 lines and 6 notes. How many row combinations can the result set produce?

**Answer:** Up to 8 × 6 = 48 rows for that single root. Split queries or use appropriate batching/subselect/graphs.

**Exercise 6 — Filtering orders with a product yet needing all lines.** Should you filter the fetched collection alias directly?

**Answer:** Use `EXISTS`/regular join to filter roots and fetch-join the full collection. If only matching lines are wanted, query `OrderLine` or a separate DTO.

**Exercise 7 — Report page needing only total amount.** Should the entire `lines` collection be fetched?

**Answer:** Unnecessary. Use a database `SUM`/aggregate projection.

**Exercise 8 — Nested fetch works on Hibernate yet fails on another provider.** Possible cause?

**Answer:** HQL aliases on fetch joins can be a Hibernate extension, not portable JPQL. Use Entity Graph or appropriate standard syntax.

**Exercise 9 — INNER vs. LEFT JOIN FETCH.** What criterion governs the choice?

**Answer:** Whether you want to retain the root entity when the association is null/absent, not merely performance.

**Exercise 10 — EAGER and Cascade ALL.** How are the two related?

**Answer:** `EAGER` is a fetch requirement; `CascadeType.ALL` propagates `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, and `DETACH`. They solve two different problems.

**Exercise 11 — Count query in Page.** Should a collection be fetch-joined in `select count(o)`?

**Answer:** No. A count query counts roots and does not need to fetch associations; use a separate count query.

**Exercise 12 — Controller accessing a collection after transaction close.** How to handle?

**Answer:** Fetch the needed associations within the service transaction and convert to a DTO; do not rely on lazy proxies outside the persistence context.

## 35. Strategy selection table by use case

| Use case | Strategy to consider | Reason |
| --- | --- | --- |
| Order list needing customer name | To-one `JOIN FETCH` | Avoids lazy query per order |
| Order detail needing customer | `JOIN FETCH` or Entity Graph | Fetches association immediately |
| Order detail needing lines and product | HQL nested fetch join or Entity Graph | Loads needed graph |
| Order may lack customer | `LEFT JOIN FETCH` | Keeps root when association is null |
| Want only orders with customer | `INNER JOIN FETCH` | Filters roots by mandatory association |
| Filter root by child yet load full collection | `EXISTS` + collection fetch | Avoids loading partially filtered collection |
| Root page with to-one | To-one fetch join + pagination | Cardinality usually does not multiply roots |
| Root page with collection | Two-phase pagination | Limits roots first |
| Multiple to-many collections | Split queries, batch/subselect | Avoids Cartesian product / MultipleBag |
| Very large collection | Projection, separate child query, aggregate | Avoids hydrating full graph |
| Summary report | DTO projection + aggregate | Fetches only needed data |
| Many scattered lazy association accesses | Batch fetching | Groups loading into batches |
| API needing graph after transaction | Fetch in service + DTO | Avoids lazy initialization errors |
| Need reusable fetch plan | Entity Graph | Decouples query from graph |
| Need explicit SQL control | `JOIN FETCH` in JPQL/HQL | Clear fetch paths |

## 36. Principles to remember

1. **Regular `JOIN` is not `JOIN FETCH`.** `JOIN` may only serve conditions; `JOIN FETCH` requests loading the association with the root entity.
2. **Choose `INNER` or `LEFT` based on data semantics.** `INNER` drops roots without associations; `LEFT` preserves them.
3. **Fetching to-one is usually a favorable case.** It typically does not multiply roots like to-many collections, making it suitable for lists needing a few mandatory associations.
4. **Fetching collections increases SQL row count.** Roots can repeat in SQL result sets even while the persistence context manages one entity identity.
5. **Do not paginate collection fetch joins directly.** Paginating root IDs first and fetching collections by ID is clearer.
6. **Avoid fetching multiple collections in one query.** Cartesian products and `MultipleBagFetchException` can make queries very expensive.
7. **Do not filter a fetched collection if you need the full collection.** Filter roots with `EXISTS`/regular joins; use DTOs or separate child queries for subsets.
8. **`EAGER` does not guarantee one SQL statement.** Explicit fetch plans decide what data to retrieve for a use case.
9. **Entity Graph, batch fetching, and subselect are complementary options.** Not every association should use `JOIN FETCH`.
10. **DTO projections fit screens/reports needing only a few columns.** No need to hydrate an entity graph if entity behavior is unused.
11. **Fetch within an appropriate transaction and return DTOs across service/API boundaries.** Prevent serializers from triggering lazy queries.
12. **Read the SQL and measure on real data.** Collection sizes, indexes, caching, dialect, and Hibernate version all affect outcomes.

Start from the question **which related data does the use case genuinely need**, then choose `JOIN FETCH`, Entity Graph, batch fetching, or projection. Fetching the right associations eliminates N+1 and keeps the object graph ready in the persistence context; over-fetching inflates result sets, breaks pagination, and raises hydration overhead.
