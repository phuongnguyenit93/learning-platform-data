# Sorting Results and Handling Equal Values

In JPQL (*Jakarta Persistence Query Language*), a query without `ORDER BY` **makes no guarantee about return order**. A list of products may appear sorted by ID on the first run, yet that order can change as data grows, indexes are added, the DB picks a different query plan, or the application paginates.

Even after writing `ORDER BY p.price ASC`, the problem is not fully solved: **multiple products can share the same price**. The database only guarantees that lower-priced products appear before higher-priced ones; it is not required to maintain a stable order among rows with **equal values**. When a list is paginated, equal values (*ties*) can make results across pages unpredictable without a secondary sorting rule.

This lesson in the **JPQL Basics** chapter explains how to use `ORDER BY`, `ASC`, `DESC`, multiple sort criteria, tie and `NULL` handling, deterministic ordering via identifying keys, and how to apply them to pagination, aggregate queries, and dynamic queries.

## 1. Why Does a List Need Explicit Ordering?

Suppose the `product` table contains these products:

| ID | Name | Price (VND) | Priority Score |
|---:|---|---:|---:|
| 11 | Bút bi | 12.000 | `NULL` |
| 12 | Vở kẻ ngang | 20.000 | 5 |
| 13 | Thước kẻ | 12.000 | 4 |
| 14 | Sổ tay | 35.000 | 5 |
| 15 | Bút bi | 12.000 | `NULL` |
| 16 | Bút máy | 12.000 | `NULL` |

If you query:

```jpql
SELECT p FROM Product p
```

the result set contains the matching entities, yet there is **no guarantee** that `ID 11` will appear before `ID 12` or that data will follow insertion order.

If you write:

```jpql
SELECT p
FROM Product p
ORDER BY p.price ASC
```

you specify that products priced at 12.000 must come before 20.000, and then before 35.000. However, within the 12.000 group there are four IDs `11, 13, 15, 16`; **the order inside that group remains unspecified**.

To stabilize the order under a reproducible rule, add a secondary criterion:

```jpql
SELECT p
FROM Product p
ORDER BY p.price ASC, p.id ASC
```

Then the order over the sample dataset becomes:

```text
11  Bút bi       12000
13  Thước kẻ     12000
15  Bút bi       12000
16  Bút máy      12000
12  Vở kẻ ngang  20000
14  Sổ tay       35000
```

Here ID acts as the **final tie-breaker**, because the primary key is unique across entity rows. The results have a deterministic order **on an unchanged dataset**. If other transactions insert, delete, or modify products between two reads, contents and relative positions of some rows can still shift.

## 2. ORDER BY in JPQL: Basic Syntax

Common structure:

```jpql
SELECT p
FROM Product p
WHERE p.category = :category
ORDER BY p.price ASC
```

Explanation:

- `SELECT p`: returns `Product` entities.
- `FROM Product p`: uses the **Java entity name** `Product` and alias `p`, not directly the physical table name `product`.
- `WHERE p.category = :category`: filters by category with a parameter.
- `ORDER BY p.price ASC`: sorts ascending by the entity's `price` attribute.

In Java:

```java
List<Product> products = em.createQuery(
        """
        SELECT p
        FROM Product p
        WHERE p.category = :category
        ORDER BY p.price ASC
        """,
        Product.class
    )
    .setParameter("category", "stationery")
    .getResultList();
```

The name `p.price` references the **attribute in the entity model**, not the SQL column name if `@Column(name=...)` renamed the column. The provider translates the JPQL query into SQL for the database.

### ASC and DESC

| Syntax | Meaning | Example |
|---|---|---|
| `ORDER BY p.price ASC` | Ascending price | 12.000 -> 20.000 -> 35.000 |
| `ORDER BY p.price DESC` | Descending price | 35.000 -> 20.000 -> 12.000 |
| `ORDER BY p.name ASC` | Ascending name per DB string comparison rules | Order depends on collation |
| `ORDER BY p.createdAt DESC` | Newest first by timestamp | Equal timestamps need a tie-breaker |
| `ORDER BY p.id` | Ascending order, as `ASC` is the default when direction is omitted | By identifier key value |

You can write concisely:

```jpql
ORDER BY p.price
```

with the same ascending meaning as `ORDER BY p.price ASC`.

**Omitting `ORDER BY` does not default to `ORDER BY id ASC`.** This remains true even if the table has a primary key, the ORM inserted entities sequentially, or the DB often scans the primary key index.

## 3. Multiple Criteria: Leftmost Criterion Has Higher Priority

JPQL allows multiple sort expressions separated by commas:

```jpql
SELECT p
FROM Product p
ORDER BY p.category ASC,
         p.price DESC,
         p.id ASC
```

Read in order:

1. Group/order by `category` ascending.
2. Within the same `category`, higher prices come before lower prices.
3. Within the same category **and same price**, smaller IDs come first.

```text
category = stationery
    price = 35000  -> ID 14
    price = 20000  -> ID 12
    price = 12000  -> ID 11, 13, 15, 16 (ID ascending)
```

Each criterion can specify its own direction:

```jpql
ORDER BY p.category ASC, p.price DESC, p.id ASC
```

There is no rule requiring all criteria to share `ASC` or `DESC`.

### Two Ways of Writing with Different Meanings

```jpql
ORDER BY p.price DESC, p.name ASC
```

Prioritizes price, then name when prices tie.

```jpql
ORDER BY p.name ASC, p.price DESC
```

Prioritizes name; price is only considered if names tie. Since the dataset has two products named "Bút bi", the second rule uses price to break ties among rows with the same name.

**The order of criteria is part of the business requirement**, not merely a formatting detail.

## 4. Equal Values: Ties in ORDER BY

Two rows `a` and `b` are a **tie** under a sorting rule if every expression currently in `ORDER BY` yields values indistinguishable under the applied comparator.

Example:

```jpql
ORDER BY p.price ASC
```

Products sharing price 12.000 are tied. If we add:

```jpql
ORDER BY p.price ASC, p.name ASC
```

the two products with the same price and same name "Bút bi" are still tied.

If we add a final key:

```jpql
ORDER BY p.price ASC, p.name ASC, p.id ASC
```

then distinct entities with unique IDs have a distinct ordering. For a single entity table and an unchanged dataset, this establishes a **total ordering** over returned rows.

### Why Doesn't the DB Preserve Tie Order by Default?

In SQL and JPQL, `ORDER BY` only constrains the listed expressions. When multiple rows share equal sort values, the DB can return them in any order while still fulfilling the query:

- Order coming from an index scan.
- Order after a sort step in the execution plan.
- Order resulting from parallel execution or pagination.
- Order changing after vacuum/rebuild/index maintenance or statistics updates.
- Different order when the optimizer chooses a new plan.

Never rely on "I ran it 100 times and it looked the same" to conclude that tie order is guaranteed.

### What Should the Tie-Breaker Be?

The final criterion should generally be one or more **stable and unique** attributes:

- `p.id ASC` if the entity has a single primary key.
- `p.id.tenantId ASC, p.id.orderNo ASC` if using a two-part `@EmbeddedId` and needing composite-key tie-breaking.
- A genuinely unique and stable natural key if appropriate.

Do not pick a field that can still tie, such as `updatedAt`, and assume order is completely deterministic. When combining multiple business criteria and a key, keep the key **at the end** so it does not alter primary priority rules.

## 5. Stable Ordering and OFFSET Pagination

An application displays 3 products per page:

```java
List<Product> page = em.createQuery(
        """
        SELECT p FROM Product p
        ORDER BY p.price ASC, p.id ASC
        """,
        Product.class
    )
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

In this example, `pageIndex` is 0-based and `pageSize` is the number of rows per page. With the listed dataset, if `pageSize = 3`:

| Page | Rows |
|---|---|
| 0 | IDs 11, 13, 15 |
| 1 | IDs 16, 12, 14 |

Because `id` sits at the end of `ORDER BY`, we know exactly where each same-priced product belongs **within an unchanged data snapshot**.

### Sorting Only by Price Can Make Pages Unstable

```jpql
SELECT p FROM Product p ORDER BY p.price ASC
```

With a limit of 3, the DB might place IDs 11, 13, 15 on page 0 on one run, yet place IDs 16, 11, 13 on another. An ID can appear on multiple pages as the client fetches pages in separate queries, or an ID can be skipped, **even when the underlying data hasn't changed** if the DB resolves ties differently.

Fix this with a final unique sort key:

```jpql
ORDER BY p.price ASC, p.id ASC
```

### Yet a Tie-Breaker Cannot Prevent All Changes Between Pages

Suppose after the client loads page 0, a new low-priced product is inserted at the start of the list. When the client loads page 1 via offset, subsequent rows have shifted positions. Even with completely deterministic `ORDER BY`, the client may still see a duplicate row or skip a row.

Therefore, distinguish:

- **Deterministic ordering:** tied rows are consistently ordered over the same dataset.
- **Consistent pagination across changes:** pages are read against a sufficiently stable snapshot, or via an appropriate cursor/keyset strategy.

These are two separate concerns; a tie-breaker is necessary for stable pagination, yet **does not automatically create a transactional snapshot across HTTP requests**.

## 6. Keyset Pagination When Many Values Are Equal

For very deep pages, offset pagination may have to scan and skip many rows before reaching the target page. **Keyset pagination** (cursor pagination) uses values from the last row of the previous page to define where the next page begins.

Suppose the sort order is:

```jpql
ORDER BY p.price ASC, p.id ASC
```

The last row of the previous page has:

```text
lastPrice = 12000.00
lastId = 15
```

The next page needs rows where:

- `price > lastPrice`; or
- `price == lastPrice` and `id > lastId`.

JPQL:

```java
List<Product> nextPage = em.createQuery(
        """
        SELECT p
        FROM Product p
        WHERE p.price > :lastPrice
           OR (p.price = :lastPrice AND p.id > :lastId)
        ORDER BY p.price ASC, p.id ASC
        """,
        Product.class
    )
    .setParameter("lastPrice", lastPrice)
    .setParameter("lastId", lastId)
    .setMaxResults(pageSize)
    .getResultList();
```

If switching to **price descending, ID ascending**:

```jpql
ORDER BY p.price DESC, p.id ASC
```

the corresponding cursor condition is:

```jpql
WHERE p.price < :lastPrice
   OR (p.price = :lastPrice AND p.id > :lastId)
```

Do not use only `WHERE p.price > :lastPrice` when products can share the same price: otherwise remaining items at that price level will be skipped.

### Limitations of the Keyset Example

- The condition above assumes `price` is **non-NULL** and `id` has appropriate comparison order.
- The cursor must include **all `ORDER BY` components** needed to pinpoint position.
- If ordering includes `category, price, id`, the post-cursor predicate must compare all three components left-to-right.
- Passing across NULL values requires designing a NULL-classification key and matching cursor predicates.
- If a product's price changes between pages, the product can shift positions; keyset does not automatically guarantee an immutable snapshot.
- When an API requires strictly consistent lists, a snapshot/export job, suitable transaction isolation, or a fixed timestamp cutoff may be needed.

Keyset is particularly effective when traversing large datasets sequentially with an index matching the sort order.

## 7. NULL: Default Ordering Differs Across Databases

Some sort criteria can have missing values, such as `Product.rating`:

| ID | Name | Rating |
|---:|---|---:|
| 11 | Bút bi | `NULL` |
| 12 | Vở kẻ ngang | 5 |
| 13 | Thước kẻ | 4 |
| 14 | Sổ tay | 5 |
| 15 | Bút bi | `NULL` |
| 16 | Bút máy | `NULL` |

Consider:

```jpql
SELECT p FROM Product p
ORDER BY p.rating DESC, p.id ASC
```

Ratings 5 and 4 are ordered descending; however, **whether NULL comes first or last** can depend on the DBMS, dialect, provider, and supported JPQL/SQL features. **Do not rely on a default NULL position** if the UI requires consistent behavior across multiple databases.

### Placing NULL Last Using CASE

A clear approach for providers supporting `CASE` expressions in `ORDER BY` is creating a classification key:

```jpql
SELECT p
FROM Product p
ORDER BY
    CASE WHEN p.rating IS NULL THEN 1 ELSE 0 END ASC,
    p.rating DESC,
    p.id ASC
```

Explanation:

1. When `rating` is non-NULL, the `CASE` expression returns `0`.
2. When `rating` is NULL, the `CASE` expression returns `1`.
3. `ASC` on the classification key puts `0` before `1` -> rated rows come before NULLs.
4. Within the rated group, sort by rating descending.
5. Within tied ratings, or among NULLs, break ties using ascending ID.

Result on the illustrative dataset:

```text
ID 12  rating 5
ID 14  rating 5
ID 13  rating 4
ID 11  rating NULL
ID 15  rating NULL
ID 16  rating NULL
```

To place NULLs **first**:

```jpql
ORDER BY
    CASE WHEN p.rating IS NULL THEN 0 ELSE 1 END ASC,
    p.rating DESC,
    p.id ASC
```

The goal is expressing an **explicit classification rule**, independent of DB default ordering.

### Can You Use `NULLS FIRST` / `NULLS LAST`?

Some databases and language/provider versions support:

```sql
ORDER BY rating DESC NULLS LAST
```

However, whether `NULLS FIRST`/`NULLS LAST` can be used directly in **JPQL** depends on the Jakarta Persistence version and provider. Do not take native SQL syntax as a guarantee that every JPQL runtime environment accepts it. If a project needs portability across your JPA stack, choose `CASE`, or explicitly confirm provider/dialect support before using that feature.

## 8. COALESCE and CASE When Values Are Missing

You can use `COALESCE` to substitute a fallback value for NULL:

```jpql
ORDER BY COALESCE(p.rating, -1) DESC, p.id ASC
```

With valid ratings in the 0–5 range, `-1` can push NULLs to the end under `DESC`. Yet this has a **hidden assumption**: real data never has a rating of `-1`. If data rules change or the fallback collides with a real value, NULL rows and real-valued rows merge into the same group.

Therefore:

- Use `COALESCE` when the replacement value has **clear business meaning** and a controlled domain.
- Use `CASE WHEN ... IS NULL` when you only want to **control NULL placement** without equating NULL to a real value.
- Always append a final tie-breaker if earlier expressions can collide.

Example showing unrated products first:

```jpql
ORDER BY
    CASE WHEN p.rating IS NULL THEN 0 ELSE 1 END ASC,
    p.createdAt DESC,
    p.id DESC
```

Here the requirement is: unrated first, newest created first within each group, and finally descending ID.

## 9. Strings, Letter Casing, and Collation

When sorting names:

```jpql
ORDER BY p.name ASC, p.id ASC
```

the ordering among `"Bút bi"`, `"bút bi"`, `"BÚT BI"`, or Vietnamese accented names depends on **database collation** and column type. JPQL itself does not enforce a cross-database invariant Vietnamese alphabetical ordering rule.

### Reducing Case Sensitivity Impact

You can normalize the expression:

```jpql
ORDER BY LOWER(p.name) ASC, p.id ASC
```

However, different strings can share the same `LOWER(...)`, e.g., `"Notebook"` and `"notebook"`. When they tie, ID breaks the tie.

If you want to distinguish original casing before breaking ties by ID:

```jpql
ORDER BY LOWER(p.name) ASC, p.name ASC, p.id ASC
```

Even with `LOWER`, resulting order can still be affected by DB collation/Unicode rules, especially accented characters or languages with special case-folding rules.

### Do Not Assume Vietnamese Alphabetical Order Automatically

A database's default sort may use binary/code-point order, an English collation, or a locale-specific collation. To get Vietnamese ordering matching requirements, design/configure an **appropriate DB collation** and test with real data like `A, Ă, Â, D, Đ, E, Ê` and mixed casing.

You can use native SQL with a DB-specific `COLLATE` clause when needed, though collation syntax is non-portable; consider storing a **normalized sort key** or sort-key column if requirements are strict.

### Indexes and LOWER

`ORDER BY LOWER(p.name)` may not optimally leverage a regular B-tree index on `name`. Some DBs support function-based/expression indexes. Index decisions should rest on execution plans and workload; never sacrifice display correctness merely to keep a default index.

## 10. Sorting by Date/Time: Timestamps Can Tie Too

A common use case:

```jpql
SELECT p
FROM Product p
ORDER BY p.createdAt DESC
```

This looks sufficient to show newest items first. Yet if multiple rows are created within the same millisecond or within the SQL column's timestamp precision, they will tie.

Prefer:

```jpql
SELECT p
FROM Product p
ORDER BY p.createdAt DESC, p.id DESC
```

Using `id DESC` as a secondary criterion can fit when newer entities with larger IDs should come first within tied timestamps, though **a larger ID does not always mean created later** (UUIDs, distributed IDs, concurrent sequences/transactions). The primary purpose of ID here is **unique tie-breaking**, not serving as an absolute chronological proxy.

If `createdAt` is nullable, add `CASE` to specify NULL placement. If data spans multiple timezones, use appropriate types and storage rules, such as `Instant`/UTC with matching DB mappings; avoid using formatted display strings as sort keys.

## 11. ORDER BY in Queries with WHERE Conditions

Logical processing order is typically understood as:

1. Identify entities from `FROM` and `JOIN`s.
2. Filter via `WHERE`.
3. Compute groups/aggregates if present.
4. Select output expressions.
5. Apply `ORDER BY` to the results.
6. Apply API limit/offset for pagination.

Example:

```java
List<Product> products = em.createQuery(
        """
        SELECT p
        FROM Product p
        WHERE p.category = :category
          AND p.price BETWEEN :minPrice AND :maxPrice
        ORDER BY p.price DESC, p.id ASC
        """,
        Product.class
    )
    .setParameter("category", "stationery")
    .setParameter("minPrice", new BigDecimal("10000.00"))
    .setParameter("maxPrice", new BigDecimal("30000.00"))
    .getResultList();
```

Sort criteria here apply **after filtering** products within the price range. If multiple products share the highest price, ID breaks ties.

### Do Not "Sort First, Then WHERE" by Reordering Clauses

`ORDER BY` goes at the end of a standard JPQL query, after `WHERE`/`GROUP BY`/`HAVING` if present. Do not place `ORDER BY` between `FROM` and `WHERE` expecting valid syntax.

### ORDER BY Can Use Computed Expressions

For example, prioritizing shorter product names first:

```jpql
SELECT p
FROM Product p
ORDER BY LENGTH(p.name) ASC, p.name ASC, p.id ASC
```

Still, when using expressions in `ORDER BY`, portability and expression rules must align with your JPQL/provider version. For index optimization, sorting by a function can consume extra CPU and memory on the DB.

## 12. ORDER BY on Aggregate Values and GROUP BY

Not all queries return entities. For instance, displaying categories with the most products:

```jpql
SELECT p.category, COUNT(p)
FROM Product p
GROUP BY p.category
ORDER BY COUNT(p) DESC, p.category ASC
```

Explanation:

- `GROUP BY p.category` groups by category.
- `COUNT(p)` counts products per group.
- `ORDER BY COUNT(p) DESC` places categories with more products first.
- If multiple categories share the same count, `p.category ASC` breaks ties.

In Java:

```java
List<Object[]> rows = em.createQuery(
        """
        SELECT p.category, COUNT(p)
        FROM Product p
        GROUP BY p.category
        ORDER BY COUNT(p) DESC, p.category ASC
        """,
        Object[].class
    )
    .getResultList();

for (Object[] row : rows) {
    String category = (String) row[0];
    Long count = (Long) row[1];
    System.out.println(category + " = " + count);
}
```

Note: in an aggregate query, `p.id` cannot arbitrarily be placed in `ORDER BY` across all DBs if it is neither in the `GROUP BY` nor aggregated. **The final tie-breaker must match the granularity of the result**: here one row represents **one category**, so the category name is a sensible tie-breaker when categories are grouped distinctly.

### Aliases in SELECT and ORDER BY

JPQL can use a **result variable** for a select item:

```jpql
SELECT p.category AS categoryName, COUNT(p) AS productCount
FROM Product p
GROUP BY p.category
ORDER BY productCount DESC, categoryName ASC
```

Assigning aliases makes complex expressions easier to read. For maximum portability, you can repeat the expression as in the first example if an older provider/version handles aliases differently.

### HAVING vs. ORDER BY

`HAVING` filters groups after `GROUP BY`, while `ORDER BY` sets their order:

```jpql
SELECT p.category, COUNT(p)
FROM Product p
GROUP BY p.category
HAVING COUNT(p) >= :minimum
ORDER BY COUNT(p) DESC, p.category ASC
```

Results contain only categories meeting the count threshold, and are then sorted. `ORDER BY` is not used to exclude groups failing a condition.

## 13. JOINs and Risk of Duplicate Results When Sorting

Suppose you have a relationship:

```java
@Entity
public class Order {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}
```

then the query:

```jpql
SELECT o
FROM Order o
JOIN o.lines l
ORDER BY o.id ASC
```

logically produces joined rows matching Order–OrderLine pairs. An `Order` with multiple lines can appear multiple times at the SQL result level; how the provider handles entity results and `DISTINCT` must be understood under JPQL semantics.

If you need **each Order once**, consider:

```jpql
SELECT DISTINCT o
FROM Order o
JOIN o.lines l
ORDER BY o.id ASC
```

However, `DISTINCT` combined with `ORDER BY` on an expression of the related entity can hit SQL restrictions, and sorting by `l.price` loses a unique meaning when one `Order` has multiple lines with different prices.

Clarify **by what criterion you want to sort orders**:

- By `o.createdAt` -> use the `Order` field.
- By total amount -> use aggregate `SUM(l.quantity * l.price)` with corresponding `GROUP BY`, or a reliably maintained stored total column.
- By highest line price -> use `MAX(l.price)`.
- By an arbitrary line's price -> ambiguous requirement; define an explicit rule.

### Do Not Paginate Blindly Over Collection Fetch Joins

Example:

```jpql
SELECT o
FROM Order o
LEFT JOIN FETCH o.lines
ORDER BY o.createdAt DESC, o.id DESC
```

Combining `setMaxResults(20)` with a collection fetch join can produce huge joined row counts and force the provider to paginate in memory or emit errors/warnings. One `Order` with multiple `OrderLine`s produces multiple SQL rows; 20 SQL rows does not equal 20 `Order`s with complete collections.

One design pattern:

1. Query a page of **Order IDs** with stable sorting.
2. Query the details of those paged Orders using an appropriate fetch strategy.
3. Preserve the page ID order if the detail query does not maintain it automatically.

This is a relational pagination issue, not just an `ORDER BY` issue; remember that **a tie-breaker does not eliminate row multiplication from collection joins**.

## 14. `@OrderBy` on Collections vs. JPQL `ORDER BY`

An entity can declare:

```java
@OneToMany(mappedBy = "order")
@OrderBy("createdAt DESC, id DESC")
private List<OrderLine> lines = new ArrayList<>();
```

`@OrderBy` defines the order of **elements within the association** when the provider loads that collection. In this example, `OrderLine` elements are ordered by `createdAt` descending, then `id` descending.

Differences:

| Mechanism | Scope | Notes |
|---|---|---|
| `ORDER BY` in JPQL | Result order of a **specific query** | Suitable for lists/filters/pages |
| `@OrderBy` on association | Order of **elements inside a collection** when loaded | Does not change ordering of other `Product`/`Order` queries |
| `@OrderColumn` | Persists **element index position** in the relationship via an order column | Useful for drag-and-drop user ordering; incurs write overhead |
| Java `List` without ordering mapping/query | Holds elements in current runtime order | Order from DB is not guaranteed after reload |

`@OrderBy("createdAt DESC, id DESC")` assumes `OrderLine` has `createdAt` and `id` attributes; this snippet illustrates mapping only and requires a complete entity definition to run.

**`@OrderBy` is not the same as `@OrderColumn`.** One sorts by existing data, while the other persists element position as part of persistent state.

## 15. Dynamic Queries: Never Pass Field Names as Parameters

Suppose an API accepts a sort field and direction:

```text
GET /products?sort=price&direction=desc
```

You cannot expect the following to work like passing a column name:

```jpql
SELECT p
FROM Product p
ORDER BY :sortField
```

Parameter `:sortField` represents a **data value**, not a JPQL attribute name. The DB will not treat a bound string `"price"` as `p.price`.

### Safe Approach: Whitelist Field Names

A simple implementation:

```java
public List<Product> listSorted(
        EntityManager em, String requestedField, boolean descending) {

    String property = switch (requestedField) {
        case "price" -> "p.price";
        case "name" -> "p.name";
        case "createdAt" -> "p.createdAt";
        default -> throw new IllegalArgumentException(
            "Unsupported sort field");
    };

    String direction = descending ? "DESC" : "ASC";

    String jpql =
        "SELECT p FROM Product p ORDER BY "
        + property + " " + direction
        + ", p.id ASC";

    return em.createQuery(jpql, Product.class)
             .setMaxResults(100)
             .getResultList();
}
```

This code **never concatenates arbitrary user text** into JPQL. It maps input to a fixed, controlled list of fields. Direction is chosen via a boolean rather than accepting arbitrary strings.

You should also validate max page size, prevent overly expensive sort fields, verify permissions, and ensure valid attribute names. If the application allows multi-field sorting, whitelist fields and cap the number of sort criteria.

### Why Not String-Concatenate Free-Form Input?

`"ORDER BY p." + userInput` can lead to JPQL injection or malformed/broken queries. Named parameters only protect **values**, not structural query components such as fields, sort directions, or function names.

## 16. Criteria API: Structured Type-Safe ORDER BY

With many sort options or dynamic filters, the Criteria API avoids manually concatenating query fragments:

```java
public List<Product> listByPrice(
        EntityManager em,
        String category,
        int limit) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Product> cq = cb.createQuery(Product.class);
    Root<Product> root = cq.from(Product.class);

    cq.select(root)
      .where(cb.equal(root.get("category"), category))
      .orderBy(
          cb.desc(root.get("price")),
          cb.asc(root.get("id"))
      );

    return em.createQuery(cq)
             .setMaxResults(limit)
             .getResultList();
}
```

Imports:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;
import java.util.List;
```

In the Criteria API:

- `cb.asc(expression)` expresses ascending order.
- `cb.desc(expression)` expresses descending order.
- `cq.orderBy(...)` takes criteria in exact priority order.
- `root.get("price")` is the entity attribute path.

To reduce errors from string field names, projects can use the **static metamodel** (`Product_.price`) if annotation processing is configured to generate metamodel classes.

### NULLS LAST with CASE in Criteria

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Product> cq = cb.createQuery(Product.class);
Root<Product> p = cq.from(Product.class);

Expression<Integer> nullRank = cb.<Integer>selectCase()
    .when(cb.isNull(p.get("rating")), 1)
    .otherwise(0);

cq.select(p).orderBy(
    cb.asc(nullRank),
    cb.desc(p.get("rating")),
    cb.asc(p.get("id"))
);

List<Product> products =
    em.createQuery(cq).getResultList();
```

With the Criteria API, also inspect provider/SQL behavior to ensure `CASE` representation is supported and NULL rules match expectations. The advantage is that criterion order is explicit in the object query.

## 17. Spring Data JPA: Sort and PageRequest

In Spring Data JPA, repository queries commonly accept a `Sort` or `Pageable`.

Example:

```java
Sort sort = Sort.by(
    Sort.Order.desc("price"),
    Sort.Order.asc("id")
);

List<Product> products = repository.findAll(sort);
```

Pagination:

```java
Pageable pageable = PageRequest.of(
    pageIndex,
    pageSize,
    Sort.by(
        Sort.Order.asc("price"),
        Sort.Order.asc("id")
    )
);

Page<Product> page = repository.findAll(pageable);
```

This snippet assumes a repository:

```java
public interface ProductRepository
        extends JpaRepository<Product, Long> {
}
```

Import the Spring Data classes: `org.springframework.data.domain.Sort`, `Pageable`, `PageRequest`, `Page`, and `JpaRepository`.

### Why Always Append ID at the End of Sort?

Because Spring Data `PageRequest` does not automatically resolve business ties. If the sort field is non-unique, items at page boundaries can become unstable. Appending `id` breaks ties.

### Caution When Using `Sort.Order.nullsLast()`

Spring Data provides an API expressing NULL handling intent, such as:

```java
Sort.Order.desc("rating").nullsLast();
```

However, null handling is a hint dependent on store/provider/dialect. With a JPA backend, do not assume every DB and provider version honors it identically. When NULL placement is a strict requirement, inspect the SQL or use a query/Criteria expressing `CASE` explicitly.

### Does `Pageable` Mean Stable Results Across Requests?

No. `Pageable` defines offset/limit/sort for each query. If data changes while a client loads pages sequentially, shifts can still occur. For feeds or large batch processing, consider cursor/keyset pagination.

## 18. Complete Java SE Example with H2 and Hibernate

The example below seeds data with **multiple equal-priced products**, **duplicate names**, and **NULL ratings** to demonstrate the effect of tie-breakers.

### 18.1. Project Structure

```text
jpql-ordering-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/demo/
        │   ├── Product.java
        │   └── Main.java
        └── resources/META-INF/
            └── persistence.xml
```

### 18.2. pom.xml

Uses Java 17, Jakarta Persistence 3.1, Hibernate ORM 6.x, and H2. The versions below are an example set, not necessarily the latest releases:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>jpql-ordering-demo</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.persistence</groupId>
            <artifactId>jakarta.persistence-api</artifactId>
            <version>3.1.0</version>
        </dependency>
        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.4.Final</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.4.1</version>
                <configuration>
                    <mainClass>demo.Main</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

### 18.3. Product Entity

File `src/main/java/demo/Product.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.Objects;

@Entity
@Table(name = "product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    @Column(name = "category", nullable = false, length = 60)
    private String category;

    @Column(name = "price", nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(name = "rating")
    private Integer rating;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt;

    protected Product() {
        // Constructor for JPA.
    }

    public Product(
            String name,
            String category,
            BigDecimal price,
            Integer rating,
            LocalDateTime createdAt) {
        this.name = Objects.requireNonNull(name, "name");
        this.category = Objects.requireNonNull(category, "category");
        this.price = Objects.requireNonNull(price, "price");
        this.rating = rating;
        this.createdAt = Objects.requireNonNull(createdAt, "createdAt");
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public String getCategory() {
        return category;
    }

    public Integer getRating() {
        return rating;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }
}
```

In the example:

- `price` is `BigDecimal`, suited for storing currency accurately to two decimal places.
- `rating` is a nullable `Integer` representing unrated products.
- `createdAt` is `LocalDateTime` representing timestamps in the sample data; real systems must standardize timezones and SQL types.
- `id` is database-generated via `IDENTITY`, providing the final tie-breaker criterion.

### 18.4. persistence.xml

File `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
                 https://jakarta.ee/xml/ns/persistence
                 https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">

    <persistence-unit name="productPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.Product</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:orderingdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

`drop-and-create` is for demos/tests only because it **can wipe data**. Real applications should use migrations and schema constraints managed by the development team.

### 18.5. Main: Seeding Data, ORDER BY, CASE, and Pagination

File `src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;

public class Main {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("productPU");

        try {
            seed(emf);
            showPriceAscending(emf);
            showNullsLast(emf);
            showFirstTwoPages(emf);
        } finally {
            emf.close();
        }
    }

    private static void seed(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                LocalDateTime time =
                    LocalDateTime.of(2026, 11, 1, 10, 0);

                em.persist(new Product(
                    "Bút bi", "stationery",
                    new BigDecimal("12000.00"), null, time));

                em.persist(new Product(
                    "Vở kẻ ngang", "stationery",
                    new BigDecimal("20000.00"), 5, time));

                em.persist(new Product(
                    "Thước kẻ", "stationery",
                    new BigDecimal("12000.00"), 4, time));

                em.persist(new Product(
                    "Sổ tay", "stationery",
                    new BigDecimal("35000.00"), 5, time));

                em.persist(new Product(
                    "Bút bi", "stationery",
                    new BigDecimal("12000.00"), null, time));

                em.persist(new Product(
                    "Bút máy", "stationery",
                    new BigDecimal("12000.00"), null, time));

                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static void showPriceAscending(
            EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            System.out.println("Price ASC, ID ASC:");

            List<Product> products = em.createQuery(
                    """
                    SELECT p FROM Product p
                    ORDER BY p.price ASC, p.id ASC
                    """,
                    Product.class
                )
                .getResultList();

            for (Product p : products) {
                print(p);
            }
        } finally {
            em.close();
        }
    }

    private static void showNullsLast(
            EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            System.out.println("Rating DESC, NULLS LAST, ID ASC:");

            List<Product> products = em.createQuery(
                    """
                    SELECT p FROM Product p
                    ORDER BY
                        CASE WHEN p.rating IS NULL THEN 1 ELSE 0 END ASC,
                        p.rating DESC,
                        p.id ASC
                    """,
                    Product.class
                )
                .getResultList();

            for (Product p : products) {
                print(p);
            }
        } finally {
            em.close();
        }
    }

    private static void showFirstTwoPages(
            EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            for (int index = 0; index < 2; index++) {
                List<Product> products = em.createQuery(
                        """
                        SELECT p FROM Product p
                        ORDER BY p.price ASC, p.id ASC
                        """,
                        Product.class
                    )
                    .setFirstResult(index * 3)
                    .setMaxResults(3)
                    .getResultList();

                System.out.println("Page " + index + ":");
                for (Product p : products) {
                    print(p);
                }
            }
        } finally {
            em.close();
        }
    }

    private static void print(Product product) {
        System.out.println(
            product.getId() + " | "
            + product.getName() + " | "
            + product.getPrice() + " | rating="
            + product.getRating()
        );
    }
}
```

Run:

```bash
mvn compile exec:java
```

In a fresh data seed, six `Product` instances have four duplicate 12.000 prices and three NULL ratings. When executed:

- The first query displays **ascending price**, with ID breaking ties among same-priced products.
- The second query displays **highest ratings first**, NULL ratings at the end, and ID breaking ties within equal ratings.
- Two pages retrieve 3 products per page in the same price + ID order.

The program prints actual database-assigned IDs; do not rely on hardcoded ID values when changing databases or ID generation strategies. Ordering by `id` remains deterministic for the assigned values.

## 19. Reading Results When Ties Exist

With the query:

```jpql
ORDER BY p.price ASC, p.id ASC
```

assuming insert-order IDs 1 through 6, the logical output is:

```text
1 | Bút bi       | 12000.00
3 | Thước kẻ     | 12000.00
5 | Bút bi       | 12000.00
6 | Bút máy      | 12000.00
2 | Vở kẻ ngang  | 20000.00
4 | Sổ tay       | 35000.00
```

Within the 12.000 price group, products with the same name "Bút bi" are still disambiguated by ID.

With:

```jpql
ORDER BY
  CASE WHEN p.rating IS NULL THEN 1 ELSE 0 END ASC,
  p.rating DESC,
  p.id ASC
```

the logical output looks like:

```text
2 | Vở kẻ ngang | rating=5
4 | Sổ tay      | rating=5
3 | Thước kẻ    | rating=4
1 | Bút bi      | rating=NULL
5 | Bút bi      | rating=NULL
6 | Bút máy     | rating=NULL
```

An easily overlooked detail: if the query only writes `ORDER BY p.rating DESC`, whether the three NULL ratings appear first or last **is not a portable rule** to assume across all DBs.

## 20. Performance Considerations of ORDER BY

Correct ordering still needs to be designed efficiently, especially with large datasets.

### 20.1. Sort in the DB Instead of Fetching All and Sorting in Java

Inefficient when only 20 products are needed:

```java
List<Product> all = em.createQuery(
    "SELECT p FROM Product p", Product.class
).getResultList();

// Do not load hundreds of thousands of entities
// just to sort and take 20 elements in Java.
all.sort(Comparator.comparing(Product::getPrice)
                   .thenComparing(Product::getId));

List<Product> first20 = all.subList(
    0, Math.min(20, all.size()));
```

Appropriate approach:

```java
List<Product> first20 = em.createQuery(
        """
        SELECT p FROM Product p
        ORDER BY p.price ASC, p.id ASC
        """,
        Product.class
    )
    .setMaxResults(20)
    .getResultList();
```

Querying in the DB lets the DB apply limits, indexes, and optimal sort strategies, reducing data transferred to the JVM.

### 20.2. Composite Indexes Matching Filters and Sorts

If a query frequently executes:

```sql
SELECT *
FROM product
WHERE category = ?
ORDER BY price ASC, id ASC
LIMIT 20;
```

consider a conceptual index:

```sql
CREATE INDEX idx_product_category_price_id
ON product(category, price, id);
```

This index can serve filtering by `category` and ordering by `price, id` in some DBs/query plans. However, an index **does not guarantee** the optimizer will always choose it, and DBs vary in how they handle ASC/DESC, covering indexes, and NULLs.

When multiple sort modes exist:

- `price ASC, id ASC`
- `created_at DESC, id DESC`
- `LOWER(name) ASC, id ASC`

do not create indexes for every combination purely in theory. Measure query frequency, row counts, query plans, and INSERT/UPDATE/DELETE write overhead per index.

### 20.3. ORDER BY Expressions Can Be Expensive

`LOWER(name)`, `CASE WHEN rating IS NULL`, or aggregate expressions may require extra computation/sorting instead of directly leveraging a simple index. Some DBs support expression/functional indexes or generated sort keys; such features are usually DB-specific.

Prioritize expressing **the exact intended sort semantics** first, then optimize using `EXPLAIN`, SQL logs, and realistic load metrics.

## 21. Common Mistakes

### Mistake 1: Omitting ORDER BY Yet Expecting Results by ID

```jpql
SELECT p FROM Product p
```

No order is guaranteed. Write `ORDER BY p.id ASC` if ID order is needed.

### Mistake 2: Sorting by Only One Field with Many Duplicate Values

```jpql
ORDER BY p.price ASC
```

Equal prices leave tie order unspecified. Add `p.id ASC` or an appropriate unique tie-breaker.

### Mistake 3: Assuming ASC or DESC Determines NULL Placement Across All DBs

```jpql
ORDER BY p.rating DESC
```

NULL ordering varies by DB/provider. Use `CASE` expressions or verified provider support when explicit rules are required.

### Mistake 4: Concatenating Raw User Sort Fields Into JPQL

```java
String jpql =
    "SELECT p FROM Product p ORDER BY p." + userProvidedField;
```

Unsafe and hard to control. Whitelist field names/sort directions or use the Criteria API.

### Mistake 5: Passing a Field Name as a Bind Parameter

`ORDER BY :sortField` does not mean `ORDER BY p.price` when binding `"price"`. Parameters represent values, not JPQL syntax.

### Mistake 6: Sorting Strings Assuming Vietnamese Collation

`ORDER BY p.name` uses the DB's comparison rules. Configure the right collation for Vietnamese alphabetical ordering or other locales.

### Mistake 7: Using a Non-Unique Tie-Breaker

`ORDER BY p.createdAt DESC, p.rating DESC` can still leave multiple rows tied. Add a final unique key if deterministic ordering is required.

### Mistake 8: Directly Paginating a Collection Fetch Join

One parent entity with multiple children produces multiple joined rows. `setMaxResults` with a collection fetch join is not a simple or portable parent pagination solution.

### Mistake 9: Using Large OFFSET on Rapidly Changing Lists

Even with a tie-breaker, inserts/deletes before the offset boundary can cause duplicates/skips across requests. Use cursor/keyset or snapshots when appropriate.

### Mistake 10: Confusing `@OrderBy` and `@OrderColumn`

`@OrderBy` sorts elements by attribute; `@OrderColumn` persists positions. The two annotations serve different purposes.

### Mistake 11: Sorting by Aliases/Expressions Incompatible with GROUP BY

In aggregate queries, not every entity field can appear arbitrarily in `ORDER BY`. Choose expressions valid for the grouping level and result shape.

### Mistake 12: Ignoring Tie-Breakers and NULLs in Keyset Cursors

A cursor holding only `lastPrice` will skip unseen products at the same price; cursors over NULLs need dedicated comparison policies. Include all sort criteria and build matching post-cursor predicates.

## 22. Practice Exercises

### Exercise 1 — Ascending and Descending Sort

Using the sample `Product` dataset, write two JPQL queries:

1. `ORDER BY p.price ASC, p.id ASC`.
2. `ORDER BY p.price DESC, p.id ASC`.

Note the difference between high/low price groups and how ID breaks ties.

### Exercise 2 — Two Sort Levels Are Not Enough

Write:

```jpql
ORDER BY p.price ASC, p.name ASC
```

Observe that two rows sharing name "Bút bi" and price 12.000 still tie. Add `p.id ASC` and explain the result.

### Exercise 3 — NULLs Last

Write JPQL sorting rating descending, `NULL` last using `CASE WHEN ... IS NULL`, and ascending ID. Explain the classification values `0`/`1` and why ID must be added.

### Exercise 4 — NULLs First

Write a query placing unrated products first, then sorting the rest by rating descending. Add `createdAt DESC, id DESC` as tie-breakers if newest-first is desired.

### Exercise 5 — Paginating Across Equal Values

Using `pageSize = 3`, test a query sorted only by `price` and compare it with `price + id`. Document why the first query gives no guarantee for the 12.000 price group. Do not assume order reversal must be observed on every run.

### Exercise 6 — Keyset Page

Write a query fetching the next page after `lastPrice = 12000`, `lastId = 15` ordered by `price ASC, id ASC`. Predict which rows remain in the 12.000 group and which belong to higher price groups.

### Exercise 7 — Case-Insensitive Name Sorting

Insert names `"Notebook"`, `"notebook"`, and `"NOTEBOOK"`. Compare `ORDER BY p.name` with `ORDER BY LOWER(p.name), p.id`. Observe collation effects.

### Exercise 8 — Aggregate Queries

Add multiple categories with equal product counts. Write `GROUP BY category`, then sort `COUNT(p) DESC, p.category ASC`. Explain why `category` is the tie-breaker instead of `Product` ID.

### Exercise 9 — Whitelisted Dynamic Sorting

Build an API accepting sort field from `price`, `name`, or `createdAt`. Reject unknown fields. Always append `id ASC` at the end and cap page size.

### Exercise 10 — Criteria API

Write a `CriteriaQuery` sorting `rating NULLS LAST`, `rating DESC`, `id ASC` using `CASE`. Compare query clarity with a JPQL string.

### Exercise 11 — Spring Data PageRequest

Create a `JpaRepository<Product, Long>` and query pages 0 and 1 using `Sort.by(asc("price"), asc("id"))`. Analyze what happens if a `Product` is inserted at the start of the list between the two reads.

### Exercise 12 — Indexes and Execution Plans

On a test DB with many Products, query by category, sort by `price, id`, and limit to 20 rows. Use `EXPLAIN` and evaluate index `(category, price, id)`. Observe read/write costs before committing to an index.

### Exercise 13 — `@OrderBy` on Collections

Create `Order`–`OrderLine`. Declare `@OrderBy("createdAt DESC, id DESC")` and load the collection after closing/reopening `EntityManager`. Explain why list order after reload is defined even without `@OrderColumn`.

## 23. Self-Check Questions

1. **If JPQL omits `ORDER BY`, are results ordered by primary key?** No guarantee, even if experiments appear to be.
2. **How do `ASC` and `DESC` differ?** `ASC` sorts ascending, `DESC` sorts descending.
3. **Why is `ORDER BY price ASC` insufficient for stable pagination?** Multiple rows can share a price and the DB is not required to keep a consistent order among them.
4. **What should the final tie-breaker be?** A stable, unique key, usually ID or all components of a composite key.
5. **Which column takes priority in `ORDER BY price ASC, id ASC`?** Price first; ID only breaks ties when prices are equal.
6. **Do NULLs sort first or last by default across all DBs?** There is no single portable default rule across all DBs/dialects.
7. **How do you explicitly put NULLs last?** Use `CASE` to classify NULLs before regular sort expressions, or use verified provider syntax.
8. **Is `COALESCE` always equivalent to `CASE` for NULL sorting?** No; the fallback can collide with real values and change group meaning.
9. **Does `LOWER(name)` guarantee Vietnamese alphabetical order?** No; DB collation still governs ordering.
10. **Can parameter `:field` pass an `ORDER BY` column name?** No. Bind parameters cannot replace attribute-name syntax.
11. **Why does `id ASC` break ties yet fail to prevent duplicate page items when data mutates?** Because offsets are affected by inserts/deletes between reads.
12. **What condition does a keyset cursor need for `price ASC, id ASC`?** Price greater than `lastPrice`, or price equal and ID greater than `lastId`.
13. **Can an aggregate `COUNT` query sort by `COUNT`?** Yes, using the aggregate expression/alias and an appropriate tie-breaker.
14. **Do `@OrderBy` and JPQL `ORDER BY` have the same scope?** No; one applies to collection mappings, the other to a specific query.
15. **What is `@OrderColumn` used for?** Persisting element position as relationship state.
16. **Can `ORDER BY LOWER(name)` make a query more expensive?** Yes, depending on DB/index/plan.
17. **Should you call `findAll` and sort in Java when only 20 results are needed?** Usually not; let the DB sort and limit.
18. **If a collection `JOIN` query produces multiple rows, does adding an ID tie-breaker remove duplicate entities?** No. Design `DISTINCT`/grouping/fetching/pagination properly.
19. **Must the final sort criterion match the direction of the primary criterion?** Not required to match direction; the overall rule just needs to be clear and stable.
20. **Does deterministic ordering guarantee a consistent snapshot across requests?** No; snapshots and concurrency are separate problems.

**Key takeaway:** `ORDER BY` defines result ordering in JPQL. When multiple rows **share equal sort values**, add secondary criteria, typically **a unique primary key at the end**, to break ties. When `NULL`s, letter casing, timestamps, or aggregate queries are involved, define explicit rules rather than relying on implicit database behavior. For pagination, **deterministic sorting** is a prerequisite, while concurrent data changes between pages require additional solutions such as **keyset cursors** or appropriate snapshots.
