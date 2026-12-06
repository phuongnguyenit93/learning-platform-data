# Fetching Multiple Collections, Cartesian Products, and Bag Limitations

In Hibernate, loading an entity together with its relationships using `JOIN FETCH` can reduce query counts. However, when an entity has **multiple multi-row collection relationships** such as `@OneToMany` or `@ManyToMany`, fetch-joining all of them in a single SQL statement can create a **Cartesian product**: every element of the first collection combines with every element of the second collection in the SQL result.

Beyond multiplied data overhead, Hibernate also has a specific limitation for collections with **bag** semantics. If a query attempts to fetch multiple bags simultaneously, Hibernate may throw `MultipleBagFetchException` because it cannot safely reconstruct bags from cross-multiplied result rows.

Three distinct issues must be understood:

- **Cartesian product** is a consequence of SQL `JOIN` structure, causing result row counts to grow as the product of collection element counts.
- **Duplicate root rows** means the same root entity appears across multiple SQL rows because each row describes one combination of related elements.
- **`MultipleBagFetchException`** is a Hibernate limitation when simultaneously fetching multiple collections with bag semantics; it is not merely an SQL syntax error or data bug.

This lesson explains how Hibernate fetches multiple collections, why row counts grow rapidly, how bags differ from `List`/`Set`, when the error occurs, and how to organize fetch plans using multiple queries, batch fetching, subselect, entity graphs, or projections.

## 1. Example: an Order with multiple collections

Suppose a sales system has `Order`, where each order has multiple order lines and multiple shipping tags:

~~~java
@Entity
@Table(name = "orders")
public class Order {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    @ManyToMany(fetch = FetchType.LAZY)
    @JoinTable(
        name = "order_tags",
        joinColumns = @JoinColumn(name = "order_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id")
    )
    private List<Tag> tags = new ArrayList<>();

    // Other attributes and methods.
}
~~~

An `Order` may have 3 `OrderLine`s and 2 `Tag`s. Both collections have independent lifecycles, yet are accessed through the same root entity.

If the application needs to read the `Order`, all `lines`, and all `tags`, a tempting query is:

~~~java
List<Order> orders = em.createQuery("""
    SELECT o
    FROM Order o
    LEFT JOIN FETCH o.lines
    LEFT JOIN FETCH o.tags
    WHERE o.id = :id
    """, Order.class)
    .setParameter("id", orderId)
    .getResultList();
~~~

Conceptually, the query wants to retrieve everything in one trip to the database. Yet when both relationships are to-many, the SQL result does not have a single row for `Order`.

If `Order` has:

- 3 order lines: L1, L2, L3.
- 2 tags: T1, T2.

The `JOIN` produces these combinations:

| Order | OrderLine | Tag |
| --- | --- | --- |
| O1 | L1 | T1 |
| O1 | L1 | T2 |
| O1 | L2 | T1 |
| O1 | L2 | T2 |
| O1 | L3 | T1 |
| O1 | L3 | T2 |

Just one `Order` produces **3 × 2 = 6 SQL rows**. If there are 10 `Order`s, each with 5 lines and 4 tags, the result can hold up to 10 × 5 × 4 = 200 rows, before even accounting for empty collections or other `JOIN` conditions.

## 2. Why does a Cartesian product appear?

An equivalent SQL statement conceptually:

~~~sql
SELECT
    o.id,
    l.id AS line_id,
    t.id AS tag_id
FROM orders o
LEFT JOIN order_lines l
    ON l.order_id = o.id
LEFT JOIN order_tags ot
    ON ot.order_id = o.id
LEFT JOIN tags t
    ON t.id = ot.tag_id
WHERE o.id = ?;
~~~

Every `OrderLine` of an `Order` pairs with every tag association of that same `Order`. If the first collection has `m` elements and the second has `n`, the number of combinations can reach:

\[
m \times n
\]

With `k` to-many collections of sizes \(n_1, n_2, \dots, n_k\), the full-case combination count grows roughly as:

\[
n_1 \times n_2 \times \cdots \times n_k
\]

With `LEFT JOIN`, if a collection is empty, that collection's contribution is typically one null-extended row for the root; you can visualize rows per root as:

\[
\prod_{i=1}^{k} \max(1, n_i)
\]

This is an estimation model to understand growth, not a formula replacing execution plan analysis for any SQL query.

### 2.1. Many SQL rows do not mean many Order entities

The SQL result repeats `Order` columns because each row describes one line/tag combination. Hibernate uses identifier columns and mappings to assemble the object graph.

For instance, the six rows above still represent **one `Order`**, three `OrderLine`s, and two `Tag`s. However, the database still has to generate and transmit six rows; Hibernate still has to read and process duplicate data.

### 2.2. Repeated data increases costs

When fetching multiple collections in one query, the cost is not just row count:

- `Order` columns repeat on every combination.
- Each `OrderLine`'s columns repeat as many times as there are `Tag`s.
- Each `Tag`'s columns repeat as many times as there are `OrderLine`s.
- The database must perform joins and build a large result set.
- JDBC must transfer more data over the network.
- Hibernate must parse rows and assemble collections.
- Memory and processing time grow even though actual entity count does not grow proportionally.

Thus, "one query" is not synonymous with "less data" or "faster". One huge query can cost more than two or three smaller queries with lean results.

### 2.3. The larger the collections, the more dangerous the product

For example, an `Order` with 40 lines and 15 tags:

\[
40 \times 15 = 600
\]

A single `Order` can produce 600 SQL rows. With 100 similar `Order`s, row count can hit 60,000. Root entities remain just 100; most of the result set is duplicate data representing combinations.

Adding a third collection, such as audit events with 12 elements, pushes combinations up to:

\[
40 \times 15 \times 12 = 7\,200
\]

This is why you must design fetch plans per use case instead of fetching every relationship just because you can.

## 3. Duplicate roots and DISTINCT

A to-many fetch join can return multiple SQL rows for the same root:

~~~java
SELECT o
FROM Order o
JOIN FETCH o.lines
~~~

At the SQL relational level, each `Order` repeats by its number of lines. Distinguish:

1. **SQL rows**: physical rows returned by the database.
2. **Entity identity**: an `Order` has one persistent identity.
3. **Java result list**: the entity list returned by the JPA provider to the application.

Hibernate merges rows by entity identity when assembling results. Whether duplicate roots are deduplicated in the returned list also depends on the Hibernate version.

### 3.1. DISTINCT in JPQL

You can write:

~~~java
List<Order> orders = em.createQuery("""
    SELECT DISTINCT o
    FROM Order o
    LEFT JOIN FETCH o.lines
    WHERE o.id = :id
    """, Order.class)
    .setParameter("id", orderId)
    .getResultList();
~~~

`DISTINCT` expresses that the application wants non-duplicate root entities in the logical result. In Hibernate versions prior to 6, it was commonly used in JPQL fetch joins to eliminate duplicate root results.

Starting in Hibernate 6, duplicate root entities arising from join fetches are automatically deduplicated from entity results in many cases, so `DISTINCT` is no longer always needed solely for root deduplication. Check your project's exact Hibernate version and query type.

### 3.2. DISTINCT does not eliminate the Cartesian product

Even when using:

~~~sql
SELECT DISTINCT o.id, l.id, t.id
...
~~~

the `(o.id, l.id, t.id)` combinations are still distinct. The database cannot collapse them into a single row because each row contains a different line or tag.

Therefore:

- `DISTINCT` can ensure non-duplicate root results per query/provider semantics.
- It **does not turn two collections into two independent columns**.
- It does not eliminate the line/tag combinations required in the result set.
- It does not solve `MultipleBagFetchException`.

Do not use `DISTINCT` as a root cure for Cartesian products.

## 4. What is a Bag in Hibernate?

In Hibernate, a **bag** is a collection semantics type: an unordered collection that can contain duplicate elements. A `List` mapped without a position column is usually handled by Hibernate as a bag.

Example:

~~~java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
~~~

Without `@OrderColumn`, Hibernate has no persistent position column to track element order in the `List`. The collection can be treated with bag semantics.

A bag differs from:

- **Set**: disallows duplicate elements per `equals`/`hashCode` contract.
- **Indexed List**: has persistent ordering/positions stored via `@OrderColumn`.
- **Sorted collection**: can be sorted via a comparator or attribute depending on mapping.

### 4.1. List does not automatically have persistent ordering

~~~java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
~~~

Declaring the Java type `List` does not mean element positions are persistently stored in the database. Without `@OrderColumn`, you cannot rely on persistent positional ordering.

You can use `@OrderBy`:

~~~java
@OneToMany(mappedBy = "order")
@OrderBy("createdAt ASC")
private List<OrderLine> lines;
~~~

`@OrderBy` asks to sort results by an attribute upon loading. It **does not store index positions** of elements like `@OrderColumn`; the collection can still have bag semantics in Hibernate.

### 4.2. Indexed List with @OrderColumn

If positional order is business data needing persistence:

~~~java
@OneToMany(mappedBy = "order")
@OrderColumn(name = "line_position")
private List<OrderLine> lines = new ArrayList<>();
~~~

Hibernate can store each element's index in the `line_position` column. This has different semantics from a pure bag; inserting/removing/moving elements can cause Hibernate to update position values.

`@OrderColumn` can prevent a collection from being classified as a bag in certain mappings, yet **does not eliminate the Cartesian product** when fetch-joining multiple collections. Nor should it be added solely to avoid an exception if ordering has no business meaning.

### 4.3. Set has different semantics

~~~java
@ManyToMany
private Set<Tag> tags = new HashSet<>();
~~~

`Set` expresses that each element appears only once per `equals()`/`hashCode()`. Hibernate can use `Set` semantics to assemble collections when joined rows repeat.

However, changing `List` to `Set` has consequences:

- Loses the ability to represent duplicate elements.
- Does not guarantee ordering like `List`.
- Entity `equals()`/`hashCode()` must be designed carefully, especially with generated IDs and proxies.
- Does not eliminate Cartesian rows in SQL.

**Do not switch `List` to `Set` merely to make an exception vanish** if the domain truly needs ordering or allows duplicate elements.

## 5. What is MultipleBagFetchException?

Hibernate defines the exception:

~~~java
org.hibernate.loader.MultipleBagFetchException
~~~

This exception can occur when a query tries to fetch multiple collections classified by Hibernate as bags simultaneously, typically via multiple `JOIN FETCH` clauses for to-many relationships.

Example:

~~~java
@Entity
public class Order {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();

    @ManyToMany
    private List<Tag> tags = new ArrayList<>();
}
~~~

Query:

~~~java
List<Order> result = em.createQuery("""
    SELECT o
    FROM Order o
    LEFT JOIN FETCH o.lines
    LEFT JOIN FETCH o.tags
    WHERE o.id = :id
    """, Order.class)
    .setParameter("id", id)
    .getResultList();
~~~

If both `lines` and `tags` are bags, Hibernate may throw `MultipleBagFetchException`.

### 5.1. Why can't Hibernate simply assemble two bags?

A bag allows duplicate elements and has no persistent index. When two bags are joined simultaneously, an SQL row holds one combination of elements from each bag.

For example, one line L1 combined with two tags T1 and T2 produces two rows:

| Order | Line | Tag |
| --- | --- | --- |
| O1 | L1 | T1 |
| O1 | L1 | T2 |

Looking only at these rows, a bag can legitimately contain duplicate elements per its semantics. Hibernate cannot always infer with certainty whether L1 is one element of the bag or whether occurrences must be kept as independent duplicates. Likewise, tags can repeat per line.

Hibernate rejects certain multi-bag fetch plans rather than assembling collections with a risk of corrupting semantics. The exception is **a limitation at the Hibernate mapping/query-plan layer**, not an error caused by database inability to `JOIN`.

### 5.2. The error does not mean all multi-collection fetches are forbidden

Distinguish:

- Fetching one bag: usually valid.
- Fetching multiple collections where only one is a bag and the rest have other semantics: may be accepted by Hibernate depending on mapping/query/version.
- Fetching multiple bags concurrently: can trigger `MultipleBagFetchException`.
- Fetching multiple `Set`s or indexed `List`s: may avoid this exception yet still produce Cartesian products and heavy cost.

Thus, dodging the exception **does not prove the fetch plan is good**.

### 5.3. This is a Hibernate-specific exception

`MultipleBagFetchException` is not a standard Jakarta Persistence exception. Under another provider, behavior may differ. Yet if your project uses Hibernate, this is a constraint queries must be designed to avoid.

Do not rely on a workaround that merely happens to run on one provider version without understanding collection semantics and SQL cost.

## 6. Workaround not to apply mechanically: changing List to Set

A common suggestion upon hitting the exception is changing:

~~~java
private List<OrderLine> lines;
private List<Tag> tags;
~~~

to:

~~~java
private Set<OrderLine> lines = new HashSet<>();
private Set<Tag> tags = new HashSet<>();
~~~

This can stop the mapping from having two bags and make Hibernate accept the fetch join. However, it is not a universal solution.

### 6.1. Set changes the data model in Java

If business rules allow two identical associations or require ordering, `Set` no longer models the data accurately. Some collections can contain legitimate duplicate associations or need user-defined ordering.

### 6.2. Set requires stable equals/hashCode

If an entity uses generated IDs and is placed into a `HashSet` before the ID is assigned, a changing hash code after persist can break collection behavior. Equality with Hibernate proxies also demands careful design.

Do not hurriedly change `equals`/`hashCode` just to make a fetch-join query run.

### 6.3. The Cartesian product still exists

Even when Hibernate does not throw `MultipleBagFetchException`, SQL still combines the collections:

\[
\text{rows per root} \approx |lines| \times |tags|
\]

When collections are large, the result set can be very expensive. Switching to `Set` only bypasses a bag-assembly restriction; it does not fix the cause of data multiplication.

## 7. @OrderColumn is not a universal cure either

Another approach adds:

~~~java
@OneToMany(mappedBy = "order")
@OrderColumn(name = "line_position")
private List<OrderLine> lines;

@ManyToMany
@OrderColumn(name = "tag_position")
private List<Tag> tags;
~~~

An index column gives the collection positional semantics rather than pure bag semantics in eligible mappings. However, check validity for the specific mapping, DDL, and Hibernate version support.

Consequences:

- The database must store positions.
- Reordering the collection can trigger many `UPDATE`s.
- Inserting/deleting in the middle of the list can shift indices.
- Order becomes part of persistent state.
- Fetch-joining multiple collections still creates a Cartesian product.

Use `@OrderColumn` only when ordering is genuinely domain data, such as workflow step sequence or user-ordered line positions.

## 8. Good strategy: split into multiple fetch queries

A common, easily controlled approach is **fetching each collection in a separate query**, within the same persistence context.

First load `Order` and `lines`:

~~~java
List<Order> orders = em.createQuery("""
    SELECT DISTINCT o
    FROM Order o
    LEFT JOIN FETCH o.lines
    WHERE o.id IN :ids
    """, Order.class)
    .setParameter("ids", orderIds)
    .getResultList();
~~~

Then load `tags` for the corresponding `Order`s:

~~~java
em.createQuery("""
    SELECT DISTINCT o
    FROM Order o
    LEFT JOIN FETCH o.tags
    WHERE o.id IN :ids
    """, Order.class)
    .setParameter("ids", orderIds)
    .getResultList();
~~~

Because both queries run in **the same persistence context**, Hibernate uses its identity map to return the same managed `Order` instances. The second query can initialize the `tags` collection on the `Order`s already loaded by the first query; the already-initialized `lines` stay in the persistence context.

Keep the transaction/context alive across both queries. Do not split across two independent `EntityManager`s expecting the object graph to merge automatically.

### 8.1. Why can two queries transfer less data?

For an `Order` with 40 lines and 15 tags:

- One query joining both: roughly 40 × 15 = 600 rows.
- Query fetching `lines`: roughly 40 rows.
- Query fetching `tags`: roughly 15 rows.
- Total across two queries: roughly 55 rows, before root/null rows and overhead.

Round-trips rise from one to two, yet total rows and repeated columns drop dramatically. With fast internal networks and relatively large collections, two queries often outperform one very wide Cartesian result set.

### 8.2. Be careful with large ID lists

`WHERE o.id IN :ids` fits moderately sized ID lists. With thousands or tens of thousands of IDs, you can hit database bind parameter limits, overly long SQL, or high parse costs.

Solutions include chunking, paging by root IDs, batch fetching, or redesigning the query. Never stuff an unbounded ID list into a single `IN` clause.

### 8.3. DISTINCT and Hibernate 6

In the example, `DISTINCT` clarifies unique-root intent and stays compatible with older Hibernate versions. Hibernate 6 already automatically removes duplicate root entities caused by fetch joins from entity results in many cases; depending on version and query, `DISTINCT` may not be needed solely for that purpose. Either way, two separate queries still avoid cross-joining two collections.

## 9. Batch fetching: loading collections in batches

Hibernate can load lazy collections in batches rather than one query per owner.

Using the Hibernate annotation:

~~~java
import org.hibernate.annotations.BatchSize;

@Entity
public class Order {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    @BatchSize(size = 32)
    private List<OrderLine> lines = new ArrayList<>();
}
~~~

Or global default configuration:

~~~properties
hibernate.default_batch_fetch_size=32
~~~

When the application accesses collections on several `Order`s in the persistence context, Hibernate can group multiple owner IDs into a `SELECT` with an `IN` predicate to initialize collections in batches.

### 9.1. Batch fetching vs. join fetching

- Join fetching generally retrieves root and collection in the same SQL.
- Batch fetching loads collections in one or more separate `SELECT`s.
- Batch fetching avoids combining multiple to-many collections into a Cartesian product.
- Batch fetching still adds round-trips, yet usually cuts down N+1 queries.

For instance, with 100 `Order`s each having `lines`, without batching, accessing `order.getLines()` can issue one separate query per `Order`. Batch size 32 can reduce `lines` loading queries down to a few groups, depending on access pattern and pending owner count.

### 9.2. Batching does not guarantee strictly one query

Batch size is a group cap, not a promise that all collections load in one SQL statement. Actual results depend on owner count, already-initialized collections, association type, dialect, parameter limits, and how the application accesses them.

### 9.3. Batch fetching does not load collections eagerly

If a collection remains lazy and the application does not access it, Hibernate does not load it just because `@BatchSize` is present. Batch fetching is a strategy used when an association needs initialization, not global `EAGER`.

## 10. Subselect fetching

Hibernate also supports `FetchMode.SUBSELECT` for collections:

~~~java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<OrderLine> lines = new ArrayList<>();
~~~

When a group of owners is loaded in a persistence context and one collection of that role is initialized, Hibernate can use a subselect based on the initial owner query to load collections for that group.

### 10.1. Subselect vs. batch

| Strategy | How it loads | Characteristics |
| --- | --- | --- |
| `JOIN FETCH` | `JOIN`s root and collection in one SQL | Can multiply rows by collection size |
| Batch fetching | `SELECT`s collections for a batch of owner IDs | Groups owners into batches |
| `SUBSELECT` | `SELECT`s collections for the owner group based on prior owner query | Can load collections for the whole group in one secondary query |
| Lazy per owner | Separate `SELECT` when each collection is accessed | Risks N+1 |

`FetchMode.SUBSELECT` is a Hibernate extension, not a standard JPA annotation. Measure actual queries and understand the loaded owner scope to avoid an overly broad subselect.

### 10.2. Do not enable SUBSELECT for every collection

An initial owner query can return many entities. When a collection is accessed, subselect can load data for that entire group even when the screen needs only a fraction. Choose strategies based on use cases and dataset sizes.

## 11. EntityGraph is not a guarantee against Cartesian products

JPA `EntityGraph` allows describing associations to fetch:

~~~java
@EntityGraph(attributePaths = {"lines", "tags"})
@Query("select o from Order o where o.id = :id")
Optional<Order> findDetailedById(@Param("id") Long id);
~~~

`EntityGraph` is helpful because it separates the fetch plan from JPQL. However, **it does not guarantee the provider will load the associations using multiple separate `SELECT`s**. Hibernate may choose `JOIN` or other strategies depending on mapping, query, and version.

If an `EntityGraph` requests multiple to-many associations simultaneously, you still need to inspect SQL and check for `MultipleBagFetchException` / Cartesian products. `EntityGraph` is not an automatic bypass for bag limitations.

### 11.1. Use graphs per screen/use case

Instead of one giant graph holding every association:

- List screens load only `Order` and `customer`.
- Detail screens load `lines`.
- Tagging screens load `tags`.
- Reports retrieve only needed columns via projections.

The closer a fetch plan matches real needs, the easier it is to control data volume.

## 12. DTO projections when no entity graph is needed

If the application only needs to display data, you can query a DTO:

~~~java
public record OrderLineView(
    Long orderId,
    String sku,
    int quantity
) {}
~~~

~~~java
List<OrderLineView> lines = em.createQuery("""
    SELECT new com.example.OrderLineView(
        o.id, l.sku, l.quantity
    )
    FROM Order o
    JOIN o.lines l
    WHERE o.id = :id
    """, OrderLineView.class)
    .setParameter("id", orderId)
    .getResultList();
~~~

Projections retrieve only needed data and avoid forcing Hibernate to construct the full object graph. If you need both `lines` and `tags`, you can run two separate DTO queries and assemble them in the service by `orderId`.

### 12.1. Projections do not fit every use case

If you need to edit entities, cascade lifecycles, use dirty checking, or call domain methods, managed entities remain appropriate. DTO projections fit read models, list pages, reports, or APIs that do not need entity state.

Do not construct a full entity graph just to return a few JSON fields.

## 13. Pagination and collection fetch joins

Another major issue is combining:

~~~java
query.setFirstResult(0);
query.setMaxResults(20);
~~~

with a collection fetch join:

~~~java
SELECT o
FROM Order o
LEFT JOIN FETCH o.lines
ORDER BY o.createdAt DESC
~~~

Paginating by SQL rows can slice a collection mid-way. To ensure collections load completely, Hibernate may have to fetch all matching results and apply the root limit in memory. This can be very expensive.

Hibernate usually logs a warning when applying pagination with a collection fetch join; configuring:

~~~properties
hibernate.query.fail_on_pagination_over_collection_fetch=true
~~~

can instruct Hibernate to throw an error instead of silently performing in-memory pagination. Check the exact property name and behavior for your Hibernate version.

### 13.1. Safer two-step pagination

Step 1: paginate root IDs:

~~~java
List<Long> ids = em.createQuery("""
    SELECT o.id
    FROM Order o
    WHERE o.status = :status
    ORDER BY o.createdAt DESC
    """, Long.class)
    .setParameter("status", OrderStatus.OPEN)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
~~~

Step 2: fetch the collection for the retrieved root IDs:

~~~java
List<Order> page = em.createQuery("""
    SELECT DISTINCT o
    FROM Order o
    LEFT JOIN FETCH o.lines
    WHERE o.id IN :ids
    """, Order.class)
    .setParameter("ids", ids)
    .getResultList();
~~~

If `tags` are also needed, run a third separate query in the same persistence context:

~~~java
em.createQuery("""
    SELECT DISTINCT o
    FROM Order o
    LEFT JOIN FETCH o.tags
    WHERE o.id IN :ids
    """, Order.class)
    .setParameter("ids", ids)
    .getResultList();
~~~

Handle an empty `ids` list before running the `IN` query because behavior with an empty collection can depend on provider/database. Also, SQL `IN` does not guarantee preserving the initial ID list order; if page order matters, re-sort results by the retrieved ID list or apply explicit ordering in an appropriate query.

### 13.2. Count queries must be separate

Paginated queries usually need a count query:

~~~jpql
SELECT COUNT(o)
FROM Order o
WHERE o.status = :status
~~~

If you join a collection to count, an `Order` with multiple lines gets counted multiple times. When a to-many join is needed, you may have to use:

~~~jpql
SELECT COUNT(DISTINCT o.id)
FROM Order o
JOIN o.lines l
WHERE ...
~~~

Do not use fetch joins in count queries; count queries only need to count matching roots.

## 14. EAGER mappings are not a solution for MultipleBagFetchException

Some developers try switching:

~~~java
@OneToMany(fetch = FetchType.LAZY)
private List<OrderLine> lines;
~~~

to:

~~~java
@OneToMany(fetch = FetchType.EAGER)
private List<OrderLine> lines;
~~~

hoping the collection is always available. This does not fundamentally solve the problem. `EAGER` only states a mapping fetch requirement; the provider can still use `JOIN` or separate `SELECT`s, and multiple `EAGER` collections can generate redundant queries, N+1, or Cartesian products depending on loading paths.

Prefer `LAZY` for to-many associations and define fetch plans per use case. When details are needed, pick a targeted query/`EntityGraph`/batch instead of making all collections `EAGER`.

## 15. Fetching one collection with JOIN FETCH can still make sense

Not every to-many `JOIN FETCH` is bad. If a detail page needs only one moderately sized collection:

~~~java
Order order = em.createQuery("""
    SELECT o
    FROM Order o
    LEFT JOIN FETCH o.lines
    WHERE o.id = :id
    """, Order.class)
    .setParameter("id", orderId)
    .getSingleResult();
~~~

a single query can be very efficient. Trouble usually arises when **joining multiple independent collections at once**, or joining a very large collection with pagination.

Evaluate:

- What is the average/maximum collection size?
- Are all elements needed for the current use case?
- How many entities does the root query return?
- Are any other to-many collections being fetched?
- Is the SQL result set cross-multiplied?
- Is the query limited/paginated?

## 16. Choosing a strategy by scenario

| Scenario | Strategy to consider |
| --- | --- |
| Single `Order` detail, needing only `lines` | `JOIN FETCH` one collection |
| `Order` detail needing `lines` and `tags`, both bags | Two separate fetch queries in the same persistence context |
| List of many `Order`s, only some collections accessed | `LAZY` + `@BatchSize` / default batch size |
| Loading collections for an owner group from the initial query | Hibernate `FetchMode.SUBSELECT` |
| Fetch plan varies per screen | JPA `EntityGraph`, while inspecting SQL |
| API needing only a few fields | DTO projection |
| Paginating roots with to-many | Page root IDs first, fetch associations afterwards |
| Relationship with persistent order | `@OrderColumn` if the domain requires ordering |
| Collection without duplicates and no order needed | `Set` may suit the domain, not solely to dodge exceptions |
| Multiple very large collections | Separate queries, batch/subselect, or paginated collection APIs |

## 17. Service example loading Orders across two queries

An illustrative service:

~~~java
@Service
public class OrderQueryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public List<Order> findOrdersWithLinesAndTags(List<Long> ids) {
        if (ids.isEmpty()) {
            return List.of();
        }

        List<Order> orders = em.createQuery("""
            SELECT DISTINCT o
            FROM Order o
            LEFT JOIN FETCH o.lines
            WHERE o.id IN :ids
            """, Order.class)
            .setParameter("ids", ids)
            .getResultList();

        em.createQuery("""
            SELECT DISTINCT o
            FROM Order o
            LEFT JOIN FETCH o.tags
            WHERE o.id IN :ids
            """, Order.class)
            .setParameter("ids", ids)
            .getResultList();

        return orders;
    }
}
~~~

Because both queries run within one transaction and persistence context, the second query loads `tags` onto the managed `Order`s fetched by the first query. There is no need to create and merge a new object graph.

This example assumes the ID list is small enough for an `IN` clause and the service is read-only. If `ids` is very large, batch or paginate. If fresher data under another isolation is needed, design transaction boundaries accordingly.

### 17.1. Do not rely on the second query's ordering

The second query exists only to initialize the `tags` collection; there is no need to replace the `orders` list obtained in the first query. If the page must be sorted by the ID list or a business criterion, preserve and apply that ordering explicitly.

### 17.2. Do not return entities outside the transaction and touch lazy fields arbitrarily

A `@Transactional(readOnly = true)` service can end the persistence context once it returns. If a controller/serializer then accesses unloaded lazy associations, you can hit `LazyInitializationException` or trigger unintended queries if Open Session in View is enabled.

Load the needed data or convert to a DTO before the transaction ends. Both collections in the example were fetched, yet other associations can still be lazy.

## 18. How to observe Cartesian products in SQL

Enable Hibernate 6 SQL logging in development:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

Bind loggers can expose sensitive data; enable only in safe environments.

When reading SQL, check:

- How many `JOIN`s target collection tables?
- How many association/join tables are involved?
- How many times does one root ID appear in the result set?
- Do collection sizes multiply row counts?
- Is there a large `ORDER BY` or `DISTINCT` adding sort/hash overhead?
- Is `LIMIT`/`OFFSET` pushed down to SQL or handled in memory?
- Does Hibernate log warnings about pagination over collection fetch or throw `MultipleBagFetchException`?

You can inspect the database execution plan to examine join strategies, estimated/actual rows, sorting, and memory spills. A short query log tells you little about performance without knowing actual row counts.

## 19. Common errors and misconceptions

| Situation | Consequence | Fix |
| --- | --- | --- |
| Fetch-joining two bags simultaneously | `MultipleBagFetchException` | Split queries or pick a domain-appropriate fetch strategy |
| Switching `List` to `Set` just to clear the exception | Alters semantics and keeps Cartesian product | Use `Set` only when the domain is genuinely an unordered, unique set |
| Adding `@OrderColumn` solely to avoid the error | Adds index storage and reorder overhead | Use only when ordering is business state |
| Using `DISTINCT` expecting to shrink the product | SQL rows with differing child combinations remain | Split queries / batch |
| Fetching every collection in one statement | Result set grows as product of sizes | Fetch per use case |
| Using pagination with collection fetch joins | In-memory pagination or warning/error | Page root IDs first |
| Setting all collections `EAGER` | Extra queries, N+1, or giant joins | `LAZY` and explicit fetch plans |
| `EntityGraph` with multiple collections assumed never to `JOIN` | Provider may still pick `JOIN` | Inspect SQL and limit the graph |
| Fetching two collections across two separate `EntityManager`s | Two object graphs without shared managed identity | Share one persistence context or use DTOs |
| Bulk query then reading loaded collections | Stale persistence context | Clear/refresh or end context |
| Using `ManyToMany` for stateful relationships | Hard to store assignment date, audit, status | Model an association entity |

## 20. Fetch plan design workflow

Before writing a query loading multiple collections:

1. **Identify what data the screen/use case truly needs.** Do not load every association merely because the entity has them.
2. **List all to-many relationships.** Pay special attention to `List`s without `@OrderColumn`, which may carry bag semantics.
3. **Estimate collection sizes.** Roughly compute the product if joining multiple collections.
4. **Check bag semantics.** If multiple bags are fetched together, anticipate `MultipleBagFetchException`.
5. **Do not alter collection types arbitrarily.** Preserve the domain's duplicate/ordering semantics.
6. **Choose how to load.** Single join fetch, multiple queries, batch, subselect, entity graph, or projection.
7. **Check pagination.** Never directly paginate a root query fetch-joining to-many if Hibernate would paginate in memory.
8. **Set appropriate transaction/context scopes.** Separate fetch queries need the same persistence context if assembling a shared managed graph.
9. **Inspect SQL and row counts.** Check actual rows, bind parameters, and execution plans.
10. **Test with representative data.** An `Order` with 2 lines does not represent production if real orders have hundreds of lines and tags.

## 21. Practice exercises

### Exercise 1 — Computing row count

An `Order` has 8 `OrderLine`s and 5 `Tag`s. If both collections are fetch-joined simultaneously, how many SQL row combinations can appear for that `Order`? If a third collection of 4 elements is added, how does that number change?

### Exercise 2 — MultipleBagFetchException

An `Order` entity has two `List` attributes:

~~~java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

@ManyToMany
private List<Tag> tags;
~~~

A query `JOIN FETCH`ing both triggers `MultipleBagFetchException`. Explain the role of bag semantics and why this is not simply an SQL syntax error.

### Exercise 3 — List, @OrderBy, and @OrderColumn

Explain the difference between:

~~~java
private List<OrderLine> lines;
~~~

~~~java
@OrderBy("createdAt ASC")
private List<OrderLine> lines;
~~~

~~~java
@OrderColumn(name = "line_position")
private List<OrderLine> lines;
~~~

Which one stores element positions in the database? Which ones can still have bag semantics?

### Exercise 4 — Switching to Set

A developer switches both `List`s to `Set` and the query runs. Why is this not yet proof of a good solution? State the effects on duplicates/ordering, `equals`/`hashCode`, and Cartesian products.

### Exercise 5 — Splitting into two queries

Write two JPQL queries: the first fetches `Order.lines`, the second fetches `Order.tags`, sharing the same persistence context. Why can these queries initialize a single managed `Order` graph without a cross-join query?

### Exercise 6 — Pagination

A repository uses `Pageable` with `JOIN FETCH o.lines`. Why can in-memory pagination occur? Propose an approach that pages IDs first and fetches lines by IDs.

### Exercise 7 — Batch fetching and subselect

Distinguish `@BatchSize`/`hibernate.default_batch_fetch_size` from Hibernate `FetchMode.SUBSELECT`. How does each reduce N+1 and what are the trade-offs?

### Exercise 8 — EntityGraph

An `EntityGraph` includes both `lines` and `tags`. Why can't you assume `EntityGraph` automatically avoids `MultipleBagFetchException` or Cartesian products? What must you inspect?

### Suggested answers

- **Exercise 1:** 8 × 5 = 40 rows; adding a 4-element collection yields 8 × 5 × 4 = 160 combinations.
- **Exercise 2:** Two `List`s without `@OrderColumn` can be mapped by Hibernate as two bags; `JOIN` combinations make reconstructing duplicate elements ambiguous, so Hibernate may reject it.
- **Exercise 3:** A plain `List` does not store positions without an index; `@OrderBy` sorts on read; `@OrderColumn` stores persistent indices.
- **Exercise 4:** `Set` alters semantics, requires proper `equals`/`hashCode`, and does not eliminate SQL Cartesian products.
- **Exercise 5:** The second query runs in the same persistence context, so it resolves the existing managed roots and initializes the remaining collection.
- **Exercise 6:** Paginating by SQL rows can truncate collections; Hibernate may load all rows and paginate in memory. Paging IDs first avoids this.
- **Exercise 7:** Batch groups owner IDs into batched `SELECT`s; subselect uses the initial owner query as the basis to load collections for the group.
- **Exercise 8:** `EntityGraph` describes associations to fetch without guaranteeing the provider uses multiple `SELECT`s; inspect SQL, bag semantics, row counts, and pagination.

---

**Takeaway:** Fetch-joining multiple to-many collections can create a Cartesian product, making SQL row counts grow as the product of collection sizes. When multiple collections carry bag semantics, Hibernate can throw `MultipleBagFetchException`. **Splitting queries, batch fetching, subselect, or DTO projections** are usually better ways to control data. Switch `List` to `Set` or add `@OrderColumn` only when domain semantics genuinely demand that change; those workarounds do not eliminate Cartesian products.
