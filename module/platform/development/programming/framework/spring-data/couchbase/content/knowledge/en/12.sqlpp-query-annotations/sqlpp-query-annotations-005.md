# GROUP BY, HAVING, and Aggregations in Couchbase SQL++

> **Lesson Goal:** Distinguish filtering documents with `WHERE` from filtering groups with `HAVING`; use `GROUP BY` with `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, and `ARRAY_AGG`; properly handle `NULL`/`MISSING`; and know how to bring aggregated results into the **Spring Data Couchbase** data access layer.

In the **SPRING_DATA_COUCHBASE** module, Java entities are stored as JSON documents in Couchbase buckets, scopes, and collections. Repository methods or `CouchbaseTemplate` can read documents for business processing; however, for reporting requirements such as "how many products are in each category?", "what is the total inventory value per category?", or "show only groups with at least two products", loading all documents into Java and counting them manually is usually unnecessary. **SQL++** can group and aggregate directly at the Query Service.

SQL++ is the current name of the Couchbase query language, formerly called **N1QL**. For compatibility reasons, Spring Data Couchbase still has expressions named `#n1ql`. Whether you use a Repository, `@Query`, `CouchbaseTemplate`, or lower-level SDK APIs, you still need to understand how SQL++ produces **one result row per group**.

| Component | Effect | Applied at Level |
| --- | --- | --- |
| `WHERE` | Selects documents participating in aggregation | **Per document** before grouping |
| `GROUP BY` | Groups documents sharing the same grouping key | **Set of documents** |
| `COUNT/SUM/AVG/MIN/MAX` | Computes a single value from documents in the group | **Each group**, or the entire set if there is no `GROUP BY` |
| `HAVING` | Keeps or discards groups after evaluating aggregate conditions | **Per group** |
| `ORDER BY/LIMIT` | Sorts and limits the final output | **Result rows** |

## 1. Sample Data and Reporting Requirements

Suppose a store has collection `products` under scope `commerce` and bucket `catalog`. The documents below represent JSON bodies; each document's ID is managed separately by Couchbase.

**Document ID `product::KB-101`**

```json
{
  "sku": "KB-101",
  "category": "keyboard",
  "name": "TKL Keyboard",
  "active": true,
  "price": 1500000,
  "stock": 10,
  "supplier": { "region": "north" }
}
```

**Document ID `product::KB-102`**

```json
{
  "sku": "KB-102",
  "category": "keyboard",
  "name": "Office Keyboard",
  "active": true,
  "price": 900000,
  "stock": 0,
  "supplier": { "region": "south" }
}
```

**Document ID `product::KB-103`**

```json
{
  "sku": "KB-103",
  "category": "keyboard",
  "name": "Legacy Model Keyboard",
  "active": false,
  "price": 2100000,
  "stock": 5,
  "supplier": { "region": "north" }
}
```

**Document ID `product::MS-201`**

```json
{
  "sku": "MS-201",
  "category": "mouse",
  "name": "Office Mouse",
  "active": true,
  "price": 450000,
  "stock": 7,
  "supplier": { "region": "south" }
}
```

**Document ID `product::MS-202`**

```json
{
  "sku": "MS-202",
  "category": "mouse",
  "name": "Wireless Mouse",
  "active": true,
  "price": 800000,
  "stock": null,
  "supplier": { "region": "south" }
}
```

**Document ID `product::HS-301`**

```json
{
  "sku": "HS-301",
  "category": "headset",
  "name": "Gaming Headset",
  "active": true,
  "price": 1250000,
  "stock": 5,
  "supplier": { "region": "north" }
}
```

**Document ID `product::HS-302`**

```json
{
  "sku": "HS-302",
  "category": "headset",
  "name": "Display Headset",
  "active": true,
  "price": null,
  "stock": 3,
  "supplier": {}
}
```

There are **7 documents**, of which **6 documents are active** (`active = true`). KB-103 is disabled. HS-302 has `price: null` and lacks `supplier.region`. MS-202 has `stock: null`. These states are critical when computing `COUNT`, `AVG`, and other aggregations.

The examples use the full keyspace path:

```sql
FROM `catalog`.`commerce`.`products` AS p
```

Here `catalog` is the bucket, `commerce` is the scope, `products` is the collection, and `p` is the document alias. Appropriate query permissions and indexes are required to execute these in a real environment.

## 2. `GROUP BY`: Turning Multiple Documents Into One Row Per Group

Without `GROUP BY`, the following query returns **one row per active document**:

```sql
SELECT p.sku, p.category
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
ORDER BY p.category, p.sku;
```

The result contains 6 rows: HS-301, HS-302, KB-101, KB-102, MS-201, and MS-202.

When you want to **count the documents in each category**, use `GROUP BY`:

```sql
SELECT p.category AS category,
       COUNT(*) AS productCount
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category
ORDER BY category;
```

Expected output:

```json
[
  { "category": "headset", "productCount": 2 },
  { "category": "keyboard", "productCount": 2 },
  { "category": "mouse", "productCount": 2 }
]
```

To understand the query, follow the data flow:

```mermaid
flowchart TD
    A["Collection products: 7 documents"] --> B["WHERE active = true"]
    B --> C["6 documents remaining"]
    C --> D["GROUP BY category"]
    D --> E["headset: 2"]
    D --> F["keyboard: 2"]
    D --> G["mouse: 2"]
    E --> H["COUNT(*) per group"]
    F --> H
    G --> H
    H --> I["SELECT and ORDER BY: 3 result rows"]
```

`WHERE` excluded KB-103 **before** the grouping step. Thus `keyboard` has only 2 active documents, even though the entire collection has 3 keyboards.

### `GROUP BY` Does Not Aggregate Numbers Automatically

`GROUP BY` defines the **grouping key**; to count, sum, or average, you must declare aggregate functions in `SELECT` or `HAVING`. You can group by multiple keys:

```sql
SELECT p.category AS category,
       p.active AS active,
       COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category, p.active
ORDER BY category, active;
```

Here each pair (`category`, `active`) forms a group. For keyboard, there will be an `active = false` group containing KB-103 and an `active = true` group containing KB-101 and KB-102.

You can also group by **nested JSON paths**, not just root-level fields:

```sql
SELECT p.supplier.region AS supplierRegion,
       COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
WHERE p.supplier.region IS VALUED
GROUP BY p.supplier.region
ORDER BY supplierRegion;
```

The `IS VALUED` condition excludes HS-302 because it lacks the `supplier.region` field. The remaining groups reflect each document's `north` or `south` value.

### Selecting Fields in Results After Grouping

After `GROUP BY p.category`, each result row represents **the entire group**, no longer an arbitrary individual document. In `SELECT`, choose the grouping key, expressions consistent with the grouping key, or aggregate values:

```sql
-- Valid: grouping key + aggregated value.
SELECT p.category AS category, COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category;
```

Avoid arbitrarily selecting an individual document's `p.sku` alongside `COUNT(*)` without defining how to aggregate `sku`: a single group can contain multiple SKUs. If you need each group's list of SKUs, use `ARRAY_AGG(p.sku)`; if you need a single representative metric, use `MIN` or `MAX` according to business logic.

## 3. Common Aggregate Functions

| Function | Purpose | Example |
| --- | --- | --- |
| `COUNT(*)` or `COUNT(1)` | Counts input rows in the group | Number of products in a category |
| `COUNT(expr)` | Counts values of `expr` that are not `NULL/MISSING` | Number of products that have a price |
| `COUNT(DISTINCT expr)` | Counts distinct values | Number of distinct categories |
| `SUM(expr)` | Sums numeric values | Total list price or total quantity |
| `AVG(expr)` | Average of valid numeric values | Average list price |
| `MIN(expr)`, `MAX(expr)` | Minimum/maximum value | Lowest and highest price |
| `ARRAY_AGG(expr)` | Collects values into an array | List of SKUs in each category |

Example with multiple calculations in the same query:

```sql
SELECT p.category AS category,
       COUNT(*) AS totalProducts,
       COUNT(p.price) AS pricedProducts,
       SUM(p.price) AS sumPrice,
       AVG(p.price) AS avgPrice,
       MIN(p.price) AS minPrice,
       MAX(p.price) AS maxPrice
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category
ORDER BY category;
```

Expected output for the sample data:

| Category | `totalProducts` | `pricedProducts` | `sumPrice` | `avgPrice` | `minPrice` | `maxPrice` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| headset | 2 | 1 | 1,250,000 | 1,250,000 | 1,250,000 | 1,250,000 |
| keyboard | 2 | 2 | 2,400,000 | 1,200,000 | 900,000 | 1,500,000 |
| mouse | 2 | 2 | 1,250,000 | 625,000 | 450,000 | 800,000 |

**Important explanation:** HS-302 has `price: null`, so `COUNT(*)` for the headset group is **2**, while `COUNT(p.price)` is only **1**. `AVG(p.price)` is **1,250,000**, not 625,000: `NULL/MISSING` values do not contribute to averaging numeric values.

### `COUNT(*)`, `COUNT(1)`, and `COUNT(field)`

Illustrative example at the entire collection level:

```sql
SELECT COUNT(*) AS allDocuments,
       COUNT(1) AS allRows,
       COUNT(p.price) AS documentsWithPrice
FROM `catalog`.`commerce`.`products` AS p;
```

With the sample dataset, `allDocuments = 7`, `allRows = 7`, and `documentsWithPrice = 6`. `COUNT(1)` counts every row because the constant expression `1` always has a value on every row; `COUNT(p.price)` excludes HS-302 whose price is `NULL`.

If a document lacks `price` altogether, `COUNT(p.price)` will not count that document either. Therefore, when a report needs both **total products** and **products with a declared price**, use two separate counts.

### `COUNT(DISTINCT ...)`: Removing Duplicate Values

```sql
SELECT COUNT(DISTINCT p.category) AS distinctCategories
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true;
```

The result is **3**: `headset`, `keyboard`, and `mouse`. `DISTINCT` operates on the expression's values, not on document IDs.

In real-world reporting, using `DISTINCT` can increase resource cost compared to standard counting; check indexes and data scale when the value set is large.

### `SUM` and `AVG` Are Not Always the Business Metric You Want

`SUM(p.price)` sums **each document's price**. It is not total inventory value. If the goal is "list price multiplied by stock quantity", the expression must change:

```sql
SELECT p.category AS category,
       SUM(p.price * p.stock) AS stockValue
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
  AND ISNUMBER(p.price)
  AND ISNUMBER(p.stock)
GROUP BY p.category
ORDER BY category;
```

This query **excludes documents missing a valid numeric price or stock** from the calculation: MS-202 (`stock: null`) and HS-302 (`price: null`) do not contribute. This is an acceptable business policy if the report uses only complete data; if you want to track data-quality issue counts, create a separate data-quality metric.

Expected output: headset = **6,250,000** (1,250,000 × 5), keyboard = **15,000,000** (1,500,000 × 10 + 900,000 × 0), mouse = **3,150,000** (450,000 × 7). Do not automatically treat `stock: null` as `0` if "not yet inventoried" differs from "out of stock".

## 4. `HAVING`: Filtering Groups After Aggregation

Requirement: **only retrieve categories whose total list price of active products is 2 million or more**. Because the condition relies on `SUM`, it must go in `HAVING`:

```sql
SELECT p.category AS category,
       SUM(p.price) AS sumPrice,
       COUNT(*) AS productCount
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category
HAVING SUM(p.price) >= 2000000
ORDER BY sumPrice DESC;
```

With the sample data, only the **keyboard** group has `sumPrice = 2,400,000`, so the result is one row.

### `WHERE` and `HAVING` Cannot Directly Replace Each Other

| Need | Where Should the Condition Go? | Reason |
| --- | --- | --- |
| Include only active products | `WHERE p.active = true` | Discards unneeded documents before grouping |
| Include only products priced over 500,000 | `WHERE p.price > 500000` | Filters each input document |
| Keep only categories with at least 2 products | `HAVING COUNT(*) >= 2` | The count is meaningful only after grouping |
| Keep only categories with average price over 1 million | `HAVING AVG(p.price) > 1000000` | Average is computed per group |
| Keep only categories with total price over 2 million | `HAVING SUM(p.price) > 2000000` | Sum is a property of the whole group |

Example combining both:

```sql
SELECT p.category AS category,
       COUNT(*) AS total,
       AVG(p.price) AS averagePrice
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category
HAVING COUNT(*) >= 2
   AND AVG(p.price) >= 1200000
ORDER BY averagePrice DESC, category ASC;
```

The result includes **headset** (1,250,000) and **keyboard** (1,200,000). The mouse group has two products, but its average price is only 625,000.

### Avoid Putting Aggregates in `WHERE`

```sql
-- Wrong logical evaluation order: WHERE is not the place to filter COUNT results.
SELECT p.category, COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
WHERE COUNT(*) >= 2
GROUP BY p.category;
```

Move the count condition down to `HAVING`:

```sql
SELECT p.category AS category, COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category
HAVING COUNT(*) >= 2;
```

If you only need to inspect a subset, still place the subset selection condition in `WHERE`. This layout is both semantically right and reduces the amount of data to aggregate.

### Counting After Filtering Differs from Counting All Then Filtering Groups

The two queries below have different meanings:

```sql
-- Each group counts active=true documents.
SELECT p.category, COUNT(*) AS activeCount
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category;
```

```sql
-- Each group counts all documents, then keeps only groups with at least
-- one active=true document.
SELECT p.category, COUNT(*) AS totalCount
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category
HAVING SUM(CASE WHEN p.active = true THEN 1 ELSE 0 END) > 0;
```

In the sample data, the keyboard group in the first query has `activeCount = 2`, while in the second query it has `totalCount = 3`. Both return the keyboard category, yet **the quantity being measured differs**.

## 5. Conditional Aggregation: `CASE` Inside Aggregate Functions

In multi-metric reports, you sometimes need to **count all products** and **count active products** in the same row. Instead of excluding documents in `WHERE`, use `CASE`:

```sql
SELECT p.category AS category,
       COUNT(*) AS totalProducts,
       SUM(CASE
             WHEN p.active = true THEN 1
             ELSE 0
           END) AS activeProducts,
       SUM(CASE
             WHEN p.stock = 0 THEN 1
             ELSE 0
           END) AS outOfStockProducts
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category
ORDER BY category;
```

Output:

| Category | Total Products | Active | Out of Stock (`stock = 0`) |
| --- | ---: | ---: | ---: |
| headset | 2 | 2 | 0 |
| keyboard | 3 | 2 | 1 |
| mouse | 2 | 2 | 0 |

For MS-202, `stock: null` does not mean out of stock, so it is not counted in `outOfStockProducts`. If the requirement also asks for products with **unknown stock**, create a separate metric:

```sql
SELECT p.category AS category,
       SUM(CASE
             WHEN p.stock IS NOT VALUED THEN 1
             ELSE 0
           END) AS unknownStockProducts
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category;
```

The mouse group has `unknownStockProducts = 1`, while the remaining groups are 0. This preserves data-quality visibility instead of mixing `NULL/MISSING` into out-of-stock counts.

## 6. `NULL`, `MISSING`, and Invalid Values in Aggregates

JSON in Couchbase is semi-structured: documents can have `null` values or lack a field. To interpret metrics accurately:

| Case | `COUNT(*)` | `COUNT(p.price)` | `SUM/AVG(p.price)` |
| --- | --- | --- | --- |
| Document with `price = 100` | Counts 1 | Counts 1 | Contributes 100 |
| Document with `price = null` | Counts 1 | Does not count price | Contributes no numeric value |
| Document without `price` | Counts 1 | Does not count price | Contributes no numeric value |
| Document with `price = 0` | Counts 1 | Counts 1 | Contributes 0 |

In the sample dataset, `AVG(p.price)` for headset is **not** the average of `1,250,000` and `0`, because HS-302 has a `NULL` price. If business rules **explicitly** treat `NULL/MISSING` prices as `0`, write it explicitly:

```sql
SELECT p.category,
       AVG(COALESCE(p.price, 0)) AS averageWithZeroDefault
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category;
```

Then the headset group has `averageWithZeroDefault = 625000`. This is **a different metric** from `AVG(p.price)` and must be named clearly in reports. In pricing systems, "price not yet set" usually should not be interpreted as "selling for 0".

### Checking Numeric Types Before Summing/Averaging

A malformed document might contain `"price": "800000"` (a string) instead of a number. Do not assume aggregates will automatically treat it as valid numeric data. You can add a predicate:

```sql
SELECT p.category,
       COUNT(*) AS pricedDocuments,
       AVG(p.price) AS averagePrice
FROM `catalog`.`commerce`.`products` AS p
WHERE ISNUMBER(p.price)
GROUP BY p.category;
```

If you need to know how many documents have invalid prices, do not filter them out in `WHERE`; use conditional aggregation instead:

```sql
SELECT p.category AS category,
       COUNT(*) AS total,
       SUM(CASE
             WHEN p.price IS NOT VALUED THEN 1
             ELSE 0
           END) AS missingOrNullPrice,
       SUM(CASE
             WHEN p.price IS VALUED
                  AND NOT ISNUMBER(p.price)
             THEN 1
             ELSE 0
           END) AS invalidPriceType
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category;
```

With the sample data, `headset` has `missingOrNullPrice = 1` and `invalidPriceType = 0`. This aggregation pattern is helpful for monitoring data quality before generating revenue or inventory reports.

### Grouping Keys Can Also Be Missing

HS-302 lacks `supplier.region`. When grouping directly by this field, anticipate cases where the grouping value is absent rather than assuming every document has a `region`:

```sql
SELECT COALESCE(p.supplier.region, "unknown") AS region,
       COUNT(*) AS products
FROM `catalog`.`commerce`.`products` AS p
GROUP BY COALESCE(p.supplier.region, "unknown")
ORDER BY region;
```

The output categorizes them into `north = 3`, `south = 3`, and `unknown = 1`. Here `COALESCE` combines both `NULL` and `MISSING` under the label `unknown` **by explicit business choice**.

If `NULL` and `MISSING` mean different things, do not merge them with `COALESCE`. Use `CASE WHEN p.supplier.region IS MISSING ... WHEN ... IS NULL ...` in the grouping key expression to keep the states separate.

### Result When No Documents Match

These two query shapes do not behave identically:

```sql
-- Aggregate without GROUP BY: still produces a summary row.
SELECT COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "nonexistent";
```

```sql
-- With GROUP BY: no documents means no groups are generated.
SELECT p.category AS category, COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "nonexistent"
GROUP BY p.category;
```

The first returns `total = 0` in a summary row. The second returns **0 rows**, because no group is formed. When writing an API, never assume a `GROUP BY` query always returns a row containing zero.

## 7. `ARRAY_AGG`: Returning Lists of Values per Group

Not every report only needs a single number. `ARRAY_AGG` collects values into an array:

```sql
SELECT p.category AS category,
       COUNT(*) AS total,
       ARRAY_AGG(p.sku) AS skuList
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category
ORDER BY category;
```

The result can look like:

```json
[
  {
    "category": "headset",
    "total": 2,
    "skuList": ["HS-301", "HS-302"]
  },
  {
    "category": "keyboard",
    "total": 2,
    "skuList": ["KB-101", "KB-102"]
  },
  {
    "category": "mouse",
    "total": 2,
    "skuList": ["MS-201", "MS-202"]
  }
]
```

**Element ordering inside `skuList` in the example is illustrative only.** The outer `ORDER BY category` sorts **the group rows**, and does not guarantee ordering of elements inside arrays produced by `ARRAY_AGG`. If users need deterministic SKU ordering, sort the array at an appropriate step using supported APIs/functions, or construct a query strategy that ensures ordering before returning results.

Use `ARRAY_AGG(DISTINCT p.sku)` when you only want unique values within each group. On sample documents with unique SKUs, `DISTINCT` does not change the result, though it can add processing cost on large datasets.

## 8. `ORDER BY`, `LIMIT`, and Pagination After Aggregation

To display the **top two categories by total list price**:

```sql
SELECT p.category AS category,
       SUM(p.price) AS sumPrice
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category
ORDER BY sumPrice DESC, category ASC
LIMIT 2;
```

With the sample data, `keyboard` comes first (2,400,000), followed by `headset` and `mouse` tied at 1,250,000; the secondary sort `category ASC` selects `headset` for second place.

Without a deterministic tie-breaker when multiple groups have equal values, `LIMIT` output can be unstable. For pagination, you can use `LIMIT` and `OFFSET` after `ORDER BY`, though with many groups consider sorting cost and API pagination strategy.

Do not misinterpret `LIMIT` as limiting the number of documents in a group without understanding execution order: in the query above, `LIMIT 2` limits **the number of returned group rows**, not the input documents before `GROUP BY`.

## 9. Using Aggregations With Spring Data Couchbase

### First: Aggregate Results Do Not Resemble an Entity

In Spring Data Couchbase, a `Product` document typically has fields such as `id`, `sku`, `category`, `price`, and `stock`. The output of:

```sql
SELECT p.category AS category,
       COUNT(*) AS totalProducts,
       AVG(p.price) AS averagePrice
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category;
```

consists of **summary rows** containing `category`, `totalProducts`, and `averagePrice`. They are not product documents and lack a specific product's document ID/CAS. Therefore, do not try to map an aggregated row to `Product` by applying the `#{#n1ql.selectEntity}` template meant for **full entities**.

Normally, Repositories can declare custom queries using a **projection/DTO** matching the result row shape. However, exact projection mapping support in `@Query` depends on the Spring Data Couchbase version and converter configuration; verify by testing against your project's actual version during integration.

### Example `@Query` Returning a Summary Projection

Minimal entity:

```java
import java.math.BigDecimal;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("commerce")
@Collection("products")
public class Product {
    @Id
    private String id;
    private String sku;
    private String category;
    private Boolean active;
    private BigDecimal price;
    private Integer stock;

    public Product() {}

    // Add getters/setters or constructors per application design.
}
```

Projection for aggregated results:

```java
public interface CategorySummary {
    String getCategory();
    Long getTotalProducts();
    Double getAveragePrice();
}
```

Repository declaring the aggregated `SELECT` and parameters for `WHERE`/`HAVING`:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    @Query("SELECT p.category AS category, "
         + "COUNT(*) AS totalProducts, "
         + "AVG(p.price) AS averagePrice "
         + "FROM `catalog`.`commerce`.`products` AS p "
         + "WHERE p.active = $enabled "
         + "GROUP BY p.category "
         + "HAVING COUNT(*) >= $minCount")
    List<CategorySummary> summarizeByCategory(
        @Param("enabled") boolean enabled,
        @Param("minCount") long minCount
    );
}
```

Invocation example:

```java
List<CategorySummary> summaries =
    productRepository.summarizeByCategory(true, 2);
```

**Checks to perform when integrating this code into a project:**

1. Ensure the `products` collection is dedicated to the data type being aggregated; if multiple entity types share the collection, add a document type condition compatible with Spring Data's mapping.
2. Aliases `category`, `totalProducts`, and `averagePrice` must match property names in the projection.
3. Verify the numeric types returned by the Query Service and your Spring Data version's converters (for example, `COUNT` returns a large integer, while `AVG` usually returns a floating-point number).
4. Test actual mapping using an aggregation with known results; if the projection mechanism is unsuitable, opt for DTO mapping via the SDK or a custom query.

**Important:** this `@Query` uses pure SQL++ with an explicit collection path and reporting projection. `#{#n1ql.selectEntity}` should not be combined with `SELECT COUNT(*) ...` because it generates a selection intended for mapping **a single entity document**, whereas each summary row represents an entire group.

### When You Need Exact Control Over Results: Couchbase Java SDK

If an aggregation query is complex, projections do not fit the Repository mechanism, or you need strict control over return types, you can execute SQL++ via the SDK and map DTOs manually. Example service using a configured `Cluster`:

```java
import java.util.ArrayList;
import java.util.List;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public class CategoryReportService {
    private final Cluster cluster;

    public CategoryReportService(Cluster cluster) {
        this.cluster = cluster;
    }

    public record CategoryCount(String category, long total) {}

    public List<CategoryCount> countActiveByCategory(long minCount) {
        String sql = """
            SELECT p.category AS category, COUNT(*) AS total
            FROM `catalog`.`commerce`.`products` AS p
            WHERE p.active = $enabled
            GROUP BY p.category
            HAVING COUNT(*) >= $minCount
            ORDER BY category
            """;

        JsonObject params = JsonObject.create()
                .put("enabled", true)
                .put("minCount", minCount);

        QueryResult result = cluster.query(
            sql,
            queryOptions().parameters(params)
        );

        List<CategoryCount> output = new ArrayList<>();
        for (JsonObject row : result.rowsAsObject()) {
            output.add(new CategoryCount(
                row.getString("category"),
                row.getLong("total")
            ));
        }
        return output;
    }
}
```

This example uses **Java 17+** due to text blocks and `record`. In Spring Boot, `Cluster` should be created/managed by the appropriate SDK configuration. Do not open a new Cluster connection per request. Here `$enabled` and `$minCount` are **SQL++ parameters** bound by the SDK. They substitute **values**, not bucket, scope, collection names, or syntax fragments.

If an asynchronous API is required, pick the reactive approach supported by your project (Spring Data `ReactiveCouchbaseRepository`, reactive template, or SDK reactive API). Switching from synchronous to reactive does not change the semantics of `GROUP BY`, `HAVING`, or `NULL/MISSING` handling.

### Where Does `CouchbaseTemplate` Fit In?

`CouchbaseTemplate` is convenient for entity mapping operations and document queries, especially when building dynamic filters. Grouped `COUNT/SUM/AVG` results are **reporting projections**, so verify how your project version's Template API maps that kind of result. When there is no clean, easily verifiable mapping path, executing SQL++ directly through the SDK with a dedicated reporting DTO is a clear choice.

## 10. Indexes and Performance for `GROUP BY` Queries

Aggregate queries often process many documents, so performance depends on indexes, group cardinality, and filter conditions. For reports that frequently filter on `active`, group by `category`, and read `price`, you can start with a secondary index:

```sql
CREATE INDEX idx_products_active_category_price
ON `catalog`.`commerce`.`products`(
    active, category, price
);
```

This index is **an example to evaluate**, not guaranteed optimal for every case. The Query Service may choose different index scan, document fetch, grouping, and sorting plans depending on data and predicates. Always inspect the plan:

```sql
EXPLAIN
SELECT p.category AS category,
       COUNT(*) AS total,
       AVG(p.price) AS avgPrice
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category
HAVING COUNT(*) >= 2
ORDER BY avgPrice DESC;
```

Evaluate three cost areas:

- **Data reading:** does `WHERE` filter early enough using index keys, or does it still have to fetch many irrelevant documents?
- **Aggregation:** how many documents enter grouping, how many groups are created, and do `COUNT(DISTINCT ...)` or `ARRAY_AGG` create memory pressure?
- **Sorting and returning results:** does `ORDER BY` on an aggregate metric have to sort many groups, and does `LIMIT` reduce network payload size?

### Common Performance Pitfalls

Do not conclude "the query is fast" from a 7-document dataset alone. Over millions of documents, the same query can consume far more I/O and memory. Typically you should benchmark with production-like data volumes, analyze `EXPLAIN`, monitor the Query Service, and test indexes reflecting real workloads.

If you only need **a document with a specific ID**, never run `GROUP BY`: a Key/Value operation by ID is far more suitable. If you need multi-dimensional summary tables refreshed continuously, weigh query frequency against precomputing/materializing metrics and the cost of keeping aggregated data synchronized.

### Impact of Scan Consistency on Aggregations

Couchbase indexes update asynchronously relative to Key/Value writes. A newly saved document may not yet be counted by `COUNT(*)` or `SUM(...)` if the query uses `NOT_BOUNDED` scan consistency. `REQUEST_PLUS` waits for the index to catch up with changes prior to the request, at the cost of higher latency.

When displaying counts or inventory totals, explicitly define **how fresh the data must be** for the business. Near-real-time dashboards may tolerate slight update lag; an inventory allocation decision should not rely solely on an aggregate report that might lag behind recent writes.

**CAS** helps detect document update conflicts, **TTL** determines document expiration, and **transactions** handle groups of changes needing atomicity. They do not automatically turn SQL++ reporting results into an instant snapshot across all operations; choose appropriate consistency levels and business workflows.

## 11. Common Reporting Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `COUNT(p.price)` is smaller than `COUNT(*)` | Some documents have `price: null` or lack `price` | Use `COUNT(*)` for total documents; use `COUNT(price)` for present values |
| `AVG(price)` is higher than expected when expecting nulls to act as 0 | `AVG` ignores missing/null values | Define how missing prices are treated; use `COALESCE` only when business rules allow |
| `WHERE COUNT(*) > 1` causes an error | `WHERE` filters individual documents before groups exist | Move the aggregate condition to `HAVING` |
| Total active keyboards is 2 instead of 3 | `WHERE active = true` filters documents before grouping | Check input scope; do not confuse with total document count |
| Using `SUM(price)` to infer inventory value | Omits the `stock` factor | Compute `SUM(price * stock)` on documents with valid numeric data |
| `HAVING` returns fewer groups than expected | Post-aggregation condition filters groups out | Check `GROUP BY` output alone before adding `HAVING` |
| `GROUP BY` returns nothing when filtering a nonexistent category | No documents exist to form any group | Distinguish 0 group rows from 1 row with `COUNT(*) = 0` in ungrouped aggregation |
| `ARRAY_AGG` produces SKU arrays in an unexpected order | Outer `ORDER BY` only sorts group rows | Design a dedicated step to sort array elements |
| Repository returns wrong projection or fails mapping | Summary rows lack full entity metadata; converter/DTO mismatch | Use a matching projection and test your version, or map explicitly via SDK |
| Workbench returns data but Repository produces different results | Different scope/collection, parameters, discriminator filter, or scan consistency | Compare the actual SQL++ and documents saved by Spring Data |
| Aggregate query slows down as document count grows | Scanning too many documents, high-cardinality grouping keys, or sorting many groups | Check indexes, `EXPLAIN`, and input row count |
| Aggregated figures do not reflect recent writes | Query index updates asynchronously under `NOT_BOUNDED` | Evaluate `REQUEST_PLUS` or design consistency according to business needs |

## 12. Practice Exercises With Answers

The following exercises use the **seven documents** from Section 1. When running them, create the corresponding collection, insert the exact JSON documents, and prepare suitable secondary indexes.

### Exercise 1 — Count Total Products by Category

**Requirement:** Include disabled products as well. Return the category and total document count.

```sql
SELECT p.category AS category,
       COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category
ORDER BY category;
```

**Answer:** headset = 2, keyboard = 3, mouse = 2. Do not use `WHERE active = true` since the requirement covers all statuses.

### Exercise 2 — Categories With at Least Two Active Products

**Requirement:** Filter products by `active = true` and keep only groups with at least two documents.

```sql
SELECT p.category AS category,
       COUNT(*) AS activeProducts
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
GROUP BY p.category
HAVING COUNT(*) >= 2
ORDER BY category;
```

**Answer:** headset = 2, keyboard = 2, mouse = 2. `WHERE` filters documents first; `HAVING` filters groups afterward.

### Exercise 3 — Groups With Average Price of 1 Million or Higher

**Requirement:** Include only active products and count only valid numeric prices.

```sql
SELECT p.category AS category,
       COUNT(*) AS pricedProducts,
       AVG(p.price) AS averagePrice
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
  AND ISNUMBER(p.price)
GROUP BY p.category
HAVING AVG(p.price) >= 1000000
ORDER BY averagePrice DESC;
```

**Answer:** headset (1 priced product, average 1,250,000) and keyboard (2 priced products, average 1,200,000). Headset's `pricedProducts` is **1**, even though headset has **2 active products**; that is the effect of `ISNUMBER(p.price)` in `WHERE`.

### Exercise 4 — Find Groups With Documents Missing a Declared Price

**Requirement:** For each category, return the number of documents where `price` is `NULL` or `MISSING`; keep only groups with at least one such document.

```sql
SELECT p.category AS category,
       SUM(CASE
             WHEN p.price IS NOT VALUED THEN 1
             ELSE 0
           END) AS unknownPriceCount
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category
HAVING SUM(CASE
             WHEN p.price IS NOT VALUED THEN 1
             ELSE 0
           END) >= 1;
```

**Answer:** the headset group has `unknownPriceCount = 1` because HS-302 has `price: null`. This exercise illustrates why data-quality reporting should track a separate metric rather than turning all missing prices into `0`.

### Exercise 5 — Category With Highest Total Inventory Value

**Requirement:** Include only active products; price and stock must be valid numbers.

```sql
SELECT p.category AS category,
       SUM(p.price * p.stock) AS stockValue
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
  AND ISNUMBER(p.price)
  AND ISNUMBER(p.stock)
GROUP BY p.category
ORDER BY stockValue DESC, category ASC
LIMIT 1;
```

**Answer:** keyboard with `stockValue = 15,000,000`. This result excludes KB-103 because it is inactive.

### Exercise 6 — Explain the Difference Between Two Queries

**Query A:**

```sql
SELECT p.category, COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
WHERE p.price > 1000000
GROUP BY p.category;
```

**Query B:**

```sql
SELECT p.category, COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category
HAVING AVG(p.price) > 1000000;
```

**Answer:** A counts **documents priced over 1 million** in each category. B counts **all documents in each category**, then keeps categories whose **average price** exceeds 1 million. Because B has no `WHERE active = true`, KB-103 still belongs to the keyboard group when computing the average and total count; because HS-302 has `price: null`, it does not contribute to the average, yet it is still included in `COUNT(*)` for the headset group.

## 13. Knowledge Self-Check

1. What is the core difference between `WHERE` and `HAVING`? **`WHERE` filters documents before grouping; `HAVING` filters groups after aggregates are evaluated.**
2. Why does `COUNT(*)` differ from `COUNT(p.price)`? **`COUNT(*)` counts rows; `COUNT(p.price)` counts only rows where the `price` expression has a value other than `NULL/MISSING`.**
3. Does `AVG(p.price)` default null prices to 0? **No.** Only use `COALESCE(p.price, 0)` if that is an explicit business rule.
4. When should you use `COUNT(DISTINCT p.category)`? **When you need to count distinct category values**, rather than the number of products.
5. Why should `ARRAY_AGG(p.sku)` and `COUNT(*)` have different return types in Java? **One result is an array of values, while the other is a count.** You need a compatible DTO/projection.
6. Why can a `GROUP BY` query return 0 rows? **No documents pass `WHERE`, so no groups are formed.**
7. Is an aggregate result a full `Product` document? **No.** It represents group statistics and has no individual product ID/CAS.
8. Why inspect `EXPLAIN`? **To verify how the Query Service scans indexes, groups, and sorts over real data.**

## Official References

- [Couchbase SQL++ — GROUP BY](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/groupby.html): grouping syntax and grouping key semantics.
- [Couchbase SQL++ — HAVING](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/having.html): group filtering conditions.
- [Couchbase SQL++ — Aggregate Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/aggregatefun.html): `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `ARRAY_AGG`.
- [Couchbase SQL++ — SELECT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/selectintro.html): query clauses and result structure.
- [Couchbase SQL++ — Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing.html): indexing strategies supporting queries.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, result mapping, projections, and parameters.
- [Couchbase Java SDK — Query](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): executing queries and reading results with the Java SDK.

**Remember:** `WHERE` determines **participating documents**, `GROUP BY` determines **groups**, `COUNT/SUM/AVG` functions compute **metrics**, `HAVING` determines **qualifying groups**, and `ORDER BY/LIMIT` controls what rows are displayed. In Spring Data Couchbase, aggregate results should be mapped to an appropriate **reporting projection/DTO** and verified alongside indexes, data freshness, and the application's consistency requirements.
