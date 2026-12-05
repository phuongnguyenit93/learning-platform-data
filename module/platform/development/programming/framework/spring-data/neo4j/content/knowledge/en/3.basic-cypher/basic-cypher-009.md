# ORDER BY, SKIP, LIMIT, and Stable Result Ordering

A Neo4j query may match the exact right nodes and relationships yet return results in a different order across executions. If an application displays paginated lists of products, customers, or orders, that variation can cause a record to appear on two pages or get skipped entirely. In Cypher, `ORDER BY`, `SKIP`, and `LIMIT` work together to sort and paginate results.

Spring Data Neo4j (SDN) lets you place these clauses inside repository queries with `@Query` and pass the row offset and row limit as parameters. For reliable pagination, clearly define the data unit being paginated, build a deterministic sort order with tie-breaker keys, and understand the effect of data changing between requests.

After this lesson, you will be able to:

- Sort results by one or more criteria using `ORDER BY`.
- Explain why results need a unique secondary key for deterministic ordering.
- Use `SKIP` and `LIMIT` in the right order to retrieve a slice of results.
- Paginate the proper unit—nodes or groups—after `DISTINCT` and aggregations.
- Choose between offset pagination and keyset pagination when integrating Cypher into repositories.

## 1. Result Ordering in Cypher

`MATCH` identifies rows matching the graph pattern, while `RETURN` selects the data to return. Without `ORDER BY`, an application must never rely on the order of returned rows. Neo4j makes no guarantee that results follow node creation order, internal ID order, or the order from a previous run.

For example, the following query looks up products:

~~~cypher
MATCH (p:Product)
RETURN p.sku AS sku,
       p.name AS name,
       p.price AS price
~~~

The query does not specify which product should appear first. To display prices from highest to lowest, add `ORDER BY`:

~~~cypher
MATCH (p:Product)
RETURN p.sku AS sku,
       p.name AS name,
       p.price AS price
ORDER BY price DESC
~~~

`ASC` sorts in ascending order and is the default direction; `DESC` sorts in descending order. You can write `ORDER BY price` instead of `ORDER BY price ASC`. Use aliases declared in `RETURN` or expressions in scope to express sorting criteria clearly.

Some common sorting patterns:

~~~cypher
// Name ascending
ORDER BY name ASC

// Price descending
ORDER BY price DESC

// Creation date newest first, then name ascending
ORDER BY createdAt DESC, name ASC
~~~

When multiple criteria are specified, Cypher prioritizes earlier criteria first. Only when two rows share the same value for an earlier criterion is the next criterion used to break the tie. Thus, `ORDER BY price DESC, name ASC` first ranks prices from highest to lowest; products with the same price are ordered by name.

## 2. Achieving Deterministic Ordering with a Tie-Breaker Key

A list can be sorted and still lack deterministic order if multiple rows share identical values across all sort criteria. For example:

~~~cypher
MATCH (p:Product)
RETURN p.name AS name,
       p.price AS price
ORDER BY price DESC
LIMIT 10
~~~

If multiple products share the same price, the query leaves the order within that tied price group unspecified. When fetching the first page, a product may be included in one execution and pushed past the limit in another.

Add a tie-breaker criterion that is unique across the result set, such as SKU:

~~~cypher
MATCH (p:Product)
RETURN p.sku AS sku,
       p.name AS name,
       p.price AS price
ORDER BY price DESC, sku ASC
LIMIT 10
~~~

In this example, `price` determines the primary order; `sku` determines the order among products with the same price. If `sku` is unique and non-null according to the application's data rules, each product has a deterministic position in that ordering. You can enforce uniqueness using a constraint:

~~~cypher
CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE
~~~

A uniqueness constraint prevents duplicate non-null SKU values; the application must still ensure SKU is always populated so the tie-breaker key remains complete.

A deterministic ordering needs to satisfy two conditions:

1. The sorting criteria reflect the business requirement, such as price descending or creation timestamp newest first.
2. The combination of criteria uniquely distinguishes every row in the result set. Commonly, the node's unique key is appended as the final criterion.

The tie-breaker key must be unique at the exact row granularity being returned. If the query returns one row per product, a unique SKU may suffice. If the query returns one row per purchase, SKU is insufficient because a product can appear in multiple purchases; you must include an order identifier or event identifier.

### Handling Duplicate Values and null

When using multiple criteria, write the sort direction explicitly for each criterion so readers can follow the rules easily:

~~~cypher
MATCH (p:Product)
RETURN p.sku AS sku,
       p.name AS name,
       p.price AS price
ORDER BY price DESC, name ASC, sku ASC
~~~

Neo4j sorts `null` values after all other values in ascending order and before all other values in descending order. If a field used in a pagination key can be `null`, define clearly how it should be handled before using it in a cursor or tie-breaker key. For identifying keys, ensure values are always present and unique.

## 3. Paginating with SKIP and LIMIT

`SKIP` skips a given number of initial rows in the established order; `LIMIT` caps the number of rows returned. When combining them, place `ORDER BY` first, followed by `SKIP`, then `LIMIT`:

~~~cypher
MATCH (p:Product)
RETURN p.sku AS sku,
       p.name AS name,
       p.price AS price
ORDER BY price DESC, sku ASC
SKIP 20
LIMIT 10
~~~

The query above sorts the entire list by price descending and SKU ascending, skips the first 20 rows, and returns up to the next 10 rows. That corresponds to page three when each page has 10 rows and pages are 1-indexed.

With `pageSize` rows per page and a 0-based page index `page`, the number of rows to skip is computed as:

~~~text
skip = page * pageSize
~~~

Example with `pageSize = 10`:

| Page index (`page`) | `SKIP` | `LIMIT` |
|---:|---:|---:|
| 0 | 0 | 10 |
| 1 | 10 | 10 |
| 2 | 20 | 10 |
| 3 | 30 | 10 |

In an application, do not concatenate page numbers directly into the Cypher string. Pass them via parameters:

~~~cypher
MATCH (p:Product)
RETURN p.sku AS sku,
       p.name AS name,
       p.price AS price
ORDER BY price DESC, sku ASC
SKIP $skip
LIMIT $limit
~~~

`$skip` and `$limit` are integer parameters passed at query execution time. The application should validate that `skip` is non-negative, `limit` is greater than 0, and enforce a maximum page size according to system policy. Capping page size prevents a single request from accidentally loading excessive data.

Never use `LIMIT` alone and assume Neo4j will return the same subset of records on every run. Without `ORDER BY`, the selected subset of rows can change.

## 4. Paginating the Right Data Unit

A row in a Cypher result does not always correspond to a single node. When a node connects to multiple other nodes, `MATCH` can generate multiple rows for the same source node. Therefore, before placing `SKIP` and `LIMIT`, decide whether the application wants to paginate by node, relationship, or grouped result.

For example, each customer can purchase multiple products:

~~~cypher
MATCH (c:Customer)-[:PURCHASED]->(p:Product)
RETURN c.customerCode AS customerCode,
       p.sku AS sku
ORDER BY customerCode ASC, sku ASC
SKIP $skip
LIMIT $limit
~~~

This query paginates customer–product pairs. A customer with many products can occupy multiple rows and span multiple pages. If the UI needs to paginate customers, select the page of customers first and only then expand their relationships:

~~~cypher
MATCH (c:Customer)
WITH c
ORDER BY c.customerCode ASC
SKIP $skip
LIMIT $limit
OPTIONAL MATCH (c)-[:PURCHASED]->(p:Product)
RETURN c.customerCode AS customerCode,
       c.name AS customerName,
       collect(p.sku) AS productSkus
ORDER BY customerCode ASC
~~~

Here, `SKIP` and `LIMIT` apply to `Customer` nodes before querying related products. `OPTIONAL MATCH` preserves customers who have not purchased any products yet; `collect` gathers SKUs into a list. The final `ORDER BY` establishes the order of returned rows after expansion and aggregation.

If you want each product to appear only once even when multiple links lead to it, consider `DISTINCT` before paginating:

~~~cypher
MATCH (:Customer)-[:PURCHASED]->(p:Product)
WITH DISTINCT p
ORDER BY p.sku ASC
SKIP $skip
LIMIT $limit
RETURN p.sku AS sku,
       p.name AS name
ORDER BY sku ASC
~~~

`DISTINCT` eliminates duplicate rows on the selected variable. The ordering in `WITH` determines which group of products is selected for the page; the final `ORDER BY` determines display order. Placing the limit before or after `DISTINCT` changes the meaning of the results, so arrange the steps to match the exact unit you are paginating.

## 5. Sorting and Limiting After Aggregation

When a query uses aggregate functions such as `count`, `sum`, or `collect`, finish grouping data before sorting and limiting the groups. For example, finding the top 5 products bought by the most customers:

~~~cypher
MATCH (c:Customer)-[:PURCHASED]->(p:Product)
WITH p, count(DISTINCT c) AS customerCount
RETURN p.sku AS sku,
       p.name AS name,
       customerCount
ORDER BY customerCount DESC, sku ASC
LIMIT 5
~~~

`WITH` produces one row per product and counts how many distinct customers bought it. `ORDER BY` sorts by customer count descending; SKU ascending breaks ties among products with the same customer count. `LIMIT 5` therefore selects the top 5 product groups, not the first 5 raw purchase rows.

`ORDER BY` can also control the order of rows fed into a `collect` aggregation:

~~~cypher
MATCH (c:Customer)-[:PURCHASED]->(p:Product)
WITH c, p
ORDER BY c.customerCode ASC, p.name ASC, p.sku ASC
RETURN c.customerCode AS customerCode,
       collect(p.name) AS productNames
ORDER BY customerCode ASC
~~~

In this case, ordering is established in `WITH` before `collect` builds the product list for each customer. If the application requires ordered elements inside a list, sort the input rows feeding the aggregation rather than relying on whatever order `MATCH` happens to emit.

## 6. Offset Pagination vs. Keyset Pagination

### Offset Pagination with SKIP

`SKIP` and `LIMIT` fit interfaces with explicit page numbers, such as page 1, 2, 3. The standard formula is:

~~~text
skip = page * pageSize
limit = pageSize
~~~

The advantage is simple page arithmetic and the ability for users to jump to an arbitrary page. However, when `SKIP` is large, the database must still process and discard many rows before returning the requested page. Deep pages can therefore become expensive.

Offset pagination is also sensitive to data changes between calls. Suppose page one has been fetched, and then a new product is inserted at the top of the list. When the application requests the next page with `SKIP 10`, page boundaries have shifted; a product may be repeated or skipped. A deterministic `ORDER BY` resolves ordering ambiguity, but it does not freeze the dataset between requests.

### Keyset Pagination with a Continuation Key

For large or frequently changing lists, you can use keyset pagination: instead of counting rows to skip, the next request sends the key values from the last row of the previous page as a cursor. For example, sorting products by SKU ascending:

~~~cypher
MATCH (p:Product)
WHERE p.sku > $afterSku
RETURN p.sku AS sku,
       p.name AS name,
       p.price AS price
ORDER BY sku ASC
LIMIT $limit
~~~

For the first page, run the query without the `WHERE` clause. From the next page onward, add `WHERE p.sku > $afterSku` and pass the last SKU of the previous page as `afterSku`. Because SKU is unique and sorted ascending, the query resumes right after that record without skipping over all preceding rows.

If the sort order involves multiple criteria, the cursor must include all tie-breaker values. For example, sorting by name ascending, then SKU ascending:

~~~cypher
MATCH (p:Product)
WHERE p.name > $afterName
   OR (p.name = $afterName AND p.sku > $afterSku)
RETURN p.sku AS sku,
       p.name AS name,
       p.price AS price
ORDER BY name ASC, sku ASC
LIMIT $limit
~~~

The `WHERE` condition expresses lexicographical ordering on the `(name, sku)` pair: take rows whose name is greater than the cursor name, or whose name equals it with a SKU greater than the cursor SKU. Cursor fields must be non-null, share the same comparison rules, and keep the same sort direction across all requests. Prefer keys that are non-null and rarely change; if a sort key changes between page fetches, records can still move across the cursor boundary.

Keyset pagination avoids skipping rows on deep pages and is generally more stable when new records are inserted ahead of the cursor. However, it does not create an immutable snapshot: deleting records, modifying sort keys, or changing relationships can still affect subsequent pages. If business rules require a consistent dataset across multiple calls, design an appropriate snapshot or watermark mechanism.

## 7. Integrating Paginated Queries in Spring Data Neo4j

A repository can use `@Query` to declare Cypher and accept pagination parameters. The example below returns a projection containing only the fields needed for a list view. In a Java project, place `ProductSummary` and `ProductRepository` in two separate files since each file can only have one `public` top-level type:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

import java.math.BigDecimal;
import java.util.List;

public interface ProductSummary {
    String getSku();
    String getName();
    BigDecimal getPrice();
}

public interface ProductRepository
        extends Neo4jRepository<Product, Long> {

    @Query("""
        MATCH (p:Product)
        RETURN p.sku AS sku,
               p.name AS name,
               p.price AS price
        ORDER BY price DESC, sku ASC
        SKIP $skip
        LIMIT $limit
        """)
    List<ProductSummary> findProductPage(
        @Param("skip") long skip,
        @Param("limit") long limit
    );
}
~~~

The aliases `sku`, `name`, and `price` match the getters in the projection. `skip` and `limit` are passed as query parameters; never build Cypher via string concatenation. The example uses `Long` as the `Product` entity ID, while `sku` serves as the business key for deterministic sorting.

In the service layer, compute the offset and validate inputs before calling the repository:

~~~java
public List<ProductSummary> getProductPage(int page, int pageSize) {
    if (page < 0) {
        throw new IllegalArgumentException("page must be non-negative");
    }
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("pageSize must be between 1 and 100");
    }

    long skip = Math.multiplyExact((long) page, pageSize);
    return productRepository.findProductPage(skip, pageSize);
}
~~~

`Math.multiplyExact` detects arithmetic overflow when computing the offset. The `pageSize` limit is an example application policy; production systems should pick thresholds suited to their data volume and UI experience.

With custom queries, check pagination support for your repository type and Spring Data Neo4j version rather than assuming that adding `Pageable` automatically rewrites the query. Passing `skip` and `limit` explicitly as shown makes the Cypher behavior transparent. If the API needs the total record count, design a dedicated count query; never infer the total row count solely from the current page size.

## 8. Performance and Common Pitfalls

`ORDER BY` may need to sort a large result set. When a query is slow, use `EXPLAIN` to inspect the execution plan and `PROFILE` to observe actual row counts, operators, and database work. Several principles help keep queries optimizable:

- Narrow the dataset early with labels, `WHERE` conditions, and suitable indexes before sorting.
- Return only the properties you need; avoid loading entire entity graphs when a screen only displays a few fields.
- Use meaningful, stable sort keys; append a unique key at the end to break ties.
- Paginate after `DISTINCT` or aggregation when the display unit is a node or group rather than individual connection rows.
- For deep pages or frequently changing data, consider cursor-based pagination instead of large `SKIP` values.
- Do not assume an index will always eliminate the sort step; inspect the execution plan of the actual query.

Mistakes to avoid:

**Using LIMIT without ORDER BY.** The page size is capped, but the selected set of records has no guaranteed order.

**Sorting by a non-unique criterion.** `ORDER BY price DESC` leaves the order between identically priced products undefined. Add SKU or an appropriate tie-breaker key.

**Placing LIMIT before DISTINCT or targeting the wrong aggregation level.** Limiting relationship rows before grouping can drop nodes or groups the user expects to see.

**Paginating relationship rows when the UI needs node pagination.** A customer with many products can span multiple rows; paginate customers first and then expand relationships.

**Assuming ORDER BY freezes the dataset across requests.** Deterministic ordering does not prevent new records, deleted records, or updated sort attributes from shifting page boundaries.

**Using a cursor without tie-breaker criteria.** If the cursor only stores a name while multiple products share that name, the next page can skip the remaining products in that name group. The cursor must include the entire combination of keys defining the sort order.

## 9. Self-Check

1. Why is a query with `LIMIT 10` but no `ORDER BY` unsuitable for building a paginated list?
2. If two products have the same price, what additional criterion should be added to make their order deterministic?
3. With `page = 4` and `pageSize = 20`, what is the value of `SKIP`?
4. Does `MATCH (c:Customer)-[:PURCHASED]->(p:Product)` paginate customers or customer–product pairs?
5. When is keyset pagination more suitable than offset pagination? What values must the cursor store if the sort order has two criteria?

**Practice exercise:** Build an API that lists products sorted by price descending. Each page has 15 products; products with the same price must be sorted by SKU ascending. Write the Cypher using `ORDER BY`, `SKIP`, and `LIMIT`; create a repository method taking the two pagination parameters; then describe how to convert the query to keyset pagination for deep pages. Also verify the case of multiple tied-price products and the case where a new product is inserted between two page calls.

When designing lists for a Spring Data Neo4j application, identify the data unit first, establish a deterministic order with a unique tie-breaker key, and then apply limits. Sorting and pagination should accurately reflect both what the UI intends to display and how the data may change while users browse.
