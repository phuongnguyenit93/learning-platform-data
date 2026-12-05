# Declaring Queries With @Query in Spring Data Couchbase

> **Goal:** Know when to declare `@Query` instead of letting Spring Data derive a query from the method name; write SQL++ with `#{#n1ql.selectEntity}`, `#{#n1ql.filter}`, and `$1`/`$name` parameters; and understand entity mapping, result limiting, index usage, and data freshness control.

In the **SPRING_DATA_COUCHBASE** module, the data access layer connects Java objects with Couchbase JSON documents through **document mapping**, **Repositories**, and **CouchbaseTemplate**. Alongside ID-based operations using the Key/Value API, applications often search for documents by price, category, status, or nested JSON properties. These conditions are processed by the Couchbase Query Service using **SQL++** (formerly named **N1QL**).

Spring Data Couchbase can automatically derive queries from method names such as `findByCategory(String category)`. When search conditions are complex, require `ANY` over arrays, use specific SQL++ expressions, or require exact control over the statement, we declare the query on the Repository method using the **`@Query`** annotation.

The core distinction: **`@Query` is a Spring Data annotation**, **SQL++ is the language Couchbase executes**, and **`#{#n1ql...}` is a SpEL expression that Spring Data substitutes before sending the statement**.

## 1. When Do You Need `@Query`?

| Need | Suitable Approach | Reason |
| --- | --- | --- |
| Read a single document with known ID | Repository `findById(id)` or Key/Value API | No need to scan via a search query |
| Simple filtering by a few attributes | Derived query such as `findByCategoryAndActive(...)` | Method name stays short and readable |
| Nested JSON filtering, array checks, or complex expressions | `@Query` | Write SQL++ conditions directly |
| Many dynamic conditions from a search form | `CouchbaseTemplate` or a suitable query builder | Easy to compose validated conditions |
| Summary reports with `COUNT/SUM/GROUP BY` | SQL++ with DTO/projection or SDK | Results are summary rows, not full entity documents |
| Asynchronous, non-blocking streams | Reactive Repository/Template | Changes how data is received and processed, not SQL++ syntax |

`@Query` is especially appropriate when a method has **clear business intent**, but expressing it purely through a `findBy...` name would be overly long or lack support for required SQL++ features.

Static queries are usually preferable to dynamically concatenated strings: the method clearly exposes the filtered fields, input parameters, and return type, making index verification and debugging easier.

## 2. Preparing Sample Data and the Java Entity

Suppose an e-commerce application configures Couchbase with:

| Component | Illustrative Name |
| --- | --- |
| Bucket | `catalog` |
| Scope | `commerce` |
| Collection | `products` |
| Entity | `Product` |
| Repository | `ProductRepository` |

Several sample documents are stored with IDs independent of the JSON body:

**Document ID: `product::KB-100`**

```json
{
  "sku": "KB-100",
  "category": "keyboard",
  "name": "TKL Mechanical Keyboard",
  "price": 1500000,
  "active": true,
  "specs": { "connection": "wired", "layout": "TKL" },
  "tags": ["gaming", "mechanical"]
}
```

**Document ID: `product::KB-200`**

```json
{
  "sku": "KB-200",
  "category": "keyboard",
  "name": "Wireless Keyboard",
  "price": 1900000,
  "active": true,
  "specs": { "connection": "wireless", "layout": "75%" },
  "tags": ["office", "wireless"]
}
```

**Document ID: `product::MS-100`**

```json
{
  "sku": "MS-100",
  "category": "mouse",
  "name": "Office Mouse",
  "price": 450000,
  "active": false,
  "specs": { "connection": "wireless" },
  "tags": ["office", "wireless"]
}
```

**Document ID: `product::HS-100`**

```json
{
  "sku": "HS-100",
  "category": "headset",
  "name": "Basic Headset",
  "price": 800000,
  "active": true,
  "specs": {},
  "tags": []
}
```

These JSON objects show **business data**. When saved via Spring Data Couchbase, documents may also receive an entity type discriminator field (usually `_class`). This becomes important when using `#{#n1ql.filter}`.

Example entity using Spring Data Couchbase:

```java
import java.util.List;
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
    private String name;
    private Long price;
    private Boolean active;
    private Specs specs;
    private List<String> tags;

    public Product() {}

    public static class Specs {
        private String connection;
        private String layout;
        public Specs() {}
    }

    // Add getters/setters or constructors per project convention.
}
```

Here `@Document` marks the document type, `@Id` maps the **document ID** managed by Couchbase, and `@Scope` and `@Collection` specify where the document is stored according to mapping. Bucket `catalog` is selected in the application's connection configuration. Java fields map to JSON fields with matching names by default convention.

In this example, prices are stored as integer Vietnamese Dong. Applications needing decimal currency amounts can use an appropriate domain representation such as `BigDecimal`, while checking SDK/mapping conversion rules.

## 3. Minimal Syntax of `@Query`

A Repository can declare two methods performing the same category filtering:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    // Derived query: Spring Data generates the condition from the method name.
    List<Product> findByCategory(String category);

    // SQL++ explicitly declared in the annotation.
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $1")
    List<Product> findCategoryUsingSqlpp(String category);
}
```

When called:

```java
List<Product> keyboards =
    repository.findCategoryUsingSqlpp("keyboard");
```

Spring Data evaluates the SpEL expressions, binds `"keyboard"` to positional parameter `$1`, sends the SQL++ statement via the Couchbase Java SDK to the Query Service, and maps the returned JSON rows into `Product` instances.

### Three Syntactic Layers in One Method

| Component | Processed By | Purpose |
| --- | --- | --- |
| `@Query("...")` | Spring Data Couchbase | Declares the string query for the Repository method |
| `#{#n1ql.selectEntity}` | Spring Expression Language provided by Spring Data | Generates the entity-appropriate `SELECT/FROM` clause, including mapping metadata |
| `#{#n1ql.filter}` | Spring Data Couchbase | Generates the document type filter condition via the type discriminator |
| `category = $1` | SQL++ and parameter binding mechanism | Compares JSON field `category` with the first parameter |
| `List<Product>` | Repository result mapping | Maps result rows into Java entities |

**Do not change `#n1ql` to `#sqlpp`.** SQL++ is the current name of the Couchbase query language, yet `n1ql` remains the name of the SpEL helper object in the corresponding Spring Data Couchbase APIs.

### `@Query` Holds a Full Query, Not Just a `WHERE` Fragment

The `@Query` above is expanded by Spring Data into a complete `SELECT ... FROM ... WHERE ...` statement. If you choose to write the whole statement yourself, you must supply all valid clauses:

```sql
SELECT p.sku, p.name
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

This is **pure** SQL++ that can be pasted into Query Workbench. By contrast, `#{#n1ql.selectEntity}` is SpEL syntax and is **not** understood by the Couchbase Query Service if sent directly.

### Note on `#{#n1ql.filter}`

When different Java entities share a single collection, Spring Data can use a discriminator to distinguish documents of each type. The `#{#n1ql.filter}` expression adds this predicate, ensuring the query returns only the document type managed by the Repository.

Consequently, when inserting JSON via Workbench/SDK without a discriminator compatible with Spring Data mapping, **pure SQL++ queries may find the documents while a Repository using `#{#n1ql.filter}` does not**. When testing `@Query`, save data using the same mapping or prepare matching type metadata, while also verifying the correct bucket, scope, and collection.

## 4. Binding Parameters Properly

Rule when declaring `@Query`: **user-supplied values must be bound as SQL++ parameters**, never interpolated directly into the query string. Two styles are common: **positional** parameters and **named** parameters.

### Positional Parameters `$1`, `$2`

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price <= $2")
List<Product> findByCategoryAndMaxPrice(
    String category, long maxPrice
);
```

In this example:

- `$1` receives the first Java parameter value, `category`.
- `$2` receives the second Java parameter value, `maxPrice`.
- `$1` and `$2` are **unquoted** because the SDK/Query Service handles bound values with their proper data types.

When calling `findByCategoryAndMaxPrice("keyboard", 1600000)`, the business result on the sample data is KB-100; KB-200 has `price = 1900000` and is excluded.

### Named Parameters `$category`

With multiple conditions, named parameters express intent more clearly:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "AND active = $enabled "
     + "AND price BETWEEN $minPrice AND $maxPrice")
List<Product> findWithinPriceRange(
    @Param("category") String category,
    @Param("enabled") boolean enabled,
    @Param("minPrice") long minPrice,
    @Param("maxPrice") long maxPrice
);
```

This is a **method declaration snippet** placed inside `ProductRepository`. When called:

```java
List<Product> products =
    repository.findWithinPriceRange("keyboard", true, 1000000, 2000000);
```

Both KB-100 and KB-200 match: same `keyboard` category, `active = true`, price within the specified range. `BETWEEN` is inclusive of both endpoints.

**Recommendation:** stay consistent with one parameter style within a single `@Query`. When using named parameters, ensure every `$name` placeholder has a matching `@Param("name")` argument. Do not confuse the Java parameter `category` with the JSON field `category` or a SQL++ local variable.

### SQL++ Parameters Do Not Substitute Identifiers

Parameters are suitable for:

```sql
WHERE category = $category AND price <= $maxPrice
```

However, do not use `$fieldName` to arbitrarily substitute column names, `$collection` to substitute collection names, or `$sortDirection` to substitute `ASC/DESC` keywords. Those are **syntax/identifiers**, not **values**.

When business logic needs to pick a sort field dynamically, validate the choice against an allowlist (e.g., only `price`, `sku`, or `name`) and then use a library-supported API mechanism. Never concatenate SQL++ fragments from untrusted strings.

### Prefix Search Example

`LIKE` takes a string pattern, so wildcards can be passed inside the parameter:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND sku LIKE $skuPattern")
List<Product> findBySkuPattern(
    @Param("skuPattern") String skuPattern
);
```

```java
List<Product> keyboardSkus =
    repository.findBySkuPattern("KB-%");
```

The result is KB-100 and KB-200. However, `%` and `_` have special meaning in `LIKE` patterns; if you need an exact prefix match **from user input**, escape wildcards according to the SQL++ rules of your active version, or use a more suitable predicate/search type. Parameterization prevents injection bugs, but it **does not automatically turn `%` into a literal character**.

### Why Is Direct String Concatenation Dangerous?

The following is a query-building pattern to avoid:

```java
// Anti-pattern: do not do this with user-supplied values.
String unsafeSql = "SELECT p.* FROM `catalog`.`commerce`.`products` AS p "
                 + "WHERE p.category = '" + categoryFromRequest + "'";
```

Values containing quotes, operators, or SQL++ syntax can alter the query structure. Inside `@Query`, let Spring Data/SDK bind `$1` or `$name`. For genuinely dynamic needs, only construct syntax parts controlled by application code.

## 5. Querying Nested JSON Fields and Arrays

`@Query` accepts **SQL++ conditions**, not just root-level field comparisons. The entity example in Section 2 has `specs.connection` and the `tags` array.

### Nested Objects

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "AND specs.connection = $connection")
List<Product> findByConnection(
    @Param("category") String category,
    @Param("connection") String connection
);
```

Calling `findByConnection("keyboard", "wireless")` finds KB-200. The path `specs.connection` in SQL++ traverses the JSON property `specs` and accesses `connection`.

If a document lacks `specs` or `connection`, the expression evaluates to `MISSING`; comparing with a string value does not yield TRUE, so `WHERE` does not select that document. Use `IS MISSING` to find missing fields, and `IS VALUED` when requiring a present non-null value.

### String Arrays With `ANY`

To find products with a specific tag:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true "
     + "AND ANY tag IN tags SATISFIES tag = $tag END")
List<Product> findActiveWithTag(@Param("tag") String tag);
```

Calling `findActiveWithTag("wireless")` finds only KB-200 in the sample data. MS-100 also has the `wireless` tag, but `active = false`.

The `tag` identifier in SQL++ is a local variable of `ANY`; `$tag` is the **parameter passed from Java**—the two look similar but play different roles. For readability, rename the local variable to `item`:

```sql
ANY item IN tags SATISFIES item = $tag END
```

### Object Arrays With Multiple Conditions

Suppose each product also has a JSON field:

```json
{
  "variants": [
    { "color": "black", "stock": 5 },
    { "color": "white", "stock": 0 }
  ]
}
```

To find a document containing **at least one variant that is both the right color and in stock**, both conditions must sit inside **the same** `SATISFIES`:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND ANY v IN variants "
     + "    SATISFIES v.color = $color AND v.stock > 0 "
     + "    END")
List<Product> findInStockVariant(
    @Param("color") String color
);
```

Do not split into two independent `ANY` clauses if both conditions must hold on the same variant: one `ANY` might match white on an out-of-stock variant while the other matches positive stock on a black variant.

When arrays may be absent or wrongly typed, define the data policy and required guards upfront. For more advanced checks, `EVERY` and `ANY AND EVERY` can also be written inside `@Query` strings using standard SQL++ syntax.

## 6. `NULL`, `MISSING`, and Conditions on Optional Fields

Not every document in Couchbase contains every attribute. If JSON has `discount: null`, the `discount` expression yields **NULL**; if the `discount` key is absent, the result is **MISSING**.

In `@Query`, use the proper operators:

```java
// The discount field does not exist.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND discount IS MISSING")
List<Product> findWithoutDiscountField();

// The discount field exists but holds the JSON null value.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND discount IS NULL")
List<Product> findExplicitNullDiscount();

// The discount field is present and non-null.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND discount IS VALUED")
List<Product> findWithValuedDiscount();
```

These examples assume the entity and data may contain a `discount` field. The `discount` field must be mapped on the entity when reading/writing through Spring Data. Do not write `discount = null` expecting it to behave like `IS NULL`.

If business rules state that NULL and MISSING both equate to 0, you can use `COALESCE(discount, 0)` in the predicate. However, that is a **business decision**; those two states can carry distinct meanings, and substituting a default can also affect standard index usability.

## 7. Combining `ORDER BY`, `LIMIT`, and Pagination

A common requirement alongside `@Query` is limiting the number of returned records. SQL++ supports `ORDER BY`, `LIMIT`, and `OFFSET`, so row count and starting offset can be passed as parameters:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "ORDER BY sku ASC "
     + "LIMIT $pageSize OFFSET $startAt")
List<Product> findCategoryPage(
    @Param("category") String category,
    @Param("pageSize") long pageSize,
    @Param("startAt") long startAt
);
```

Example:

```java
List<Product> firstPage =
    repository.findCategoryPage("keyboard", 10, 0);
List<Product> secondPage =
    repository.findCategoryPage("keyboard", 10, 10);
```

This pattern illustrates **manually managed pagination** via `LIMIT/OFFSET`; it does not implicitly provide `Page<T>`, total record counts, or a count query. With Spring Data's `Pageable`, especially alongside custom `@Query`, verify how your library version appends `LIMIT/OFFSET`, sorting, and `count` queries; avoid mixing two pagination mechanisms without testing.

Points to decide:

- **Stable sorting:** `ORDER BY sku ASC` is only deterministic if `sku` is unique in the queried set. Otherwise, add an appropriate tie-breaker key before paginating.
- **Reasonable limits:** cap `pageSize` at the service/API layer to prevent requests from loading tens of thousands of documents.
- **Deep pages:** large `OFFSET` values can force the Query Service to read and discard many rows. For large or frequently changing datasets, consider *keyset pagination*.
- **Changing data:** between two queries, documents may be inserted/deleted/updated; offset-based pagination can duplicate or skip documents.

Never rely on a collection's "natural" order. `LIMIT 10` without `ORDER BY` generally does not guarantee two calls return the exact same ten documents.

### Expressions in `ORDER BY`

SQL++ can sort by multiple properties:

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
ORDER BY p.price DESC, p.sku ASC;
```

When declaring the same requirement in an entity-returning `@Query`, replace the selection and document type filter using SpEL:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 "
     + "ORDER BY price DESC, sku ASC")
List<Product> findExpensiveFirst(String category);
```

In the sample data, KB-200 comes before KB-100. Sorting by `price` can change index eligibility, so inspect `EXPLAIN` against real workloads.

## 8. `@Query` Return Types: Entities, Result Sets, and Projections

The return type specifies how the Repository should process results:

| Java Return Type | Common Need | Points to Watch |
| --- | --- | --- |
| `List<Product>` | Return multiple matching entities | `SELECT` must include fields/metadata needed for full entity mapping |
| `Optional<Product>` | Expect 0 or 1 entity | Queries that could match multiple documents will fail or violate the contract |
| `Product` | Expect a single entity | Define how missing or multiple results should be handled |
| Interface/class projection | Fetch only a few fields into a DTO structure | SQL++ projection and converters must match property names/types |
| `Flux<Product>` in reactive repository | Read multiple entities reactively | Requires a reactive repository and proper stream consumption |

### Querying Full Entities

For `List<Product>`, the standard pattern is:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true AND price <= $1")
List<Product> findActiveBelowPrice(long maxPrice);
```

`#{#n1ql.selectEntity}` is generated from entity mapping and Couchbase metadata, including values needed for document ID/CAS. If you write `SELECT sku, price` and return `List<Product>`, results may lack the ID and other fields; complete mapping is no longer guaranteed.

### Querying Only a Subset of Fields

When an API only needs SKU and price, pure SQL++ can be:

```sql
SELECT p.sku AS sku, p.price AS price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true;
```

A Java projection:

```java
public interface ProductPriceView {
    String getSku();
    Long getPrice();
}
```

Depending on the Spring Data Couchbase version, Repositories may support projections matching the return type and query, but **do not assume every hand-written `SELECT` maps cleanly to every DTO**. Check your project version's projection mechanism, matching SQL++ aliases to property names, and converters for data types.

For specialized projections, `GROUP BY`/`COUNT` reports, or results requiring manual control, you can use the Couchbase Java SDK to read JSON rows and map DTOs explicitly. An aggregated row is not an entity document, so do not attach `#{#n1ql.selectEntity}` to a `SELECT COUNT(*) ...` query.

### Choosing `findById` for Single-Document Lookups

If the input is already a **document ID** (such as `product::KB-100`), `repository.findById(id)` is the natural choice since it typically takes the faster **Key/Value** path. `@Query` is appropriate when searching by JSON attributes, even if the condition ultimately matches only one document.

Do not confuse an entity's `@Id` with a JSON field named `id`: `@Id` normally maps Couchbase-managed ID metadata. If you need to query directly by ID in SQL++, use `META(p).id` with the source alias:

```sql
SELECT META(p).id AS documentId, p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE META(p).id = "product::KB-100";
```

That statement is valid SQL++, yet when the ID is already known, KV access via Repository/Template or SDK is generally the better mechanism.

## 9. Indexes for `@Query` Methods

`@Query` does not eliminate Couchbase indexing requirements. When a query has `WHERE category = ...` and `price <= ...`, the Query Service needs an effective access path to documents. With large datasets, a **secondary index** on the collection can improve filtering:

```sql
CREATE INDEX idx_products_category_price
ON `catalog`.`commerce`.`products`(category, price);
```

This is a starting example; actual indexes should be based on filter predicates, key ordering, selectivity, and `ORDER BY`. For conditions like `active = true`, consider multi-field indexes or partial indexes with appropriate predicates rather than mechanically creating a single-field index per attribute.

### Checking `EXPLAIN` With Pure SQL++

For the method:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price <= $2")
List<Product> findByCategoryAndMaxPrice(String category, long maxPrice);
```

you can start studying the plan using a SQL++ query with equivalent conditions:

```sql
EXPLAIN
SELECT p.sku, p.category, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price <= 1600000;
```

**Note:** this query is only meant to inspect indexing for business predicates. The **actual** SQL++ statement Spring Data sends may add an entity type discriminator and metadata projection. For final performance evaluation, inspect the executed query or ensure `EXPLAIN` models all predicates, keyspaces, and expressions generated by the Repository.

In the plan, watch for:

| Signal | Operational Meaning |
| --- | --- |
| Selects the right index on `category`/`price` | Opportunity to reduce documents inspected |
| Must `Fetch` many documents | The index may not be covering, or predicates require reading the body |
| Post-fetch sorting | `ORDER BY` may consume extra CPU/memory |
| Must evaluate `ANY` over arrays | May require an **array index** for elements inside the array |
| Cannot find a suitable index | Review index definitions, online status, target collection, and permissions |

For example, an `ANY tag IN tags ...` query is not automatically optimized by an index containing only `category`. If searching array elements frequently, you may need an index using `DISTINCT ARRAY ... FOR ... END` and verify with `EXPLAIN`.

Do not create a primary index in production just so arbitrary SQL++ queries can run: it can scan too broadly and mask the need to design workload-specific secondary indexes.

## 10. Scan Consistency: Saved Just Now, Yet `@Query` Does Not See Data

Couchbase separates **Key/Value** and **Query/Index** paths with asynchronous index updates. A document just written successfully via `repository.save(product)` can be read by ID, while an attribute query in `@Query` might not see it immediately if the index has not caught up.

Example:

```java
repository.save(product);

// Reading by ID usually goes through the KV path.
repository.findById(productId);

// Querying by category via the Query Service can depend on index freshness.
repository.findCategoryUsingSqlpp("keyboard");
```

Common tradeoff:

| Scan Consistency | Expectation | Tradeoff |
| --- | --- | --- |
| `NOT_BOUNDED` | Answers from the current index state; may miss recent writes | Usually lower latency |
| `REQUEST_PLUS` | Waits for the index to process changes prior to the query | Can increase response time |

For methods requiring fresher results, Spring Data Couchbase provides version-dependent mechanisms to configure scan consistency. Example declaration in versions supporting `@ScanConsistency`:

```java
import com.couchbase.client.java.query.QueryScanConsistency;
import org.springframework.data.couchbase.repository.ScanConsistency;

@ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> findByCategoryWithFreshIndex(String category);
```

The snippet above is a **method inside a Repository**; verify annotation APIs and your project's Spring Data/SDK version before deploying to production. `REQUEST_PLUS` does not turn a query into a transaction with absolute isolation; it addresses index freshness at query time.

Do not apply `REQUEST_PLUS` to every method just because it seems "safer": a product catalog listing may tolerate slight index lag, whereas a flow that creates a product and immediately searches for it has different requirements. When the ID is known, direct KV reading may be more suitable.

### How Do TTL, CAS, and Transactions Relate?

These mechanisms complement the data access layer:

- **TTL:** document time-to-live. Expired documents vanish per Couchbase policy, affecting search results once indexes reflect the change.
- **CAS:** document-level version token used to detect concurrent updates; does not change the semantics of a `SELECT` inside `@Query`.
- **Transactions:** groups of operations requiring atomic/consistent boundaries are executed through the proper transaction mechanism; an ordinary read `@Query` does not automatically create a transaction boundary across multiple business steps.

Do not rely on `@Query` as a substitute for optimistic locking, TTL, or transactions when business logic requires their specific guarantees.

## 11. Declaring `@Query` With Reactive Repositories

Spring Data Couchbase also provides **reactive repositories** for applications using asynchronous processing models. Example method declaration:

```java
import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND active = $1")
    Flux<Product> findByActiveFlag(boolean enabled);
}
```

`Flux<Product>` allows processing results in Reactor's reactive model. SQL++ semantics remain unchanged: the Query Service still filters documents by `active`, indexes remain critical, and scan consistency still affects result freshness.

Never call blocking operations like `block()` inside a reactive HTTP request pipeline merely to turn a stream into a list. If the application uses WebFlux, keep the pipeline non-blocking and use reactive APIs only when the surrounding stack genuinely supports them.

### Comparing Repositories and `CouchbaseTemplate`

| Mechanism | Strengths | When to Consider |
| --- | --- | --- |
| Repository + derived query | Very concise for simple predicates | Common lookups with few filters |
| Repository + `@Query` | Explicit SQL++ statement, clear method contract | Complex yet static queries |
| `CouchbaseTemplate` | Fluent API, flexible predicate building and mapping | Searches with dynamic filters needing query control |
| SDK `Cluster.query` | Direct control over SQL++ and JSON rows | Aggregations, specialized DTOs, lower-level API features |
| Reactive Repository/Template | Integrates with Reactor and backpressure in the app | End-to-end reactive systems |

Choosing an API does not eliminate the need to design **bucket/scope/collection**, indexes, TTL/CAS policies, transactions, and consistency. The choice must match both business requirements and system operations.

## 12. Common Mistakes When Writing `@Query`

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `@Query` is declared but the app ignores the annotation | Wrong annotation imported, e.g., `org.springframework.data.jpa.repository.Query` | Use `org.springframework.data.couchbase.repository.Query` |
| Workbench errors on `#{#n1ql.selectEntity}` | Raw SpEL expression sent directly to server | Only use SpEL inside Spring Data; test pure SQL++ in Workbench |
| Spring Data reports parameter errors or predicates miss values | Placeholders `$1`, `$2`, `$name` do not match method signature | Match positional order or `@Param`, check types |
| `@Query` runs but misses documents visible in Workbench | `#n1ql.filter` requires matching discriminator or mapping picks wrong collection | Check data saved via Spring Data, scope/collection, and type metadata |
| Entity query maps wrong/missing ID/CAS | Used `SELECT *` or selected only a few fields instead of full entity projection | Use `#n1ql.selectEntity` when returning entities; DTOs for partial projections |
| Nested JSON field does not match | Wrong path `specs.connection` or mapped field name differs from JSON | Check actual JSON keys, `@Field`, and `MISSING` |
| Array query returns too many or too few documents | Used `tags[0]` instead of `ANY`, or split conditions across separate elements | Use the right quantifier and keep same-element conditions in one `SATISFIES` |
| Query `category = null` fails to match expected state | SQL++ distinguishes `NULL` and `MISSING` | Use `IS NULL`, `IS MISSING`, `IS VALUED` |
| Parameter with special characters causes errors or alters logic | User input was concatenated into SQL++ string | Bind `$1`/`$name` parameters; validate identifiers against an allowlist |
| No index found or query is slow | Collection lacks index matching `WHERE`/`ORDER BY` | Inspect indexes and run `EXPLAIN` |
| Saved just now, `@Query` misses document | Index not yet synced under scan consistency | Read KV by ID or evaluate `REQUEST_PLUS` |
| Pagination returns duplicate or skipped records | Unstable `ORDER BY` or data changed between requests | Pick deterministic sort keys; consider keyset pagination |
| Aggregate result fails to map to entity | Summary rows lack `Product` document metadata and structure | Use matching projection/DTO, verify converters, or map via SDK |

### Ordered Debugging Workflow

1. **Verify the exact data store:** bucket, scope, collection, JSON contents, and entity discriminator.
2. **Verify the method contract:** `@Query` import, `$1/$2` order or `@Param` names, parameter types, return type.
3. **Separate the two syntax layers:** SpEL must be substituted by Spring Data; the remaining SQL++ must be valid in the Query Service.
4. **Test with real data:** run the equivalent pure SQL++ statement in Workbench with known sample values.
5. **Inspect indexes:** run `EXPLAIN` on the actual query or an equivalent query with all conditions.
6. **Check data freshness:** observe differences between ID lookups and attribute queries right after writes.

When logging queries for troubleshooting, avoid dumping sensitive values and connection credentials solely for debugging. SQL++ and parameter logging options must comply with the application's security policy.

## 13. Practice Exercises With Answers

Assume the four documents `KB-100`, `KB-200`, `MS-100`, and `HS-100` from Section 2 have been saved with proper `Product` mapping and indexes are ready.

### Exercise 1 — Find Keyboards Not Exceeding a Price Limit

**Requirement:** Define Repository method `findKeyboardCheaperThan(long maxPrice)`, returning full entities.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = 'keyboard' AND price <= $1 "
     + "ORDER BY price ASC, sku ASC")
List<Product> findKeyboardCheaperThan(long maxPrice);
```

**Answer when calling `findKeyboardCheaperThan(1600000)`:** only KB-100. KB-200 has `price = 1900000` and is excluded. Here `'keyboard'` is a SQL++ string literal, while `$1` is a bound parameter. In an application serving multiple categories, pass `category` as a parameter instead of hardcoding the literal.

### Exercise 2 — Find Active Products by Tag

**Requirement:** Tag is supplied by the caller, and return only products with `active = true`.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true "
     + "AND ANY t IN tags SATISFIES t = $1 END")
List<Product> findEnabledByTag(String tag);
```

**Answer with tag `"wireless"`:** KB-200. MS-100 is excluded because it is inactive. `ANY` checks all tag elements instead of hardcoding `tags[0]`.

### Exercise 3 — Query by Category and Max Price Using Named Parameters

**Requirement:** Query by `category` and `maxPrice`, sorted by descending price.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice "
     + "ORDER BY price DESC, sku ASC")
List<Product> findCategoryPriceDesc(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

**Answer when calling `findCategoryPriceDesc("keyboard", 2000000)`:** KB-200 before KB-100. Parameter names in `$category` and `$maxPrice` match `@Param` annotations exactly.

### Exercise 4 — Predict the Consequence of `SELECT *`

Consider the declaration:

```java
@Query("SELECT * FROM `catalog`.`commerce`.`products` "
     + "WHERE category = $1")
List<Product> findRawProducts(String category);
```

**Answer:** SQL++ can execute it, but `SELECT *` typically returns rows wrapped in an object nested under the keyspace/alias, lacking the dedicated metadata projection Spring Data expects when hydrating full entities. Do not assume `List<Product>` will be constructed properly; use `#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND ...` for full-entity return types.

### Exercise 5 — Choose the Suitable Access Mechanism

In each scenario, choose among `findById`, derived query, `@Query`, `CouchbaseTemplate`, or the SDK:

| Scenario | Reference Choice |
| --- | --- |
| Document ID is known and one product must be read | `findById` / Key/Value |
| Simple single-category lookup | Derived query |
| Filtering with `ANY` on tags combined with fixed conditions | `@Query` |
| Search form with many optional fields built dynamically | `CouchbaseTemplate` or suitable query builder API |
| Building a category summary table with custom projection | Matching query/projection or SDK + DTO |

### Exercise 6 — Verify the Full Order of Execution in Practice

Perform these steps in a test environment:

1. Create an appropriate index for `category` and `price` on the collection.
2. Save two keyboard products via the Repository to ensure consistent mapping metadata.
3. Call a `@Query` method using `$1` or `@Param` and compare results against sample data.
4. Run the equivalent SQL++ query in Workbench; clearly distinguish Spring Data's SpEL part from the SQL++ executed by the server.
5. Use `EXPLAIN` to inspect the index; test another condition requiring an additional index.
6. Write and read back: compare `findById` with `@Query` under the configured scan consistency.

When writing integration tests, verify **result count, document contents, mapped IDs, special parameter values, indexes, and empty-result cases**. Unit testing only the Java string in `@Query` does not guarantee that the Query Service parses and maps it correctly.

## 14. Self-Check Questions

1. **How does `@Query` differ from a derived query?** `@Query` lets the developer declare SQL++ directly; a derived query is constructed by Spring Data from the method name.
2. **Why is `#{#n1ql.selectEntity}` still valid even though the language is called SQL++?** `n1ql` is the historical name of the SpEL helper variable in Spring Data; the query sent to Couchbase is still SQL++.
3. **What problem does `#{#n1ql.filter}` solve?** It restricts results by the entity type/discriminator managed by Spring Data.
4. **How do `$1` and `$category` differ?** One is a positional parameter, while the other is a named parameter bound via `@Param("category")`.
5. **Why use parameter binding instead of concatenating SQL++ strings?** It represents values with proper types, avoids quoting mistakes, and reduces injection risks.
6. **When should `SELECT *` not replace `#{#n1ql.selectEntity}`?** Whenever a method returns full entities needing ID/CAS and a projection tailored to mapping.
7. **Why can a `@Query` run slowly despite valid SQL++ syntax?** It may lack an index, use suboptimal key order, have low-selectivity predicates, pay heavy `ORDER BY` costs, or scan arrays.
8. **Why might a Repository `@Query` miss a newly saved document?** Query indexes can update asynchronously relative to the Key/Value path, depending on scan consistency.
9. **Does a Reactive Repository use a query language other than SQL++?** No. It changes the execution and consumption model, while still needing proper queries and indexes.
10. **Should `@Query` be used for every operation?** No. Reading by ID, simple filters, dynamic filters, and aggregate reports may suit different APIs.

## Official References

- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, derived methods, parameters, SpEL, and Repository mapping.
- [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): bucket/scope/collection mapping.
- [Spring Data Couchbase — Querying with Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template-query-operations.html): querying APIs through Template.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): executing SQL++ and query parameters.
- [Couchbase Server — SQL++ Query Language](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/index.html): `SELECT`, `FROM`, `WHERE`, `ANY`, `ORDER BY`, and `LIMIT`.
- [Couchbase Server — Indexes](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing.html): indexes for the Query Service and query optimization.

**Remember:** `@Query` lets you attach a SQL++ query to a Spring Data Couchbase Repository method. For **full-entity** results, `#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND ...` is usually a solid starting pattern; pass inputs via `$1` or `$name`, design indexes around `WHERE/ORDER BY`, and pick scan consistency based on business needs. For projections, reports, or highly dynamic queries, choose the mapping mechanism and API matching the actual shape of your results.
