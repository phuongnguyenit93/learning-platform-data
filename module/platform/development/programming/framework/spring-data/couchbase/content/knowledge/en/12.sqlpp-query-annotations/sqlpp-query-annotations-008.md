# SpEL Expressions and Distinguishing Them From Query Parameters in Spring Data Couchbase

> **Lesson Goal:** Identify the three distinct layers inside a `@Query`: the Java query string, **Spring Expression Language (SpEL)** written as `#{...}`, and **SQL++ value parameters** written as `$1` or `$name`. Properly use `#n1ql.selectEntity`, `#n1ql.filter`, and keyspace helper variables, avoid injecting user input into statement structure, and explain why `#{[0]}` is not equivalent to `$1`.

In the **SPRING_DATA_COUCHBASE** module, Spring Data maps Java objects to JSON documents across **bucket/scope/collection** and provides Repositories, `CouchbaseTemplate`, reactive APIs, and Key/Value access mechanisms. When searching by attributes, Couchbase's Query Service executes **SQL++** (formerly called **N1QL**).

Inside a Repository method annotated with `@Query`, you may see:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "AND price <= $maxPrice")
List<Product> findByCriteria(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

Two groups of symbols look somewhat similar on the surface, yet serve completely different roles:

| Symbol | Processed By | Result |
| --- | --- | --- |
| `#{#n1ql.selectEntity}` | Spring Data evaluates **SpEL** | Generates `SELECT ... FROM ...` for entity mapping |
| `#{#n1ql.filter}` | Spring Data evaluates **SpEL** | Generates the entity's document type filter condition |
| `$category`, `$maxPrice` | Spring Data/SDK binds **SQL++ query values** | Passes strings, numbers, etc. without altering SQL++ structure |
| `@Param("category")` | Spring Data reads method parameter annotation | Links the Java parameter name to `$category` |

**Remember from the start:** **SpEL generates or substitutes query text**, whereas **SQL++ binding passes values into a query whose structure is already fixed**. Misusing these two techniques can cause mapping bugs, broken logic, or injection vulnerabilities.

## 1. Sample Data and Entity for Following Examples

Suppose an e-commerce application uses:

| Component | Value |
| --- | --- |
| Bucket | `catalog` |
| Scope | `commerce` |
| Collection | `products` |
| Java Entity | `Product` |
| Repository | `ProductRepository` |

Three illustrative documents, each with an ID outside the JSON body.

**Document ID: `product::KB-100`**

```json
{
  "sku": "KB-100",
  "name": "TKL Mechanical Keyboard",
  "category": "keyboard",
  "price": 1500000,
  "active": true,
  "specs": { "connection": "wired" },
  "tags": ["mechanical", "gaming"]
}
```

**Document ID: `product::KB-200`**

```json
{
  "sku": "KB-200",
  "name": "Wireless Keyboard",
  "category": "keyboard",
  "price": 1900000,
  "active": true,
  "specs": { "connection": "wireless" },
  "tags": ["wireless", "office"]
}
```

**Document ID: `product::MS-100`**

```json
{
  "sku": "MS-100",
  "name": "Wireless Mouse",
  "category": "mouse",
  "price": 450000,
  "active": false,
  "specs": { "connection": "wireless" },
  "tags": ["wireless", "office"]
}
```

These JSON objects show **business fields** only. With Spring Data Couchbase, the mapper may also write a type discriminator field, typically `_class`. If you manually insert plain JSON via Workbench/SDK without a matching discriminator, queries containing `#{#n1ql.filter}` may fail to find those documents even though pure SQL++ `SELECT` queries find them.

Entity definition:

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
    private String name;
    private String category;
    private Long price;
    private Boolean active;
    private Specs specs;
    private List<String> tags;

    public Product() {}

    public static class Specs {
        private String connection;
        public Specs() {}
    }

    // Add constructors and getters/setters per project convention.
}
```

`@Id` maps the Couchbase-managed document ID without requiring an `id` field inside the JSON body. `@Scope` and `@Collection` specify where the document resides; bucket `catalog` is selected via Spring Data configuration. Picking the exact keyspace and entity metadata is a prerequisite for the `@Query` examples below.

## 2. What Is SpEL and Where Is It Evaluated?

**Spring Expression Language** is the expression language of the Spring ecosystem. Inside a `@Query` string, anything wrapped in `#{...}` is a **SpEL** section processed by Spring Data to substitute text into the SQL++ query before sending it to the Couchbase SDK/Query Service.

Example:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $1")
    List<Product> findInCategory(String category);
}
```

Here there are **two SpEL expressions**: `#{#n1ql.selectEntity}` and `#{#n1ql.filter}`. The `$1` in the same string **is not SpEL**; it is a SQL++ value placeholder. Callers can pass `"keyboard"` without modifying query structure.

### Processing Flow: From Java to Query Service

```mermaid
flowchart TD
    A["Call ProductRepository.findInCategory"] --> B["Spring Data reads @Query"]
    B --> C["Resolve SpEL: selectEntity, filter"]
    C --> D["SQL++ with $1, $name placeholders"]
    D --> E["Bind Java values into query parameters"]
    E --> F["Couchbase Java SDK and Query Service"]
    F --> G["JSON rows, metadata"]
    G --> H["Spring Data maps into Product"]
```

The Query Service only knows about the final SQL++ statement and bound parameters; it **knows nothing about the Java `@Query` annotation or SpEL `#{...}` syntax**. Therefore, you cannot paste `#{#n1ql.selectEntity} WHERE ...` directly into Couchbase Query Workbench to run it.

### Distinguishing Three Processing Phases

1. **When Spring Data prepares the query:** parses the annotation string, entity metadata, and SpEL expressions.
2. **When parameters are bound:** attaches method argument values to `$1`/`$name` placeholders using the proper binding mechanism.
3. **When the server executes:** the Query Service evaluates SQL++ over JSON documents, uses indexes, and returns result rows.

This is a logical mental model to understand, not a guarantee about exact internal call counts or parse/cache timing across every Spring Data version.

## 3. Common `#n1ql` SpEL Variables

Spring Data Couchbase exposes several special values under the `#n1ql` variable inside `@Query`:

| Expression | Meaning | When to Use |
| --- | --- | --- |
| `#{#n1ql.selectEntity}` | Generates `SELECT ... FROM ...` with enough info to build the entity (including ID and CAS) | Queries returning **full entities** |
| `#{#n1ql.filter}` | Generates the entity type discriminator filter condition | `WHERE` clause of entity queries |
| `#{#n1ql.fields}` | Generates the field list needed for the entity in `SELECT` | When manually assembling a controlled `SELECT/FROM` |
| `#{#n1ql.bucket}` | Bucket name from mapping, quoted as an identifier | When writing explicit keyspaces per API/version |
| `#{#n1ql.scope}` | Scope name from mapping, quoted | Queries referencing scope |
| `#{#n1ql.collection}` | Collection name from mapping, quoted | Queries referencing collection |

Some versions also provide variables for delete/returning queries (such as `#n1ql.delete`, `#n1ql.returning`); **this lesson focuses on read queries**. Do not assume every SpEL variable works identically across all versions; verify against your running Spring Data Couchbase and Couchbase SDK versions.

### Why Is It Still Named `#n1ql`?

N1QL is the legacy name of the Couchbase query language. SQL++ is the current name, yet **renaming the language does not mean renaming the entire API**. Therefore:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true")
List<Product> findActiveProducts();
```

is valid syntax. Do not replace `#n1ql` with `#sqlpp` unless your active version's documentation explicitly provides such a variable.

## 4. Using `selectEntity` and `filter` Properly for Full Entities

To retrieve products in a category up to a maximum price:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

// This method belongs inside ProductRepository.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "AND price <= $maxPrice")
List<Product> findByCategoryAndPrice(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

Call:

```java
List<Product> items = repository.findByCategoryAndPrice(
    "keyboard", 1600000L
);
```

With the sample documents, the business result is KB-100. `$category` and `$maxPrice` are bound from Java; Spring Data generates the `Product`-appropriate query prefix and targets the configured `catalog.commerce.products` collection.

### `selectEntity` Is Not Equivalent to `SELECT *`

In Couchbase SQL++, `SELECT *` with alias `p` can return an object wrapped under key `p`. A query `SELECT p.sku, p.price` yields only two fields. **Neither automatically includes the metadata Spring Data needs to hydrate a full entity.**

```sql
-- Pure projection: better suited for custom results than full entities.
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

By contrast, `#{#n1ql.selectEntity}` produces a projection that can include document ID, CAS, and fields required by the mapper. In an application using Spring Data entities, prefer this expression whenever a method returns `List<Product>`, `Product`, or `Optional<Product>`.

**Do not try to guess or hand-mimic the exact SQL++ string `selectEntity` generates** without checking your version, mapped field names, and actual keyspace. Aliases, paths, and metadata can vary across versions or scope/collection configurations.

### `filter` Is Not a Substitute for Business Predicates

`#{#n1ql.filter}` serves **type discrimination**, such as identifying which documents belong to the `Product` entity in a shared collection. It does not filter `category`, `price`, `active`, or user authorization.

That is why the common pattern has the form:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true")
List<Product> findAvailable();
```

`WHERE` appears **once**, followed by combining the entity type condition and business conditions with `AND`. Omitting `WHERE`, misplacing `AND`, or placing `#{#n1ql.filter}` outside `WHERE` can produce invalid SQL++ syntax.

In particular, if Spring Data relies on `_class` to identify document types, any JSON document lacking `_class` may be missed by the `filter` query even if every business field matches.

### What Are `#n1ql.bucket`, `scope`, and `collection` Used For?

In a hand-written SQL++ statement, the collection path looks like:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true;
```

The bucket/scope/collection SpEL variables pull **identifiers from Spring Data metadata** instead of hardcoding names in code. However, assembling them into a `FROM` path also depends on query context and version-specific keyspace rules; do not assume `#n1ql.bucket` always equals the full collection path. When returning full entities, **`#n1ql.selectEntity` is simpler and safer** than manually stitching together `fields`, `bucket`, `scope`, and `collection`.

If you hand-write `SELECT/FROM` for a special projection, verify:

- Bucket/scope/collection identifiers resolve accurately for the entity and configuration.
- Identifiers are quoted properly; SQL++ backticks are not string-literal quotes.
- The projection matches the Java return type and includes metadata if full entities are needed.
- Type discrimination is applied whenever a collection holds multiple document types.

## 5. Value Binding: `$1` and `$name` Are Not SpEL

For the same business goal, either binding style can be used:

```java
// Positional: $1 is the first parameter, $2 is the second.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price <= $2")
List<Product> findByPosition(String category, long maxPrice);

// Named: placeholders are linked with @Param.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice")
List<Product> findByName(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

| Characteristic | SpEL `#{...}` | Parameter `$1` or `$name` |
| --- | --- | --- |
| Nature | Spring expression evaluated to generate/insert query text | SQL++ value placeholder |
| Scope of use | Entity metadata, supported Spring expressions | Strings, numbers, Booleans, arrays, other parameter values |
| Processing time | Spring Data prepares the statement | Spring Data/SDK binds values for execution |
| Can it alter SQL++ structure? | **Yes**, by inserting expression output | **No**, when bound properly |
| When passing user input | Should not be used to inject directly into syntax | **Should be used** for values |
| Historical API naming | `#n1ql` | `$1`/`$name` is SQL++ placeholder syntax |

**Do not wrap placeholders in quotes:**

```java
// Wrong: "$category" becomes a literal, no longer a value placeholder.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = '$category'")
List<Product> wrongQuotedParameter(@Param("category") String category);

// Right: the binder handles the "keyboard" string, quotes, and data type.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category")
List<Product> correctParameter(@Param("category") String category);
```

### Multiple Parameters

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "AND active = $enabled "
     + "AND price >= $minimum "
     + "AND price <= $maximum")
List<Product> findWithRange(
    @Param("category") String category,
    @Param("enabled") boolean enabled,
    @Param("minimum") long minPrice,
    @Param("maximum") long maxPrice
);
```

Here, named parameters make the conditions much easier to read than `$1`, `$2`, `$3`, `$4`. The name in `@Param("minimum")` must match `$minimum` in the SQL++ string; the Java parameter name `minPrice` does not have to match it.

Spring Data Couchbase documentation advises against **mixing positional and named placeholders in the same query**. Combining SpEL with one style of SQL++ placeholder in the same query is completely normal; that is **not** mixing two parameter binding styles.

### Passing an Array Into `IN`

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category IN $categories")
List<Product> findInCategories(
    @Param("categories") List<String> categories
);
```

```java
List<Product> result = repository.findInCategories(
    List.of("keyboard", "mouse")
);
```

The list is passed as an **array value**, without building `'keyboard','mouse'` via string concatenation. The filter returns KB-100, KB-200, and MS-100 in the sample data. With an empty list, `IN []` matches no records; the application must define clearly whether empty means "match nothing" or "omit filter".

## 6. Advanced Case: SpEL `#{[0]}` and Placeholder `$2`

In some versions of the Spring Data Couchbase documentation, you may see an example like:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND #{[0]} = $2")
List<Product> findByTrustedField(String fieldName, Object expectedValue);
```

This expression is **not equivalent** to:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND $1 = $2")
List<Product> findByTwoValues(String firstValue, Object secondValue);
```

These two lines differ fundamentally:

- **`#{[0]}`**: a SpEL expression reading the Java method argument at **index 0** (`fieldName`) to insert into **the query text** when Spring Data evaluates SpEL.
- **`$2`**: a SQL++ value placeholder receiving the **second** Java argument (`expectedValue`).
- **`$1`**: a placeholder receiving the **value** of the first argument; it **is not interpreted as a JSON field name**.

This highlights an important distinction between **SpEL argument index** and **SQL++ placeholder index**:

| Reference | Indexing Base | Value in Example |
| --- | --- | --- |
| `#{[0]}` | SpEL accesses arguments **0-indexed** | `fieldName` |
| `#{[1]}` | SpEL accesses the second argument | `expectedValue` |
| `$1` | Positional SQL++ parameter **1-indexed** | First Java value |
| `$2` | Positional SQL++ parameter **1-indexed** | Second Java value |

### Why Does `#{[0]} = $2` Require Special Caution?

If you pass `fieldName = "category"`, after SpEL evaluation the condition can become `category = $2`. However, if `fieldName` comes straight from an HTTP query parameter or untrusted input, a user can influence **SQL++ syntax**, because `#{[0]}` is not a safe value-binding mechanism.

Therefore, never pass raw user-supplied strings into slots that generate field names, operators, `ORDER BY`, collection paths, or `WHERE` expressions. Even when `$2` is bound safely, the overall query can become unsafe if `#{[0]}` is left unchecked.

### Example: Restricting Fields Before Using Dynamic SpEL

In the service layer, accept only a predefined set of fields:

```java
public enum ProductSearchField {
    CATEGORY,
    SKU
}

public final class ProductQueryFields {
    private ProductQueryFields() {}

    public static String toSqlppField(ProductSearchField field) {
        return switch (field) {
            case CATEGORY -> "category";
            case SKU -> "sku";
        };
    }
}
```

Then:

```java
String field = ProductQueryFields.toSqlppField(
    ProductSearchField.CATEGORY
);

// field can only be one of the allowlisted identifier constants.
List<Product> matches = repository.findByTrustedField(
    field, "keyboard"
);
```

This pattern uses a modern Java `switch` to map **trusted enum → fixed identifier**. Even when a user-facing API accepts a field name as a string, map it through an allowlist before passing it into any syntax-generating expression. Have no "any field goes" branch and never append arbitrary SQL++ fragments from requests.

**When the set of searchable fields is small and fixed**, a simpler option is declaring two static methods like `findByCategory(...)` and `findBySku(...)`, each with its own `@Query` or as derived queries. There is no need for dynamic SpEL just to save a few lines of code.

### Distinguishing `#{[0]}` From `@Param` and Named Parameters

Consider the method:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category")
List<Product> byCategory(@Param("category") String category);
```

This is **value binding**; even if `"keyboard"` contained quotes or special characters, it remains a SQL++ string value. By contrast, `#{[0]}` is **interpolating a SpEL expression result into SQL++ text**. When field selection comes from user choice, the second technique demands independent safeguards.

## 7. When Should You Combine SpEL and Parameter Binding in `@Query`?

This is the **recommended** and very common pattern:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = $enabled "
     + "AND specs.connection = $connection")
List<Product> findActiveByConnection(
    @Param("enabled") boolean enabled,
    @Param("connection") String connection
);
```

Calling `findActiveByConnection(true, "wireless")` retrieves KB-200; MS-100 is excluded because `active = false`.

Within the same query:

1. SpEL `selectEntity` generates entity projection/keyspace.
2. SpEL `filter` generates the document type discriminator condition.
3. `$enabled` receives the Boolean value.
4. `$connection` receives the string value.
5. SQL++ evaluates the nested object path `specs.connection`.

**Note:** combining SpEL with named or positional placeholders **is supported**; the restriction in documented versions is **not mixing named and positional placeholders** in the same `@Query`.

### JSON Arrays: SpEL Does Not Replace `ANY`

`ANY` is SQL++ syntax to check whether an array element satisfies a condition. SpEL expressions are unnecessary for traversing arrays:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true "
     + "AND ANY t IN tags SATISFIES t = $tag END")
List<Product> findActiveWithTag(@Param("tag") String tag);
```

Calling `findActiveWithTag("wireless")` returns KB-200. In `ANY t IN tags ...`, `t` is a **SQL++** local variable, not a SpEL variable; `$tag` is the value parameter bound from Java.

Do not write SpEL to dynamically replace array names or whole `SATISFIES` predicates simply because a filter takes user input. When SQL++ structure is fixed, keep the entire predicate in the query and bind only the search values.

### `NULL` and `MISSING` Are Not Solved by SpEL Either

Example predicate finding documents lacking the `discount` field:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND discount IS MISSING")
List<Product> findMissingDiscount();
```

`MISSING` is the JSON state where **a field is absent**; binding Java `null` (in APIs that allow null) represents `NULL`, **not turning into an `IS MISSING` check**. To distinguish them:

```sql
-- Document has discount field containing null value:
WHERE discount IS NULL

-- Document completely lacks the discount field:
WHERE discount IS MISSING

-- Has discount field with value other than NULL and MISSING:
WHERE discount IS VALUED
```

These predicates belong to **SQL++**, not SpEL. If a filter can be toggled on or off by the user, consider separate Repository methods or version-appropriate dynamic query building in `CouchbaseTemplate` instead of using SpEL for uncontrolled syntax concatenation.

## 8. Why Shouldn't SpEL Be Used to "Safely Bind" User Input?

A conceptually dangerous style is interpolating user-supplied values directly:

```java
// NOT recommended: embedding external input into the SQL++ query text.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = '#{[0]}'")
List<Product> unsafeCategory(String userSuppliedCategory);
```

That query constructs SQL++ text from the argument's content. It is not equivalent to type-safe SDK binding; quotes or special characters can alter syntax or break the query.

**Correct way when values vary per request:**

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> safeCategory(String category);
```

If the passed category contains quotes, semicolons, or unusual characters, it remains a **string value** rather than syntax. Parameter binding is a foundational safeguard against SQL++ injection.

**However, binding alone does not solve all logic abuse:** for example, if a `LIKE` parameter receives `"%"`, `%` remains a SQL++ wildcard that can match very broadly. For true prefix searches, escape wildcards, bound search length, and select suitable indexes.

### Comparing With JPA `@Query`

The examples in this lesson use:

```java
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;
```

Do not use `org.springframework.data.jpa.repository.Query` merely because the annotation shares the same name. Some JPA examples use `:name` or `?1` notation; Spring Data Couchbase SQL++ placeholder syntax in this module uses **`$name` and `$1`**. Follow the module and version documentation rather than copying a JPA query directly into Couchbase.

## 9. SpEL, Entity Mapping, and Query Result Types

A method returning `List<Product>` typically needs to hydrate a **full entity document**, including metadata for tracking document ID and CAS. That is why `#{#n1ql.selectEntity}` fits:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> findFullEntities(String category);
```

Conversely, a report:

```sql
SELECT p.category AS category,
       COUNT(*) AS productCount
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category;
```

returns **one summary row per category**, not a `Product` document. Combining `#{#n1ql.selectEntity}` with `SELECT COUNT(*)` breaks intent and can yield invalid SQL++.

| Result Type | Appropriate Projection | Appropriate Java Type |
| --- | --- | --- |
| Full product document | `#{#n1ql.selectEntity}` and `WHERE #{#n1ql.filter}` | `Product`, `List<Product>`, `Optional<Product>` |
| Subset of attributes | `SELECT p.sku, p.name` with matching aliases | Version-supported Projection/DTO, or manual mapping |
| Multi-group aggregation | `SELECT p.category, COUNT(*) ... GROUP BY ...` | Reporting Projection/DTO or JSON rows from SDK |
| Single aggregate scalar | `SELECT RAW COUNT(*) ...` or API-compatible projection | Simple numeric type, after verifying mapping |

In Spring Data Couchbase, DTO/projection auto-mapping from `@Query` can vary by version. Test directly with your active converters; if result shapes do not align, use the SDK API to read JSON rows and map DTOs explicitly. **SpEL cannot turn a partial field projection into a complete entity.**

### Relationship to TTL, CAS, and Optimistic Locking

Document ID, CAS, and expiry (TTL) are managed by Couchbase outside ordinary JSON business fields. `#n1ql.selectEntity` supplies a projection matching the metadata entity mapping needs. However, **receiving CAS in a query result does not mean `@Query` automatically provides conflict-checked updates**.

- **CAS** detects stale versions during concurrent updates; saving requires proper optimistic locking configuration.
- **TTL** governs document lifetime, affecting which documents still exist and appear in results.
- **Transactions** define boundaries for groups of operations; a search `@Query` does not create a multi-step transaction on its own.

SpEL is a query-building technique; it **does not replace** Couchbase's consistency or concurrency mechanisms. For a document whose ID is already known, a Key/Value API such as `findById(id)` is still usually preferable to running a SQL++ query to look up that single document.

## 10. Sorting, Pagination, and Dynamic Expressions

In a static SQL++ statement, passing `LIMIT` and `OFFSET` via value placeholders is reasonable:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "ORDER BY sku ASC "
     + "LIMIT $pageSize OFFSET $startAt")
List<Product> findPageByCategory(
    @Param("category") String category,
    @Param("pageSize") long pageSize,
    @Param("startAt") long startAt
);
```

Here `$pageSize` and `$startAt` are **numeric values**, so they can be bound. The service layer must enforce valid bounds (`pageSize > 0`, maximum cap, and `startAt >= 0`). `ORDER BY sku ASC` establishes a meaningful order; if `sku` is not unique, add a secondary sort key.

By contrast, you cannot bind sort direction like `ORDER BY sku $direction` expecting `$direction = "DESC"` to become the `DESC` keyword. That is **syntax**, not a value:

```sql
-- Invalid dynamic ORDER BY semantics.
ORDER BY sku $direction
```

If only `price` or `sku` and `ASC`/`DESC` are allowed, define a fixed option list in application code, then choose an appropriate static query or use the Spring Data version's `Sort/Pageable` API. Never use SpEL to inject a raw user-provided `ORDER BY` string.

**Note on `Pageable`:** a `@Query` method declaring `LIMIT/OFFSET` explicitly is manual pagination. When adding Spring Data's special `Pageable`/`Sort` parameters, verify how Spring Data applies pagination/sorting in your project version; avoid combining both mechanisms and shifting row offsets.

## 11. Indexes and Data Freshness: SpEL Does Not Determine Performance

SpEL `selectEntity`/`filter` ensures the generated query matches entity mapping, while **how fast or slow filtering runs** still depends on indexes and SQL++ conditions after expression substitution.

For the query `category = $category AND price <= $maxPrice`, you can evaluate a secondary index:

```sql
CREATE INDEX idx_products_category_price
ON `catalog`.`commerce`.`products`(category, price);
```

Inspect the plan:

```sql
EXPLAIN
SELECT p.sku, p.category, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price <= 1600000;
```

**This index is an example**, not guaranteed optimal for every workload. When measuring actual Repository queries, account for predicates added by `#n1ql.filter`, projections from `#n1ql.selectEntity`, `ORDER BY`, data selectivity, and array queries needing array indexes. An `EXPLAIN` over a simplified projection above may produce a different plan from the full query generated by Spring Data.

### `NOT_BOUNDED` and `REQUEST_PLUS`

After saving a document via Key/Value, the SQL++ index may not reflect the new write immediately:

```java
repository.save(product);
repository.findById(productId);          // Usually reads via KV.
repository.findInCategory("keyboard");  // Query/Index Service.
```

With `NOT_BOUNDED` scan consistency, `@Query` may temporarily miss the newly saved document. `REQUEST_PLUS` waits for the index to catch up with writes made prior to the query, at the cost of higher latency. These options belong to SDK/Spring Data scan consistency; **they are not effects of SpEL or placeholder binding**.

If a business flow requires read-after-write by ID, prefer the appropriate KV API. If fresh attribute-based searches are needed, select scan consistency per application SLA. Reporting dashboards can tolerate slight lag; inventory or access-control flows may require different consistency handling.

### Reactive APIs Keep the Same Boundaries

`ReactiveCouchbaseRepository` uses `Flux`/`Mono` for reactive results:

```java
import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.repository.query.Param;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $category AND active = $enabled")
    Flux<Product> findMatching(
        @Param("category") String category,
        @Param("enabled") boolean enabled
    );
}
```

SpEL and SQL++ placeholders carry **the exact same meaning** in reactive repositories. The difference lies in reactive stream programming, not in `SELECT` generation or value binding. Reactivity also does not create indexes automatically or guarantee prior writes are immediately visible in the Query Service.

## 12. Common Errors and How to Diagnose Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Workbench errors when pasting `#{#n1ql.selectEntity}` | Workbench understands SQL++, not SpEL | Run pure SQL++; let Spring Data resolve SpEL inside `@Query` |
| `@Query` is declared but ignored | Imported annotation from JPA or another library | Use `org.springframework.data.couchbase.repository.Query` |
| Parameter `$category` not found | Missing or mismatched name in `@Param` | Match `$category` with `@Param("category")` |
| `WHERE name = '$name'` gives unexpected results | Placeholder is inside quotes | Write `name = $name` so the binder attaches the value |
| Confusing `#{[0]}` with `$1` | SpEL is 0-indexed, positional SQL++ parameters are 1-indexed | Distinguish syntax generation from value binding |
| Passing an HTTP field name straight into `#{[0]}` | Interpolating into SQL++ text can be unsafe | Allowlist fields, operators, and structure; prefer static queries |
| Mixing `$1` and `$category` in one query | Two placeholder styles should not be mixed | Pick either positional or named binding consistently |
| Entity lacks ID or CAS | Used `SELECT *` or a projection missing metadata | Use `#n1ql.selectEntity` when returning full entities |
| Workbench finds documents but Repository does not | `#n1ql.filter` checks discriminator, or wrong keyspace | Check documents saved by Spring Data and collection mapping |
| Using `#n1ql.bucket` targets wrong collection | Bucket alone is not the full scope/collection path | Check query context and path; prefer `selectEntity` |
| A `COUNT` report query fails to map to `Product` | Summary rows are not entity documents | Use numeric type/projection/DTO or SDK JSON rows |
| Parameterized `LIKE` still matches too broadly | `%` and `_` remain wildcards inside the pattern value | Escape patterns for literal searches; consider Search Service |
| Query has valid conditions yet runs slowly | Missing index or missing array index | Run `EXPLAIN` on the actual SQL++ statement |
| Saved just now, `@Query` misses document | Query Service index updates asynchronously | Read KV by ID or evaluate `REQUEST_PLUS` |
| Treating `#n1ql.filter` as an authorization check | Type discriminator is not an access-control mechanism | Enforce tenant/user permissions in query design and app logic |

### Layer-by-Layer Review Workflow

When a `@Query` method does not return expected results, isolate the issue:

1. **Metadata and keyspace:** verify bucket, scope, collection, entity mapping, ID, and type discriminator.
2. **SpEL:** verify `#{#n1ql.selectEntity}` leads entity queries, `WHERE #{#n1ql.filter}` is placed right, and no `#{...}` inserts syntax from user arguments.
3. **Parameter binding:** verify `$1`/`$2`, `@Param`, placeholder names, argument order, and types.
4. **Generated SQL++:** inspect the produced query via controlled logging/tracing, or test an equivalent pure SQL++ query against sample data in Workbench.
5. **Result mapping:** should the method return entities, projections, aggregate rows, or a simple scalar type?
6. **Operations:** indexes, `EXPLAIN`, scan consistency, latency, and result size.

Do not enable sensitive logging carelessly; parameter values can contain user data or private info. Only log permitted details and mask sensitive values when diagnosing.

## 13. Practice Exercises and Answers

Assume the sample documents from Section 1 have been saved using Spring Data and an appropriate secondary index exists.

### Exercise 1 — Identify What Is SpEL vs. SQL++ Parameters

Given the method:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice")
List<Product> search(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

**Requirement:** Classify the four components.

**Answer:** `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` are SpEL expressions that generate query syntax and the entity type predicate. `$category` and `$maxPrice` are SQL++ value parameters; they are bound via the two `@Param` annotations.

### Exercise 2 — Convert Positional Parameters to Named Parameters

Original:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price <= $2")
List<Product> original(String category, long limitPrice);
```

**Reference Answer:**

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice")
List<Product> converted(
    @Param("category") String category,
    @Param("maxPrice") long limitPrice
);
```

When calling `converted("keyboard", 1600000)`, the business result is KB-100. `limitPrice` is the Java variable name; `maxPrice` is the binding name defined by `@Param`.

### Exercise 3 — Why Aren't `#{[0]}` and `$1` Interchangeable?

Given:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND #{[0]} = $2")
List<Product> dynamicField(String field, Object expected);
```

If `field = "category"` and `expected = "keyboard"`:

- `#{[0]}` is SpEL, inserting a **field identifier** into the query text.
- `$2` is a SQL++ parameter, binding the **value** `"keyboard"`.
- `$1`, if used, would bind the string `"category"` as a **value**, not turn it into a field name.

**Safe Answer:** never accept an unvalidated `field` straight from a request; map field selection through an enum/allowlist, or create dedicated methods for each permitted field.

### Exercise 4 — Fix an Injection-Prone `@Query`

Snippet to fix:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = '#{[0]}'")
List<Product> unsafeByCategory(String category);
```

**Answer:**

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> safeByCategory(String category);
```

Input values must be bound, not interpolated into the contents of a SQL++ literal using SpEL.

### Exercise 5 — Predict the Output of an Array Query

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true "
     + "AND ANY tag IN tags SATISFIES tag = $tag END")
List<Product> activeWithTag(@Param("tag") String tag);
```

Call `activeWithTag("wireless")`.

**Answer:** KB-200. MS-100 also contains the `wireless` tag, but fails `active = true`. `ANY` is SQL++ array-handling syntax, not SpEL.

### Exercise 6 — Choose How to Build Dynamic Sorting

An HTTP API allows `sortBy = "price"` or `sortBy = "sku"`. Should you interpolate the `sortBy` string directly into `#{[0]}` or `ORDER BY`?

**Answer:** No. Use an enum or allowlist to convert the request value into one of the two controlled identifiers, then use static queries or Spring Data's supported `Sort`/`Pageable` API. For `category`, `priceLimit`, and comparison data, keep using `$name` or `$1` binding.

### Exercise 7 — Query by ID or by Attribute After Writing?

You just saved a product to Couchbase. The application needs to read back **that exact newly saved ID** and later update a dashboard that searches by category.

**Answer:** When the ID is known, read via Key/Value, such as `findById(id)`. The dashboard uses SQL++/Query Service and indexes, so consider scan consistency if immediate visibility of new writes is required. Neither SpEL nor parameter binding makes indexes synchronize instantaneously.

### Exercise 8 — Distinguish Entity Projections From Reports

Query:

```sql
SELECT p.category AS category,
       COUNT(*) AS total
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category;
```

Should you return `List<Product>` and use `#{#n1ql.selectEntity}` or a reporting type?

**Answer:** Use a reporting projection/DTO or read JSON rows with the SDK. Each row is no longer a `Product` document and lacks a product's own ID/CAS metadata; `selectEntity` cannot turn an aggregate row into a full entity.

## 14. Self-Check Questions

1. **How is SpEL identified inside `@Query`?** By `#{...}` delimiters, and it is evaluated by Spring Data before SQL++ executes.
2. **Is `$category` a SpEL expression?** No, it is a SQL++ value placeholder.
3. **Why use `#{#n1ql.selectEntity}` when returning `Product`?** To obtain the `SELECT/FROM` clause and metadata needed for full entity hydration.
4. **Does `#{#n1ql.filter}` replace user access checks?** No; it filters entity type/discriminator, not user authorization.
5. **Why can `#{[0]}` be dangerous?** SpEL output is inserted into query text, so untrusted arguments can alter SQL++ structure.
6. **Which Java parameter does `#{[0]}` refer to?** The first parameter (SpEL is 0-indexed).
7. **Which Java parameter does `$2` refer to?** The second parameter (SQL++ positional placeholders are 1-indexed).
8. **Can SpEL and `$name` be combined in one `@Query`?** Yes; they are two separate processing layers.
9. **Should `$1` and `$name` be mixed in one query?** No; pick one consistent SQL++ parameter binding style.
10. **Does SpEL automatically make queries use indexes and see new writes right away?** No. Those belong to Couchbase indexing and scan consistency.

## Official References

- [Spring Data Couchbase — Repositories (5.5)](https://docs.spring.io/spring-data/couchbase/reference/5.5/couchbase/repository.html): `@Query`, SpEL `#n1ql`, positional/named placeholders, and combining `#{[0]}` with `$2`.
- [Spring Data Couchbase — API StringBasedN1qlQueryParser](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/query/StringBasedN1qlQueryParser.html): meaning of SpEL variables for entity, keyspace, and predicates.
- [Spring Data Couchbase — Query Annotation API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/Query.html): `@Query` annotation and related attributes.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): passing parameters and executing SQL++ from Java.
- [Couchbase SQL++ — SELECT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/selectintro.html): querying JSON, `WHERE`, `ORDER BY`, and `LIMIT`.
- [Couchbase SQL++ — Collection Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/collectionops.html): `ANY` and array expressions.
- [Couchbase SQL++ — Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing.html): index design and `EXPLAIN` analysis.

**Remember:** **`#{...}` is SpEL** for Spring Data to generate/insert query text; **`$1` and `$name` are SQL++ value placeholders** for parameter binding. For full entities, prefer `#{#n1ql.selectEntity} WHERE #{#n1ql.filter}` and add business predicates with placeholders. If dynamic identifiers are required, use only application-controlled allowlisted values; never interpolate user strings into SQL++ syntax. Ultimate safety and performance also depend on entity mapping, indexes, consistency, and choosing among Repositories, Template, or reactive APIs.
