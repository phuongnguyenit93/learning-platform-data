# Positional Parameters, Named Parameters, and @Param in Spring Data Couchbase

> **Goal:** Write SQL++ queries with `@Query` using positional parameters `$1`, `$2` or named parameters `$category`, `$maxPrice`; use the `@Param` annotation properly; pass string, numeric, Boolean, list, and optional values; distinguish **value binding** from **SpEL**; and recognize mistakes that can cause query errors or SQL++ injection.

In the **SPRING_DATA_COUCHBASE** module, Spring Data maps Java entities to Couchbase JSON documents. Repositories, `CouchbaseTemplate`, and reactive APIs can all operate on data across buckets, scopes, and collections. For reading a document by known key, the Key/Value API is usually suitable; for searching by JSON attributes, Spring Data uses **SQL++** via the Query Service. SQL++ was formerly commonly called **N1QL**, so some Spring Data API names still contain `n1ql`.

When declaring queries on a Repository with `@Query`, business criteria often vary per invocation. For example, a customer picks category `keyboard`, max price 2 million, active status. These values should never be concatenated directly into the SQL++ statement. **Bound query parameters** preserve query structure and pass values into the exact target positions.

| Mechanism | SQL++ Example in `@Query` | Where Does the Java Value Come From? |
| --- | --- | --- |
| **Positional parameters** | `category = $1 AND price <= $2` | First and second Java method parameters |
| **Named parameters** | `category = $category AND price <= $maxPrice` | Java parameters annotated with `@Param("category")`, `@Param("maxPrice")` |
| **SpEL expression** | `#{#n1ql.selectEntity}` | Spring Data resolves entity metadata to generate query syntax |

**Core rule:** `$1` and `$category` are **value** placeholders sent to the Query Service. `#{#n1ql.selectEntity}` is an expression **Spring Data replaces with a SQL++ fragment prior to execution**. These two syntax layers serve different roles.

## 1. Data Context and Entity Used in This Lesson

Suppose a product management app has bucket `catalog`, scope `commerce`, and collection `products`. Illustrative data:

**Document ID `product::KB-100`**

```json
{
  "sku": "KB-100",
  "name": "Mechanical Keyboard",
  "category": "keyboard",
  "price": 1500000,
  "active": true,
  "specs": { "connection": "wired" },
  "tags": ["mechanical", "gaming"]
}
```

**Document ID `product::KB-200`**

```json
{
  "sku": "KB-200",
  "name": "Wireless Keyboard",
  "category": "keyboard",
  "price": 1900000,
  "active": true,
  "specs": { "connection": "wireless" },
  "tags": ["office", "wireless"]
}
```

**Document ID `product::MS-100`**

```json
{
  "sku": "MS-100",
  "name": "Office Mouse",
  "category": "mouse",
  "price": 450000,
  "active": false,
  "specs": { "connection": "wireless" },
  "tags": ["office", "wireless"]
}
```

**Document ID `product::HS-100`**

```json
{
  "sku": "HS-100",
  "name": "Headset",
  "category": "headset",
  "price": 800000,
  "active": true,
  "specs": {},
  "tags": []
}
```

Note: the JSON documents above only describe business properties; documents written by Spring Data may also contain a type discriminator field such as `_class`. If you manually insert JSON via Query Workbench without a compatible discriminator, Spring Data's `#{#n1ql.filter}` may not recognize those documents. To test Repositories, save documents via the same mapping mechanism in use.

Illustrative entity:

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

    // Add getters/setters or constructors per project convention.
}
```

`@Id` maps the document ID, which differs from a mandatory `id` JSON field inside the body. `@Scope`/`@Collection` specify the entity's collection; bucket `catalog` must be configured in the application. Examples use integer `Long` for prices in Vietnamese Dong; for currencies with fractional units, pick consistent numeric types and rounding rules.

## 2. Positional Parameters: `$1`, `$2`, `$3`

Simple Repository example:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $1 AND price <= $2")
    List<Product> findByCategoryBelowPrice(
        String category, long maxPrice
    );
}
```

Invocation:

```java
List<Product> result =
    repository.findByCategoryBelowPrice("keyboard", 1600000);
```

Here `$1` receives string `"keyboard"` and `$2` receives number `1600000`. The business result on the sample data is only `KB-100`; `KB-200` exceeds the max price.

**1-based indexing**: `$1` is the first parameter, `$2` is the second. This is the SQL++ placeholder used with `@Query` in Spring Data Couchbase, not 0-based Java indexing. Do not change it to `$0` out of habit from other APIs.

Adding a third condition:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 "
     + "AND price <= $2 "
     + "AND active = $3")
List<Product> findByThreeCriteria(
    String category, long maxPrice, boolean enabled
);
```

| Java Position | Parameter | Value from Call | SQL++ Placeholder |
| --- | --- | --- | --- |
| 1 | `category` | `"keyboard"` | `$1` |
| 2 | `maxPrice` | `2000000` | `$2` |
| 3 | `enabled` | `true` | `$3` |

The `@Query` snippet above is an example of **declaring a method inside a Repository**, not a standalone Java method outside an interface.

### Pros and Cons of Positional Parameters

With one or two values, `$1`/`$2` are concise and clear. When growing to five or six conditions, code becomes harder to read. Example:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND active = $2 "
     + "AND price >= $3 AND price <= $4")
List<Product> findFiltered(
    String category, boolean enabled, long minPrice, long maxPrice
);
```

If a maintainer swaps `minPrice` and `maxPrice` in the Java signature and forgets to update `$3`/`$4` in SQL++, the query may still execute but filter incorrectly. With multiple parameters of the same type, this risk grows; that is where **named** parameters become useful.

## 3. Named Parameters and the `@Param` Annotation

When using named parameters, SQL++ placeholders carry business-meaningful names such as `$category`, `$minPrice`, or `$enabled`. In Spring Data Repositories, declare **`org.springframework.data.repository.query.Param`** to identify the matching Java parameter:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "AND price BETWEEN $minPrice AND $maxPrice "
     + "AND active = $enabled")
List<Product> findByNamedFilters(
    @Param("category") String category,
    @Param("minPrice") long fromPrice,
    @Param("maxPrice") long toPrice,
    @Param("enabled") boolean active
);
```

The snippet above is **a method placed inside `ProductRepository`**. Java variable names (`fromPrice`, `toPrice`, `active`) do not need to match the string inside `@Param`, because `@Param` defines the name Spring Data uses for binding.

Invocation example:

```java
List<Product> products = repository.findByNamedFilters(
    "keyboard", 1000000, 2000000, true
);
```

The result includes `KB-100` and `KB-200`. The `BETWEEN ... AND ...` condition is inclusive of both endpoints.

### Understanding the Exact Relationship Among the Names

| Component | Example | Role |
| --- | --- | --- |
| JSON field name | `price` | Read by Couchbase Query Service from the document |
| SQL++ placeholder name | `$minPrice` | Value to be bound into the condition position |
| Name in `@Param` | `@Param("minPrice")` | Spring Data links the Java parameter to the placeholder |
| Java variable name | `fromPrice` | Name chosen by the developer in the method signature |

What must stay consistent is **`$minPrice` ↔ `@Param("minPrice")`**. If you change `@Param("minPrice")` to `@Param("minimum")`, you must change the placeholder to `$minimum`, otherwise binding fails.

### Multiple Parameters of the Same Type: Maintainability Benefit

If a method uses:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND price >= $from AND price <= $to")
List<Product> findBetweenPrices(
    @Param("to") long upperBound,
    @Param("from") long lowerBound
);
```

then even though the Java signature places `upperBound` before `lowerBound`, placeholder `$from` still takes the value of the parameter annotated with `@Param("from")`. Naming makes intent clearer, though it **does not remove the caller's responsibility to pass arguments in the right order when invoking the Java method**. With many related parameters, consider a criteria object in the service layer to avoid confusion.

### Is `@Param` Mandatory?

Some Spring Data mechanisms can discover Java parameter names when a project is compiled with parameter name metadata, such as the `-parameters` flag, though reliability depends on how the framework resolves parameters and build configuration. For `@Query` queries with named placeholders, **explicitly declaring `@Param` is more readable and less build-dependent**.

Correct import:

```java
import org.springframework.data.repository.query.Param;
```

Do not import annotations from other persistence libraries just because they are also named `@Param`. Likewise, `@Query` here belongs to `org.springframework.data.couchbase.repository.Query`; `@Query` from JPA or other libraries is not equivalent.

### Reusing a Parameter in Multiple Conditions

When the same value appears in multiple positions, you can reuse the same placeholder:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND (category = $term OR name = $term)")
List<Product> findByCategoryOrExactName(
    @Param("term") String term
);
```

Both `$term` positions refer to the same bound value. There is no need to declare two Java parameters simply because SQL++ references that value twice.

## 4. Should You Choose Positional or Named Parameters?

Both approaches are equivalent when only the binding style differs:

```java
// Positional: reading conditions requires cross-checking signature order.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price <= $2")
List<Product> byPosition(String category, long maximumPrice);

// Named: each condition immediately shows parameter intent.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice")
List<Product> byName(
    @Param("category") String category,
    @Param("maxPrice") long maximumPrice
);
```

| Criterion | `$1`, `$2` | `$category`, `$maxPrice` |
| --- | --- | --- |
| How parameters are identified | By position in the Java signature | By the name declared in `@Param` |
| Conciseness | Very short | Longer but self-descriptive |
| Readability with many parameters | Degrades | Usually better |
| When reordering Java parameters | Must double-check positional placeholders | Name mapping stays intact if annotations stay |
| Common mistake | Mixing up `$2` and `$3` | Typo in the `@Param` name |

**Team recommendation:** pick one binding style consistently within **a single `@Query` statement**, especially with multiple conditions. Mixing `$1` and `$category` makes queries harder to audit, and some parameter-resolution paths may not support mixed styles as expected.

Across different layers of the app, you do not need to force one style for every scenario: short single-value queries can use `$1`, whereas longer queries usually benefit from named parameters.

## 5. How Does Spring Data Process `@Query`?

Example:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice")
List<Product> search(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

When the Repository method is invoked, two distinct substitutions occur:

```mermaid
flowchart TD
    A["Call Repository method"] --> B["Spring Data reads @Query"]
    B --> C["Resolve SpEL #n1ql to generate SELECT/FROM and type filter"]
    C --> D["Build SQL++ query with placeholders"]
    D --> E["Bind $category, $maxPrice from Java parameters"]
    E --> F["Couchbase Java SDK / Query Service"]
    F --> G["JSON rows from Query Service"]
    G --> H["Spring Data maps into Product"]
```

- **SpEL `#{#n1ql.selectEntity}`** generates the SQL++ portion used to return entities, including metadata needed for ID/CAS.
- **SpEL `#{#n1ql.filter}`** generates the document type discriminator condition if Spring Data mapping needs it.
- **Placeholders `$category` and `$maxPrice`** remain as value slots; they do not turn into field names or new SQL++ clauses.
- **Query Service** evaluates `WHERE` over documents, and Spring Data converts results into Java objects matching the return type.

Example of **pure** SQL++ to test the same condition in Query Workbench:

```sql
SELECT p.sku, p.category, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price <= 2000000;
```

The Workbench query uses literal values, whereas Spring Data code uses placeholders. Do not paste raw `#{#n1ql.selectEntity}` into Query Workbench: the server does not have Spring's SpEL evaluator.

**Note on entities:** the test query in Workbench selects only three fields, so it is not completely equivalent to the full-entity projection generated by `#n1ql.selectEntity`. When returning `List<Product>`, preserve appropriate metadata projection; a manual `SELECT sku, price` may omit ID/CAS, field mapping, and the type discriminator condition.

## 6. Passing the Right Java Types Into SQL++

Binding passes typed values rather than manually concatenating them into SQL++ strings. How each Java type translates to JSON/SQL++ also depends on the Spring Data converters and Couchbase SDK version in use, so complex types should be verified in real integration tests.

| Java Parameter | Example Value | Meaning When Bound |
| --- | --- | --- |
| `String` | `"keyboard"` | SQL++ string value |
| `long` / `Long` | `2000000L` | Numeric value |
| `boolean` / `Boolean` | `true` | Boolean value |
| `List<String>` | `List.of("keyboard", "mouse")` | List typically represented as a JSON array |
| `null` from reference types | `null` | May represent JSON `NULL`; check repository/binder contract |
| Date/time types | `Instant` or ISO 8601 string | Requires consistent conversion and query convention |

### Strings: Quotes Are Handled as Data

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND name = $name")
List<Product> findByExactName(@Param("name") String name);
```

If the product name is `"Keyboard 'Pro'"`, pass the raw Java string into `findByExactName(...)`. The framework/SDK binds the string type safely; never add quotes around placeholders or manually escape characters via string concatenation.

**Wrong:**

```java
// Quotes will make $name part of a SQL++ literal rather than
// a properly bound placeholder.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND name = '$name'")
List<Product> wrongNamedParameter(@Param("name") String name);
```

**Right:** `AND name = $name`. Any quotes belong inside the **value** passed from Java, never wrapping `$name` inside the query string.

### Numbers and Booleans: Avoid Turning Everything Into `String`

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = $enabled "
     + "AND price >= $minPrice AND price <= $maxPrice")
List<Product> findByRange(
    @Param("enabled") boolean enabled,
    @Param("minPrice") long minPrice,
    @Param("maxPrice") long maxPrice
);
```

The number `2000000` and string `"2000000"` do not have the same JSON type. SQL++ has its own type comparison rules, so price search logic should use proper numeric types and validate `minPrice <= maxPrice` before calling the Repository.

For monetary values with decimal places, consider integer minor units or a Java type like `BigDecimal` per domain convention. Do not casually use `double` to represent money when exact decimal arithmetic is needed.

### Passing a List for `IN`

Requirement "select products belonging to one of several categories":

```java
import java.util.List;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category IN $categories "
     + "AND active = true")
List<Product> findActiveInCategories(
    @Param("categories") List<String> categories
);
```

```java
List<Product> items = repository.findActiveInCategories(
    List.of("keyboard", "headset")
);
```

On the sample dataset, business results include KB-100, KB-200, and HS-100. Once the list is bound as a JSON array, the SQL++ condition is semantically equivalent to:

```sql
WHERE p.category IN ["keyboard", "headset"]
```

**Input contract checks:**

- Does an empty list mean "select no categories" or "apply no filter"? `category IN []` matches no products; it does not automatically mean "select all".
- A `null` list must be handled explicitly. Do not assume the binder or `IN` clause will silently skip the filter.
- For very large lists, consider size limits and performance rather than passing tens of thousands of values in a single parameter.

Never assemble `"'" + String.join(...) + "'"` to build `IN (...)` from user input. Binding keeps list elements strictly as **values**.

### Parameters in Nested JSON Conditions

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND specs.connection = $connection")
List<Product> findByConnection(
    @Param("connection") String connection
);
```

When calling `findByConnection("wireless")`, the Query Service compares the parameter against `specs.connection` in each JSON document. KB-200 and MS-100 match this example. The placeholder substitutes **the target value to compare**, not the `specs.connection` path itself.

### Parameters Inside `ANY` Over Arrays

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND ANY tag IN tags "
     + "    SATISFIES tag = $requestedTag "
     + "    END")
List<Product> findByTag(
    @Param("requestedTag") String tag
);
```

Calling `findByTag("wireless")` returns KB-200 and MS-100. **`tag`** on the left is a SQL++ local variable iterating the array, whereas **`$requestedTag`** is the parameter bound from Java. These two names are unrelated even if written identically.

If an array contains objects, you can still bind multiple values inside the same `SATISFIES`:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND ANY v IN variants "
     + "    SATISFIES v.color = $color AND v.stock >= $minStock "
     + "    END")
List<Product> findVariantByColorAndStock(
    @Param("color") String color,
    @Param("minStock") int minStock
);
```

This snippet assumes the collection has a `variants` JSON field containing an array of objects with `color` and `stock`; if mapping back to `Product`, the entity must declare the corresponding data structure. Both conditions sit inside the same `SATISFIES` to ensure **matching color and sufficient stock on the same variant**.

### `null` and `MISSING` Cases

Couchbase distinguishes JSON `null` (field exists with value null) from `MISSING` (no field at that path). Passing Java `null` to a placeholder **does not** tell the Query Service to find documents missing that field.

Suppose you want to inspect a `discount` field:

```sql
-- Find fields that exist with JSON null value.
WHERE discount IS NULL

-- Find fields that do not exist in the document.
WHERE discount IS MISSING

-- Find fields with a value other than NULL and MISSING.
WHERE discount IS VALUED
```

Do not use `discount = $value` with `value = null` expecting it to behave like `IS NULL` or `IS MISSING`. For existence/absence queries, pick an explicit query; if you need optional filters, consider building dynamic queries with `CouchbaseTemplate` instead of baking ambiguous null rules into every method.

### Timestamps: Standardize Storage Before Filtering

When documents store `createdAt` as UTC-normalized ISO 8601 strings, an illustrative Repository signature can accept boundary strings in the same format:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND createdAt >= $fromIso AND createdAt < $toIso")
List<Product> findCreatedBetween(
    @Param("fromIso") String fromIso,
    @Param("toIso") String toIso
);
```

For example, `"2026-11-01T00:00:00Z"` and `"2026-12-01T00:00:00Z"`. This is an illustrative query for documents **having a `createdAt` field**, which is not in the initial sample JSON. String comparisons carry reliable chronological meaning only when all values share a uniform ISO representation (timezone, precision, and format). If the application stores epoch milliseconds or another representation, use parameters and expressions suited to that storage format.

## 7. `LIKE` and Special Characters: Binding Does Not Alter Pattern Semantics

Parameterization prevents user data from being interpreted as arbitrary SQL++ syntax, yet it **does not disable the special meaning of wildcards in `LIKE`**:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND sku LIKE $pattern")
List<Product> findSkuLike(@Param("pattern") String pattern);
```

Calling `findSkuLike("KB-%")` finds KB-100 and KB-200 because `%` is a wildcard for any sequence of characters. `_` typically matches a single character. If a user enters a code containing `%` or `_` intending to match those characters **literally**, the application layer must construct the pattern and escaping rules according to the active SQL++ version. Do not confuse "match a string pattern" with "contains these literal characters".

`LIKE` is also different from full-text search. For product name autocomplete, typo tolerance, or relevance scoring, evaluate the Couchbase Search Service rather than assuming `LIKE "%term%"` will perform well on large datasets.

## 8. Things That Cannot Be Passed Through Value Placeholders

Placeholders `$1` and `$category` are designed for binding **values**. They must not be used like macros to substitute bucket names, collection names, field names, operators, or SQL++ keywords.

### Valid Example: Parameter Substituting a Value

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = $category
ORDER BY p.price DESC;
```

### Semantically Invalid Example: Parameter Substituting Identifiers

```sql
-- Do not use placeholders as collection names or field names.
SELECT p.sku
FROM $collection AS p
WHERE $fieldName = "keyboard";
```

Here `$collection` cannot be interpreted as the path `catalog.commerce.products`. `$fieldName` is also not "replaced with a JSON property name"; it is merely a **value**. Even if the Query Service accepts certain syntax, the semantics will not produce the dynamic query intended.

### Dynamic Sorting Requires an Allowlist

Suppose users can choose to sort by `sku` or `price`. Never concatenate arbitrary HTTP query parameters directly into SQL++ like this:

```java
// Wrong: sortField may contain untrusted syntax.
String unsafeQuery =
    "SELECT p.* FROM `catalog`.`commerce`.`products` AS p "
    + "ORDER BY " + sortField;
```

The application layer must validate `sortField` against an allowlist, such as `"sku"` and `"price"`, and the sort direction must belong to `ASC`/`DESC`. You can then use the `Sort`/`Pageable` mechanism supported by your Spring Data version or select from a finite set of controlled query templates. Search values remain bound normally.

**Never mix the two mechanisms:** allowlisting is for **identifiers/syntax**; parameter binding is for **values**. This boundary is essential to mitigate SQL++ injection risks.

### Pagination With `LIMIT` and `OFFSET`

In SQL++ statements supporting limit clauses, limits and offsets can be bound via integer parameters:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "ORDER BY sku ASC "
     + "LIMIT $limit OFFSET $offset")
List<Product> findPageByCategory(
    @Param("category") String category,
    @Param("limit") long limit,
    @Param("offset") long offset
);
```

For example, `findPageByCategory("keyboard", 10, 0)` fetches up to the first ten keyboards ordered by `sku`. The service layer should enforce a reasonable upper bound on `limit`, require `offset >= 0`, and guarantee stable ordering. If multiple documents can share the same `sku`, add a tie-breaker field in `ORDER BY`.

This is **manual pagination**. The method does not automatically return `Page<Product>` or run a `count` query. When using Spring Data's special `Pageable`/`Sort` parameters, verify the behavior of your Couchbase library version and avoid combining automatic `LIMIT/OFFSET` injection with a query that already writes them manually.

With deep pages, large offsets can force the Query Service to scan and skip many rows; in those cases consider keyset pagination. Documents can change between calls, so `LIMIT/OFFSET` alone provides no snapshot guarantee.

## 9. Optional Values and Filter Design Patterns

A search API might allow omitting `category`, `minPrice`, or `active`. There are two implementation approaches:

### Approach A — Pick a Dedicated Query Based on Provided Inputs

Define several explicit Repository methods, for example:

```java
List<Product> findByCategory(String category);

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice")
List<Product> findByCategoryAndPriceLimit(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

The service layer decides which method to call based on which fields were supplied. This works well when the number of condition combinations is small and each query can be tuned with dedicated indexes.

### Approach B — Build Dynamic Conditions via a Suitable Query API

With many optional fields, you can use `CouchbaseTemplate` or a dynamic query API to **include only active conditions** in `WHERE`. Field names, operators, and structure are built from controlled code; values are still bound. Check the exact API of your active Spring Data version.

A commonly seen SQL++ pattern is:

```sql
WHERE ($category IS NULL OR p.category = $category)
  AND ($maxPrice IS NULL OR p.price <= $maxPrice)
```

This is a **theoretical pattern** to express that a `null` parameter means "skip condition", not a default Spring Data contract. If you use this pattern, confirm the repository/binder handles `null` properly, evaluate `NULL`/`MISSING` behavior, and inspect `EXPLAIN`: `OR` branches on optional parameters can prevent optimal index selection. For many filters and high performance, dynamic predicate construction is usually easier to control.

**Key distinction:** a bound Java `null` (when supported) is a **NULL value**, not the document's **MISSING** state. Therefore, to find documents lacking the `category` property, use `p.category IS MISSING`, rather than inferring that check from a UI `null`.

## 10. Relationship to Indexes, Consistency, TTL/CAS, and Reactive APIs

Changing `$1` to `$category` only changes how **values are named and bound**. It does not make SQL++ use a better index on its own. Actual filter predicates determine index requirements.

Example query:

```sql
SELECT p.sku, p.category, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price <= 1600000;
```

You can consider a secondary index:

```sql
CREATE INDEX idx_products_category_price
ON `catalog`.`commerce`.`products`(category, price);
```

Then run:

```sql
EXPLAIN
SELECT p.sku, p.category, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price <= 1600000;
```

Design indexes around real conditions, checking how the optimizer scans indexes and how many documents must be fetched. When moving from Query Workbench to a Repository, remember `#{#n1ql.filter}` may add a discriminator predicate and `#{#n1ql.selectEntity}` generates entity projections. Test queries should reflect all of those pieces before drawing performance conclusions.

### Result Freshness

Couchbase's Query/Index Service can update indexes slightly after a document has been successfully written via Key/Value. Calling `repository.save(product)` and immediately searching via `@Query` under `NOT_BOUNDED` scan consistency may not yet see the new write. `REQUEST_PLUS` waits for the index to catch up with changes made prior to the request, at the cost of higher latency.

Renaming placeholders does not affect scan consistency. If you already know the document ID and need an immediate read, `findById` is usually the right path. For reporting or search queries, pick consistency according to business requirements and system load.

**TTL** sets document lifetime; **CAS** helps control concurrent updates; **transactions** govern groups of operations needing atomicity. `@Param` does not replace or trigger any of those mechanisms. They must be configured according to your application's storage model and transaction workflow.

### Reactive Repositories Follow the Same Binding Rules

Example:

```java
import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.repository.query.Param;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $category AND active = $enabled")
    Flux<Product> findActiveInCategory(
        @Param("category") String category,
        @Param("enabled") boolean enabled
    );
}
```

`Flux<Product>` changes how results are consumed under Reactor, yet SQL++ still uses `$category`/`$enabled` placeholders and Spring Data still resolves `@Param`. Reactive APIs do not remove indexing needs, do not automatically guarantee read-your-own-write via indexes, and do not change `NULL`/`MISSING` semantics.

## 11. Common Errors and How to Find Their Cause

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Binding cannot find parameter `$category` | `@Param("category")` missing or misspelled | Match placeholder and annotation text verbatim |
| Price results are wrong yet the query still runs | Swapped `minPrice`/`maxPrice` without updating `$1`, `$2` | Use named parameters or verify ordering via integration tests |
| `WHERE name = '$name'` fails to match names | Placeholder placed inside a string literal | Write `name = $name` and let the binder handle quoting |
| Boolean value passed as string `"true"` | Wrong input data type | Use `boolean/Boolean` for Boolean predicates |
| `IN` returns no results for an empty list | `category IN []` matches nothing | Define an explicit contract for empty lists |
| `LIKE` condition matches too many products | `%`, `_` act as wildcards | Escape patterns or choose another search mechanism |
| Using `$fieldName` for dynamic sorting fails | Placeholders are values, not identifiers | Allowlist fields and use controlled Sort/query mechanisms |
| SQL++ injection or quote errors | Concatenated user input into statement string | Bind `$1`/`$name` and avoid unsafe string concatenation |
| Query Workbench understands SQL++ but rejects `#{#n1ql.filter}` | SpEL is Spring Data-side syntax | Test Workbench with pure SQL++; use SpEL in Repositories |
| Workbench returns documents but Repository `@Query` returns empty | Type discriminator, scope/collection, or parameter values mismatch | Check documents saved via Spring Data and actual SQL++ |
| Repository returns entities missing ID/CAS | Hand-written `SELECT` lacks matching metadata projection | Use `#n1ql.selectEntity` for full entities; projections for DTOs |
| Query using `$limit` paginates strangely | Invalid limit/offset or unstable ordering | Validate `limit/offset` and add deterministic `ORDER BY` |
| Attribute query misses a newly saved document | Index updates asynchronously | Consider scan consistency or KV read by ID |
| Query is slow even though parameters bind properly | Missing index or index-unfriendly predicates | Run `EXPLAIN` on the corresponding query and dataset |

### Quick Diagnostic Workflow

1. **Check the annotations:** use `org.springframework.data.couchbase.repository.Query` and `org.springframework.data.repository.query.Param`.
2. **Match placeholders:** `$1` starts at the first Java parameter; `$name` must match `@Param("name")`.
3. **Verify value types:** string, number, Boolean, list, or null; these types do not convert arbitrarily.
4. **Verify SQL++ structure:** SpEL must be resolved by Spring Data; Query Service only understands the final SQL++.
5. **Check mapping:** bucket/scope/collection, entity discriminator, document ID/CAS, and return type.
6. **Check operations:** indexes, `EXPLAIN`, scan consistency, and data lag.

When debugging, follow your system's logging policy. Do not log parameters containing sensitive data, credentials, or raw connection strings just to confirm binding works.

## 12. Practice Exercises With Answers

The following exercises use the four documents from Section 1. For methods returning `Product`, save documents using the same Spring Data mapping and create suitable secondary indexes before running.

### Exercise 1 — Rewrite Positional Parameters as Named Parameters

**Prompt:**

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price <= $2")
List<Product> searchA(String category, long maxPrice);
```

**Answer:**

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice")
List<Product> searchB(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

Both declarations share the same goal. Calling `searchB("keyboard", 1600000)` returns KB-100.

### Exercise 2 — Fix an Ordering Bug

A method accepts `(String category, long minPrice, long maxPrice)` yet the query uses:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price >= $3 AND price <= $2")
List<Product> wrongRange(
    String category, long minPrice, long maxPrice
);
```

Problem: `$2` is `minPrice` and `$3` is `maxPrice`, so the bounds are inverted. **Fixed answer:**

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price >= $2 AND price <= $3")
List<Product> correctRange(
    String category, long minPrice, long maxPrice
);
```

This type of bug may not throw an exception because the SQL++ remains syntactically valid. It simply produces wrong results; testing with data inside the price range is a meaningful way to verify.

### Exercise 3 — Bind a List of Categories

**Requirement:** Return active products belonging to a list of categories without string concatenation for `IN`.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true AND category IN $categories")
List<Product> findActiveByCategories(
    @Param("categories") List<String> categories
);
```

**Answer when calling `findActiveByCategories(List.of("keyboard", "headset"))`:** KB-100, KB-200, and HS-100. Empty-list validation should live in the service layer according to the chosen API contract.

### Exercise 4 — Find Products by a User-Supplied Tag

**Requirement:** Iterate the `tags` array with named parameter `$tag`, without restricting to `tags[0]`.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND ANY t IN tags SATISFIES t = $tag END")
List<Product> findByTagName(@Param("tag") String tag);
```

**Answer when calling `findByTagName("wireless")`:** KB-200 and MS-100. To include only active products, add `AND active = true` to the `WHERE` clause.

### Exercise 5 — Distinguish SQL++ Injection From Special Characters

**Scenario:** A product name contains `'`. One developer concatenates the name directly into the SQL++ string with quotes, while another uses `name = $name`.

**Answer:** Use `name = $name` with Java parameter `@Param("name")`. User input is passed as data and cannot alter the predicate structure. With `LIKE`, wildcards must still be handled if literal matching is desired: binding does not strip `%` of its wildcard meaning.

### Exercise 6 — Design a Search Query With Optional Fields

**Scenario:** An API accepts `category`, `active`, `minPrice`, and `maxPrice`, all optional. Should you write one `@Query` full of `OR $param IS NULL` expressions or build dynamic conditions?

**Reference answer:** With few combinations and stable predicates, dedicated Repository methods work well. With many optional filters and strict indexing requirements, consider `CouchbaseTemplate` or a library-supported dynamic query API. Do not treat Java `null` as JSON `MISSING`; define each optional field explicitly. Inspect `EXPLAIN` before settling on the optimal pattern.

### Exercise 7 — Observe the Difference Between ID Lookup and Attribute Query

**Action:** Save a new `Product` via the Repository, then call `findById(id)` and a `@Query` filtering by `category`.

**Analysis answer:** Reading by ID normally uses Key/Value, whereas querying by `category` uses the Query Service and an index. Under scan consistency that does not wait for immediate index sync, `@Query` may temporarily miss the new write even when `findById` sees it. This is a consistency behavior, not a `@Param` bug.

## 13. Self-Check Questions

1. **Which Java parameter does placeholder `$1` refer to?** The first positional parameter, not the second.
2. **Where does `$maxPrice` get its name from?** From Spring Data's parameter name declaration, so use `@Param("maxPrice")`.
3. **Must the Java variable `priceLimit` match `@Param("maxPrice")`?** No. The string inside `@Param` defines the SQL++ parameter name.
4. **Should you put quotes around `$category`?** No. The binder passes string values properly.
5. **Can `$collection` be used to pick a collection from an HTTP request?** No. Collection names are identifiers/syntax, not query values.
6. **Can a single parameter be used twice in a query?** Yes, the same named placeholder can appear in multiple places.
7. **Why does `IN $categories` need an empty-list contract?** Because an empty array typically matches no elements rather than automatically skipping the filter.
8. **Does passing Java `null` equate to searching for `MISSING`?** No. `MISSING` is the state where a field is absent from the JSON document.
9. **Does changing `$1` to `$category` make a query faster?** No. Performance depends on conditions, indexes, data volume, sorting, and consistency.
10. **Are `#n1ql.selectEntity` and `$category` the same mechanism?** No. The first generates SQL++ via Spring Data; the second receives a value via parameter binding.

## Official References

- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, positional parameters, named parameters, SpEL, and Repository methods.
- [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): bucket, scope, and collection mapping.
- [Spring Data Couchbase — Template Query Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template-query-operations.html): query APIs and dynamic conditions.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): executing SQL++ and binding parameters in the SDK.
- [Couchbase SQL++ — SELECT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/selectintro.html): `WHERE`, `ORDER BY`, `LIMIT/OFFSET`, and result shapes.
- [Couchbase SQL++ — Collection Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/collectionops.html): using `ANY` over JSON arrays.
- [Couchbase SQL++ — Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing.html): index design and query plan analysis.

**Remember:** in Spring Data Couchbase `@Query`, **`$1/$2`** represent **positional** parameters, while **`$name` + `@Param("name")`** represent **named** parameters. Both bind **values**, never substituting identifiers or SQL++ syntax fragments. Use proper Java types, keep a clear boundary from SpEL `#{#n1ql...}`, ensure proper entity mapping, and verify indexes/consistency to build a safe, maintainable Couchbase access layer.
