# Parameter Binding and Avoiding Unsafe Query String Concatenation

> **Goal:** Design Couchbase SQL++ queries that accept application input without inserting user values into statement text. After this lesson, you can use positional parameters `$1` and named parameters `$category` with `@Param` in Spring Data Couchbase; use `QueryOptions.parameters(...)` in the Java SDK; distinguish **values** from **SQL++ identifiers/structure**; recognize risks from SpEL, `LIKE`, `IN`, and dynamic filters; and verify safety with integration tests.

In the **SPRING_DATA_COUCHBASE** module, applications map Java entities to JSON documents and access them through Repositories, `CouchbaseTemplate`, reactive APIs, or the Couchbase Java SDK. Documents are organized across **bucket/scope/collection**. When the document ID is already known, the KV API is usually appropriate; when filtering by `category`, price, status, and nested data, the Query Service executes **SQL++** (legacy name: N1QL).

Search inputs typically arrive from HTTP requests, filter UIs, queue messages, or import files. **Values from those sources must never turn into query syntax.** The foundational practice is keeping **SQL++ statement text fixed**, then **binding parameters** to pass values separately to the Query Service. However, binding only protects the syntactic boundary of **values**: it does not replace permission checks, business validation, or allowlists for field/collection names.

| Input Type | Example | How to Handle |
| --- | --- | --- |
| String values | `"keyboard"`, product name | Bind `$1` or `$category` |
| Numbers and Booleans | Max price, `active = true` | Typed binding; validate allowed range |
| Lists of values | Selected categories | Bind array; define empty-list semantics |
| `LIKE` patterns | SKU prefix, search string | Bind **and** handle wildcards per requirements |
| Column names/JSON paths | `price`, `sku` | Choose from an application-controlled identifier allowlist |
| `ASC`/`DESC`, `ORDER BY` structure | Sort order | Enum/allowlist or supported `Sort` API |
| Bucket/scope/collection | `catalog.commerce.products` | Fixed mapping/metadata and permission checks; never bind as values |
| Tenant/view permissions | Signed-in user's tenant | Obtain from trusted security context; enforce authorization |

## 1. Data Context and Search Contract

The illustrative application uses:

| Component | Value |
| --- | --- |
| Bucket | `catalog` |
| Scope | `commerce` |
| Collection | `products` |
| Repository | `ProductRepository` |
| Entity | `Product` |

Document ID `product::KB-101`:

```json
{
  "sku": "KB-101",
  "name": "TKL Mechanical Keyboard",
  "category": "keyboard",
  "price": 1450000,
  "active": true,
  "tenantId": "shop-a",
  "tags": ["mechanical", "gaming"],
  "specs": { "connection": "wired" }
}
```

Document ID `product::KB-202`:

```json
{
  "sku": "KB-202",
  "name": "Wireless Keyboard",
  "category": "keyboard",
  "price": 1950000,
  "active": true,
  "tenantId": "shop-a",
  "tags": ["wireless", "office"],
  "specs": { "connection": "wireless" }
}
```

Document ID `product::MS-303`:

```json
{
  "sku": "MS-303",
  "name": "Office Mouse",
  "category": "mouse",
  "price": 420000,
  "active": false,
  "tenantId": "shop-a",
  "tags": ["office", "wireless"],
  "specs": { "connection": "wireless" }
}
```

Document ID `product::KB-404`:

```json
{
  "sku": "KB-404",
  "name": "Mini Keyboard",
  "category": "keyboard",
  "price": 850000,
  "active": true,
  "tenantId": "shop-b",
  "tags": ["compact"],
  "specs": { "connection": "bluetooth" }
}
```

These JSON objects show business fields only. When saved with Spring Data, document bodies may also contain a type discriminator such as `_class`. If using `#{#n1ql.filter}` inside `@Query`, test data must carry a discriminator compatible with the entity's converter; do not assume JSON manually inserted in Workbench will be recognized by a Repository the same way Spring Data-saved documents are.

### Base Entity and Repository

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
    private String tenantId;
    private List<String> tags;
    private Specs specs;

    public Product() {}

    public static class Specs {
        private String connection;
        public Specs() {}
    }

    // Add getters/setters or constructors per project convention.
}
```

Bucket `catalog` is selected through Spring Data Couchbase configuration. `@Scope`/`@Collection` determine the entity's collection; `@Id` maps **the document key**, not an obligatory `id` JSON field in the body.

Requirements of a hypothetical search API:

```text
GET /api/products?category=keyboard&maxPrice=1600000
```

Callers can pick `category` and `maxPrice`. However, **`tenantId` must be obtained by the server from the authenticated context**; users must never be allowed to switch tenants simply by altering a query parameter. For tenant `shop-a`, filtering by keyboard category, price at most 1,600,000, and active returns KB-101. KB-202 exceeds the price, and KB-404 belongs to another tenant.

## 2. Risks of Concatenating SQL++ Strings From Input

Here is an **unsafe** pattern:

```java
// Anti-pattern: do not use in production code.
String unsafeSql =
    "SELECT p.sku, p.price "
  + "FROM `catalog`.`commerce`.`products` AS p "
  + "WHERE p.category = '" + categoryFromRequest + "' "
  + "AND p.price <= " + maxPriceFromRequest;
```

The problem is not Java's `+` operator in general, but **concatenating untrusted data into positions belonging to SQL++ text**:

- If category contains quotes, the statement can fail with syntax errors.
- If input contains characters carrying SQL++ meaning, it risks altering filter logic rather than being treated as a plain string.
- If price arrives as an unparsed, unvalidated HTTP string, malformed data can land in a numeric slot.
- If the tenant predicate is also concatenated or omitted, the risk is not just SQL++ injection, but **cross-tenant data leakage**.

String concatenation also hurts maintainability: developers must manually quote/escape values and easily get `NULL`, arrays, and special characters wrong. Ad-hoc `replace("'", "...")` is not a comprehensive defense because SQL++ syntax includes many literal, identifier, and expression forms.

**Rule:** Write query structure once; bind values at call time. Avoid designing APIs that accept raw strings like `"WHERE price < 1000000"` or `"ORDER BY ..."` from clients and forward them directly to the Query Service.

### Comparing Queries With and Without Binding

Unsafe:

```java
String sql = "SELECT p.sku FROM `catalog`.`commerce`.`products` AS p "
           + "WHERE p.name = '" + nameFromRequest + "'";
```

Safe with binding:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.name = $name;
```

In the second statement, `$name` is a **value placeholder**. A product name containing quotes or special characters is still passed as a string value; it never becomes a query operator or field name.

## 3. Spring Data `@Query` With Positional Parameters `$1`, `$2`

In a Spring Data Couchbase Repository, `$1` refers to the method's **first** argument, and `$2` refers to the **second**. Indexing starts at 1, unlike standard 0-based Java arrays.

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $1 "
         + "AND price <= $2 "
         + "AND active = true")
    List<Product> findActiveUnderPrice(
        String category, long maxPrice
    );
}
```

Call example:

```java
List<Product> results =
    productRepository.findActiveUnderPrice("keyboard", 1600000L);
```

On the sample data, results include KB-101 and KB-404 when tenant filtering is not yet applied. **Proper value binding does not automatically make a query authorization-safe.** Tenant predicates must be added independently.

| Java Argument | Illustrative Value | Placeholder |
| --- | --- | --- |
| `category` | `"keyboard"` | `$1` |
| `maxPrice` | `1600000L` | `$2` |

Do not wrap string placeholders in quotes:

```java
// WRONG: '$1' is a SQL++ string literal, no longer a parameter.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = '$1'")
List<Product> wrongQuotedCategory(String category);
```

Write `category = $1`; the driver/binder sends the string-typed value without extra quotes around the placeholder.

### Ordering Mix-Up Risk

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND price >= $2 AND price <= $3 "
     + "AND category = $1")
List<Product> findByPriceRange(
    String category, long minPrice, long maxPrice
);
```

This statement is valid because `$2` matches `minPrice` and `$3` matches `maxPrice`. If someone swaps the two Java parameters without updating the placeholders, the query still runs yet returns wrong data. With multiple parameters of the same type, consider switching to **named parameters**.

## 4. Named Parameters `$category` and `@Param`

Named parameters make predicate intent explicit:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

// Placed inside ProductRepository.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "AND price BETWEEN $minPrice AND $maxPrice "
     + "AND active = $enabled")
List<Product> findWithNamedCriteria(
    @Param("category") String category,
    @Param("minPrice") long from,
    @Param("maxPrice") long to,
    @Param("enabled") boolean active
);
```

The snippet above illustrates a method declared **inside a Repository interface**. The names `$minPrice` and `$maxPrice` must match the strings inside `@Param(...)`; Java variables can be named `from` and `to` without affecting binding as long as the annotations match.

```java
List<Product> items = productRepository.findWithNamedCriteria(
    "keyboard", 1000000L, 2000000L, true
);
```

On the sample dataset, KB-101 and KB-202 match the price range; KB-404 is cheaper than `minPrice`, even though it is a keyboard. Tenant filtering is still absent in this snippet.

### Name Matching Rules

| Component | Example | Must Match |
| --- | --- | --- |
| JSON field name | `price` | Stored data and `@Field` rules |
| SQL++ placeholder | `$minPrice` | `@Param("minPrice")` string |
| Annotation | `@Param("minPrice")` | Named placeholder in `@Query` |
| Java variable name | `from` | Not required to match placeholder when using `@Param` |

Projects can compile with parameter-name metadata (such as `-parameters`) to support automatic resolution in some mechanisms; however, for `@Query` using named placeholders, **explicit `@Param`** keeps the contract clear and less build-dependent.

Use **either positional or named parameters consistently within a single `@Query`**, never mixing them just because one predicate seems shorter. Combining `#{#n1ql.selectEntity}` (SpEL) with `$category` (binding) in the same query is normal: that is not mixing two placeholder styles.

### A Single Parameter Can Be Reused Multiple Times

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND (sku = $term OR name = $term)")
List<Product> findSkuOrExactName(
    @Param("term") String term
);
```

Both `$term` occurrences receive the same **value**. If `term` contains quotes, it is still bound as a string; note that this pattern performs **exact equality**, not fuzzy or full-text search.

## 5. Couchbase Java SDK: Passing Query Parameters

For custom SQL++ queries not executed via a Repository, use `Cluster.query` and `QueryOptions.parameters(...)`. **Never concatenate input into SQL++** even outside Spring Data `@Query`.

### Named Binding

```java
import java.util.List;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public class ProductSearch {
    private final Cluster cluster;

    public ProductSearch(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<JsonObject> findActiveByCategoryAndPrice(
            String category, long maxPrice) {

        String sql = """
            SELECT p.sku AS sku, p.price AS price
            FROM `catalog`.`commerce`.`products` AS p
            WHERE p.category = $category
              AND p.price <= $maxPrice
              AND p.active = true
            ORDER BY p.sku ASC
            """;

        JsonObject params = JsonObject.create()
            .put("category", category)
            .put("maxPrice", maxPrice);

        QueryResult result = cluster.query(
            sql,
            queryOptions().parameters(params)
        );
        return result.rowsAsObject();
    }
}
```

This example uses Java 17+ for text blocks. `Cluster` must be configured and reused over the app's lifecycle. The query is sent with **fixed structure** and two typed values; `rowsAsObject()` fits because each `SELECT` row here is a two-field JSON object.

### Positional Binding

```java
import com.couchbase.client.java.json.JsonArray;

String sql = """
    SELECT p.sku, p.price
    FROM `catalog`.`commerce`.`products` AS p
    WHERE p.category = $1 AND p.price <= $2
    """;

JsonArray args = JsonArray.from("keyboard", 1600000);

QueryResult result = cluster.query(
    sql,
    queryOptions().parameters(args)
);
```

The first element of `JsonArray` corresponds to SQL++ placeholder `$1`; the second corresponds to `$2`. Java arrays start at index 0, while SQL++ positional placeholders start at 1.

### Don't Forget Data Types

```java
JsonObject params = JsonObject.create()
    .put("category", "keyboard")   // String
    .put("maxPrice", 1600000L)     // Number
    .put("enabled", true);         // Boolean
```

Passing `"1600000"` (a string) instead of `1600000` (a number) can trigger wrong-type comparisons or unexpected results. Binding **does not automatically enforce business constraints** such as non-negative prices, list size limits, or which tenant a caller is allowed to filter.

### The SDK Does Not Resolve SpEL

Strings like `"#{#n1ql.selectEntity} WHERE ..."` only have meaning inside Spring Data's `@Query` parser. If sent verbatim to `Cluster.query`, the Query Service has no idea what `#{...}` means. In the SDK, write pure SQL++ with keyspaces/aliases and parameters; if entity mapping is needed, choose a mapping API rather than assuming a `JsonObject` is a full Java entity.

## 6. Value Placeholders Do Not Substitute Field or Collection Names

SQL++ maintains a clear boundary between **values** and **syntax**. Placeholders apply to numbers, strings, Booleans, arrays, or objects as supported by the API. They are **not identifier substitution macros**.

**Valid** example:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = $category;
```

**Semantically wrong** examples:

```sql
-- Do not use placeholders to substitute collection names.
SELECT p.sku FROM $collection AS p;

-- $field is a value, not a JSON property name.
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE $field = "keyboard";
```

A clause like `WHERE $field = "keyboard"`, if accepted syntactically, compares the **parameter value** to the string; it is not equivalent to `WHERE p.category = "keyboard"`. Field names must be **application-controlled** syntax, never arbitrary client strings.

### Allowlist for Searchable Field Names

Suppose an admin page lets users pick **SKU** or **category** for an equality search. Define a fixed choice set:

```java
public enum SearchField {
    SKU,
    CATEGORY
}

public final class ProductFieldNames {
    private ProductFieldNames() {}

    public static String sqlppPath(SearchField field) {
        return switch (field) {
            case SKU -> "p.sku";
            case CATEGORY -> "p.category";
        };
    }
}
```

After parsing/validating an HTTP value into `SearchField`, only **those two constant strings** can be placed into the SQL++ path:

```java
String field = ProductFieldNames.sqlppPath(
    SearchField.CATEGORY
);

String sql = """
    SELECT p.sku, p.category
    FROM `catalog`.`commerce`.`products` AS p
    WHERE %s = $value
    """.formatted(field);

JsonObject params = JsonObject.create()
    .put("value", "keyboard");

QueryResult result = cluster.query(
    sql, queryOptions().parameters(params)
);
```

Here, **`field` is not raw request data**: it is a constant string picked from an enum, incapable of carrying foreign SQL++ expressions. The `"keyboard"` value still uses `$value`. This is a legitimate way to construct query structure from trusted choices—**fundamentally different** from directly concatenating `fieldFromHttp`.

With a small, fixed number of fields, it can be even simpler: write two separate Repository methods or use derived queries `findBySku`/`findByCategory`. Do not write a dynamic builder just to save a single `@Query`.

### Dynamic `ORDER BY` and Sort Direction

Never pass `"DESC"` into `$direction` expecting the Query Service to treat it as a keyword:

```sql
-- Not a way to bind ORDER BY direction.
ORDER BY p.price $direction
```

Instead, permit only:

- **Fields:** `price` or `sku`.
- **Directions:** `ASC` or `DESC`.
- **Tie-breaker:** `sku` or document ID for deterministic ordering when paginating.

Service-layer example:

```java
public enum SortColumn { PRICE, SKU }
public enum SortDirection { ASC, DESC }

public static String orderBy(
        SortColumn column, SortDirection direction) {
    String field = switch (column) {
        case PRICE -> "p.price";
        case SKU -> "p.sku";
    };
    String order = switch (direction) {
        case ASC -> "ASC";
        case DESC -> "DESC";
    };
    return "ORDER BY " + field + " " + order + ", META(p).id ASC";
}
```

Both string concatenations here use **only developer-defined enum identifier/keyword constants**. Filter values in `WHERE` must still be bound. If your Spring Data version supports `Sort`/`Pageable` for the scenario, prefer the framework's mechanism paired with an allowlist of permitted properties instead of manually assembling `ORDER BY`.

### Bucket/Scope/Collection Names Are Not User Parameters

In Spring Data Couchbase, `@Scope` and `@Collection` map entities to keyspaces. SpEL variables `#{#n1ql.bucket}`, `#{#n1ql.scope}`, and `#{#n1ql.collection}` supply metadata from the framework.

**Never feed HTTP `?collection=...` input into SpEL** to construct `FROM`. If an app genuinely needs to select among multiple collections, map an authorized enum onto a fixed list of keyspaces while verifying the user has access to that source. An API allowing arbitrary bucket selection can leak data even when every `WHERE` condition uses proper binding.

## 7. SpEL Text Interpolation Differs From SQL++ Binding

Spring Data Couchbase `@Query` can contain SpEL expressions `#{...}`. They are evaluated when Spring Data prepares the query and can **insert text into the SQL++ statement**. They are not a direct substitute for query parameters.

Standard example for full entities:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category")
List<Product> findByCategorySafe(
    @Param("category") String category
);
```

Where:

| Symbol | Role |
| --- | --- |
| `#{#n1ql.selectEntity}` | Spring Data builds `SELECT/FROM` per mapping |
| `#{#n1ql.filter}` | Spring Data builds the type discriminator condition |
| `$category` | Query Service receives the bound **value** |
| `@Param("category")` | Spring Data links the SQL++ name to the Java argument |

### Warning on Interpolating Arguments via SpEL

A pattern that can appear in advanced examples:

```java
// Risky example: never accept raw fieldName from the client.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND #{[0]} = $2")
List<Product> searchByDynamicField(
    String fieldName, String expectedValue
);
```

`#{[0]}` is **SpEL accessing the first Java argument**, 0-indexed, and **interpolating it into SQL++ text**. Meanwhile `$2` is a SQL++ value placeholder for the second argument, 1-indexed. If a caller passes an unvalidated `fieldName` into `#{[0]}`, the query structure can be altered even though `expectedValue` is bound properly.

**Safe practice:** any field/path SpEL is allowed to insert must come from an application-controlled enum/constant. For comparable data like category, name, price, email, or product SKU, use `$1`/`$name` placeholders instead of SpEL interpolation.

### Anti-Pattern: Interpolating Values Into Literals

```java
// DO NOT USE: SpEL inserts argument into a SQL++ literal.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND name = '#{[0]}'")
List<Product> unsafeByName(String name);
```

A product name containing quotes can break the literal or affect syntax. Correct form:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND name = $1")
List<Product> safeByName(String name);
```

### Type Filters Are Not Authorization

`#{#n1ql.filter}` serves entity-type discrimination. It does not verify caller tenant, role, or view permissions. In a multi-tenant shared collection, **a query using a SpEL type filter can still read another tenant's data** if an independent permission predicate is missing.

## 8. `LIKE`: Binding Preserves Wildcard Semantics

A requirement to find products by SKU prefix might use `LIKE`:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND sku LIKE $pattern "
     + "ORDER BY sku ASC")
List<Product> findBySkuPattern(
    @Param("pattern") String pattern
);
```

`findBySkuPattern("KB-%")` returns SKUs KB-101, KB-202, and KB-404. Binding ensures `"KB-%"` cannot turn into arbitrary `WHERE` syntax, **yet `%` remains a `LIKE` wildcard**. Likewise, `_` matches a single character per SQL++ rules.

### Distinguishing Pattern Search From Literal Search

| User Input | Intent | How to Handle |
| --- | --- | --- |
| `KB-` | Find SKUs starting with `KB-` | Build a controlled prefix pattern and bind it |
| `KB-%` | User intentionally enters a SQL++ pattern | Permit only if UI/API is explicitly designed for pattern matching |
| `100%` | Search for literal text `100%` | Escape wildcards per SQL++ rules or use exact match / another search method |
| `a_b` | Search for literal underscore | Escape wildcards appropriately; do not assume `_` is literal |

### Building a Prefix While Still Binding

```java
public List<Product> searchBySkuPrefix(String prefix) {
    if (prefix == null || prefix.isBlank() || prefix.length() > 40) {
        throw new IllegalArgumentException("Invalid SKU prefix");
    }
    // If the API allows % or _ in input, escape them first per
    // the LIKE rules of your Couchbase version.
    if (prefix.contains("%") || prefix.contains("_")) {
        throw new IllegalArgumentException("Wildcards are not accepted");
    }

    String pattern = prefix + "%";
    return productRepository.findBySkuPattern(pattern);
}
```

This example **explicitly rejects user-supplied wildcards** so `%` can be appended cleanly at the end of the pattern. The `pattern` string **is still bound** via `@Param`; never concatenate it into SQL++ text.

If legitimate product SKUs contain `%` or `_`, rather than forbidding them, implement wildcard escaping per your Couchbase version's SQL++ specification and test against real data. Never assume escaping from a relational database behaves identically. For fuzzy matching, relevance ranking, or natural-language keywords, consider the **Couchbase Search Service** instead of running `LIKE "%term%"` over huge datasets.

**Binding prevents injection, not overly broad or expensive queries.** For public search endpoints, add input length caps, result limits, rate limiting, and suitable indexes/query plans.

## 9. Passing Arrays to `IN` and `ANY`

For a set of categories, use an array parameter rather than concatenating `"('keyboard','mouse',...)"`.

### `IN` With a Repository

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category IN $categories "
     + "AND active = true")
List<Product> findActiveInCategories(
    @Param("categories") List<String> categories
);
```

Call:

```java
List<Product> items = productRepository.findActiveInCategories(
    List.of("keyboard", "mouse")
);
```

On the sample data, three active products match: KB-101, KB-202, and KB-404; MS-303 is a mouse with `active = false`. Even with proper binding, this query **lacks a tenant filter**, so do not use it as-is for APIs that must isolate shop-a and shop-b.

With the SDK, pass a JSON array inside named parameters:

```java
import com.couchbase.client.java.json.JsonArray;

String sql = """
    SELECT p.sku, p.category
    FROM `catalog`.`commerce`.`products` AS p
    WHERE p.category IN $categories
    """;

JsonObject parameters = JsonObject.create()
    .put("categories", JsonArray.from("keyboard", "mouse"));

QueryResult result = cluster.query(
    sql, queryOptions().parameters(parameters)
);
```

### Contract for Empty Arrays

`category IN []` has no elements to match. **An empty list does not automatically mean "return all".** The service layer should define:

- Empty array → empty result, possibly returned immediately without querying.
- Empty array → omit category filter, while still enforcing tenant/permission limits and pagination.
- Empty array → validation error, if the API requires selecting at least one category.

Never silently "drop all `WHERE` clauses" just because the client sent an empty list; that could expose unintended data.

### `ANY` Over JSON Arrays

`tags` is a string array. Find documents containing a bound tag:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND ANY tag IN tags "
     + "SATISFIES tag = $tag END")
List<Product> findWithTag(@Param("tag") String tag);
```

With `tag = "wireless"`, KB-202 and MS-303 match on the original data. `tag` after `ANY` is a **SQL++ local variable**, not Java input; `$tag` is the bound value from the caller.

If an array holds objects (such as `variants` with `color` and `stock`), keep conditions belonging to **the same element** inside one `SATISFIES`:

```sql
WHERE ANY v IN p.variants
      SATISFIES v.color = $color AND v.stock >= $minStock
      END;
```

This checks documents **having a `variants` field matching that schema**; the sample dataset at the top of the lesson does not yet include this array. Do not split into separate `ANY color` and `ANY stock` predicates when the intent requires the same variant to be both the right color and in stock.

## 10. `NULL`, `MISSING`, and Optional Parameters

Couchbase distinguishes:

- `NULL`: the field exists in JSON with value `null`.
- `MISSING`: the field does not exist at the accessed path.
- **Java null**: an application-side parameter value whose transmission/conversion depends on the API/binder.

SQL++ examples:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS NULL;

SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS MISSING;

SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS VALUED;
```

Do not write `discount = $value` with `value = null` assuming it behaves like `IS NULL` or `IS MISSING`. `NULL`/`MISSING` follow multi-valued logic, and comparison expressions must be chosen intentionally.

### Queries With Optional Filters

Suppose a search form allows omitting `category` or `maxPrice`. Two approaches exist:

**Approach A: several static methods with clear contracts.**

```java
List<Product> findByCategory(String category);

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice")
List<Product> findByCategoryAndMaxPrice(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

The service selects the method matching which fields the user provided. Each query has fixed structure, making index design and testing straightforward.

**Approach B: build dynamic conditions in a controlled way.** With many independent options, use `CouchbaseTemplate` or the SDK and a builder permitting only **static condition templates** defined by the app; each condition's values remain bound. Never accept an arbitrary `WHERE` string from a client.

A commonly seen SQL++ pattern is:

```sql
WHERE ($category IS NULL OR p.category = $category)
  AND ($maxPrice IS NULL OR p.price <= $maxPrice)
```

This pattern is **appropriate only when the app explicitly defines null parameters as skipping the filter**, the binder/version passes null properly, and performance has been analyzed. `OR` branches can yield less selective index plans; for complex filters, prefer dynamic queries built from allowlisted components.

**Never let "no category provided" erase tenant or authorization predicates.** Business filters can be optional, while access constraints must always stay enforced.

## 11. Tenant Isolation and Authorization Cannot Be Delegated Entirely to Binding

Consider two keyboard documents: KB-101 (`shop-a`) and KB-404 (`shop-b`). Even a query using safe binding:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category")
List<Product> allTenantsByCategory(
    @Param("category") String category
);
```

can still return documents from both tenants. **There is no SQL++ injection** here, yet there is still a risk of **data exposure due to missing authorization**.

### Repository With Tenant Constraints

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND tenantId = $tenantId "
     + "AND category = $category "
     + "AND active = true "
     + "AND price <= $maxPrice")
List<Product> findVisibleProducts(
    @Param("tenantId") String trustedTenantId,
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

The service layer pulls the tenant from an **authenticated and authorized** source:

```java
public List<Product> listVisibleProducts(
        String category, long maxPrice) {

    String tenant = tenantProvider.requireAuthorizedTenant();
    validateCategory(category);
    validatePriceLimit(maxPrice);

    return productRepository.findVisibleProducts(
        tenant, category, maxPrice
    );
}
```

This is an illustrative service-class snippet; `tenantProvider` and `validate...` helpers are implemented by your project. There is no default Spring Data API named `requireAuthorizedTenant()`. If a `shop-a` caller asks for keyboards under 1.6 million, the result is KB-101.

**Why not take `tenantId` directly from HTTP?** Because users can tamper with query parameters to pass another tenant. Even though that value is bound with complete syntactic safety, the app would still read unauthorized data. Binding and authorization are **two distinct layers of defense**.

### `AND/OR` Parenthesis Bugs Can Bypass Tenant Filters

```sql
-- ANTI-PATTERN: the OR branch escapes the tenant filter.
WHERE p.tenantId = $tenantId
  AND p.category = $category
   OR p.price <= $maxPrice;
```

Because `AND` binds tighter than `OR`, `p.price <= $maxPrice` can match documents from other tenants.

Correct when business logic requires "within this tenant, (matching category OR cheap enough)":

```sql
WHERE p.tenantId = $tenantId
  AND (p.category = $category OR p.price <= $maxPrice);
```

Tenant constraints must also be enforced on **KV reads by ID** (`findById`), not only inside `@Query`. If an endpoint lets callers supply arbitrary document IDs, the service must verify access on the returned document or use a key/collection isolation model.

### Authorization Constraints on Write Operations

For SQL++ `UPDATE` or `DELETE`, missing tenant constraints are even more dangerous since they can mutate another tenant's documents:

```sql
-- Illustrative example of mandatory predicates; DO NOT run in production.
UPDATE `catalog`.`commerce`.`products` AS p
SET p.active = false
WHERE p.tenantId = $trustedTenantId
  AND p.sku = $sku;
```

`$trustedTenantId` and `$sku` require value binding, yet **the caller must also hold permission to perform the action**. Application layer, Couchbase RBAC, and keyspace boundaries must work together; never infer write permission from mere knowledge of a document ID.

## 12. Building Safe Dynamic Queries From Constant Fragments

An API with many optional filters does not necessarily need ten Repository methods. You can assemble SQL++ from **validated constant fragments**, binding all input values.

Example inside an SDK-based service:

```java
import java.util.List;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public class SafeProductSearch {
    private final Cluster cluster;

    public SafeProductSearch(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<JsonObject> search(
            String trustedTenantId,
            String category,
            Long maxPrice,
            int requestedLimit) {

        if (trustedTenantId == null || trustedTenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenant");
        }
        if (requestedLimit < 1 || requestedLimit > 100) {
            throw new IllegalArgumentException("Limit out of range");
        }
        if (category != null && category.length() > 100) {
            throw new IllegalArgumentException("Category too long");
        }
        if (maxPrice != null && maxPrice < 0) {
            throw new IllegalArgumentException("Negative price");
        }

        StringBuilder sql = new StringBuilder("""
            SELECT p.sku AS sku, p.name AS name, p.price AS price
            FROM `catalog`.`commerce`.`products` AS p
            WHERE p.tenantId = $tenantId
              AND p.active = true
            """);

        JsonObject args = JsonObject.create()
            .put("tenantId", trustedTenantId)
            .put("limit", requestedLimit);

        if (category != null && !category.isBlank()) {
            sql.append(" AND p.category = $category");
            args.put("category", category);
        }
        if (maxPrice != null) {
            sql.append(" AND p.price <= $maxPrice");
            args.put("maxPrice", maxPrice);
        }

        sql.append(" ORDER BY p.sku ASC, META(p).id ASC");
        sql.append(" LIMIT $limit");

        QueryResult result = cluster.query(
            sql.toString(),
            queryOptions().parameters(args)
        );
        return result.rowsAsObject();
    }
}
```

In the code above:

1. **Every appended SQL++ segment is an application constant string** (from a predefined set of predicates).
2. **Every variable value is bound** via `args.put(...)`.
3. `tenantId` and `active` predicates are always present, even when no optional filter is supplied.
4. `LIMIT` is capped at 100; ordering is explicit. With real data, check whether `sku` is unique and pick an appropriate tie-breaker.
5. `trustedTenantId` must still originate from a **trusted authorization source**; parameter or variable naming alone does not make it trustworthy.

This example teaches the safe-builder concept. If a shared collection stores multiple document types, add a type discriminator matching your Spring Data mapping rather than assuming every row is a `Product`. When filters are complex and queries use Spring Data mapping, evaluate `CouchbaseTemplate` or dynamic query APIs supported by your project's **version**.

### Why Does Even a Safe Builder Still Need Tests?

Optional predicates can affect:

- **Logic:** if `category` is omitted, the query may return all categories for that tenant, yet must never drop the tenant check.
- **Performance:** different `WHERE` combinations require different indexes and can trigger `Fetch` or large scans.
- **Data model:** `NULL/MISSING` fields and nested objects may behave unexpectedly against predicates.
- **Pagination:** data mutations between requests can cause duplicates or gaps with offset pagination.

Never equate "it uses binding" with "the query is already optimized and safe to run on any dataset".

## 13. Checking Input Types, Ranges, and Sizes

Binding ensures input stays in a value role, yet **does not prove values are valid for business rules**.

| Field | Example Rule | Why Needed? |
| --- | --- | --- |
| `category` | Non-blank, max 100 chars, within allowed categories if domain requires | Avoids pointless queries and invalid requests |
| `maxPrice` | Non-negative integer within app-defined bounds | Prevents type mismatches / resource abuse |
| `active` | Actual Boolean, not an arbitrary string `"true"` | Ensures typed JSON comparisons |
| `categories` | Non-null list, max 30 elements, no empty strings | Caps input size; clarifies empty contract |
| `skuPrefix` | Character/length limits, explicit wildcard policy | Avoids overly broad `LIKE` and abnormal inputs |
| `pageSize` | Between 1 and 100 | Stops callers from requesting millions of rows |
| `sortBy` | Enum `PRICE`/`SKU` | Prevents arbitrary `ORDER BY` syntax |
| `tenantId` | Derived from authenticated security context | Isolates data |

### Monetary Types

In these examples, prices use `Long` representing integer VND units. For currencies with fractional units, use a type/unit with exact precision such as **integer minor units** or `BigDecimal` per your JSON converter and storage convention. Never use `double` for money when exact decimal arithmetic must be preserved.

### Timestamp Types

If documents store `createdAt` as UTC ISO 8601 strings, boundary strings in the same format can be bound; note that string comparisons match chronological order only when format, timezone, and precision are uniform. If data stores epoch milliseconds, use numeric parameters instead. The binder does not fix inconsistent timestamp representations.

### `LIMIT` and `OFFSET`

`LIMIT`/`OFFSET` accept numeric values in SQL++/versions that support parameter binding there:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "ORDER BY sku ASC "
     + "LIMIT $limit OFFSET $offset")
List<Product> findPage(
    @Param("category") String category,
    @Param("limit") long limit,
    @Param("offset") long offset
);
```

`limit` must be positive with a sensible upper bound; `offset` must be non-negative and bounded. Deep offset pagination can be costly and provides no snapshot guarantee between requests; consider *keyset pagination* where suitable.

**Never casually combine hand-written `LIMIT/OFFSET` with Spring Data's `Pageable` parameter**, as the framework may append pagination a second time depending on version.

## 14. Binding in Write Queries: `UPDATE`, `DELETE`, and `RETURNING`

Parameter binding applies to **SQL++ DML** just as it does to `SELECT`. It passes values without turning them into syntax, yet **does not automatically ensure writes only touch authorized documents**.

### Syntactically Safe Update Example

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS $documentId
SET p.price = $newPrice
WHERE p.tenantId = $trustedTenantId
RETURNING META(p).id AS documentId,
          p.price AS price;
```

With the SDK, `documentId`, `newPrice`, and `trustedTenantId` must all be bound. Keyspace and field names remain static structure controlled by the developer.

When updating a single entity by ID, `findById` followed by `save` with `@Version` (CAS) usually expresses optimistic locking more cleanly. **SQL++ DML does not automatically trigger `repository.save` callbacks, converters, or CAS checks.** Under concurrent updates, design explicit conflict/transaction handling.

### Controlled Delete Example

```sql
DELETE FROM `catalog`.`commerce`.`products` AS p
WHERE p.tenantId = $trustedTenantId
  AND p.category = $category
  AND p.active = false
RETURNING META(p).id AS documentId;
```

Before deleting, **preview the ID list with a `SELECT`** using matching conditions and prepare an audit/recovery plan. A `DELETE` without `WHERE` can wipe massive amounts of data; adding `RETURNING` only changes what comes back, not how dangerous the operation is.

### `RETURNING` Can Expose Sensitive Data

`DELETE ... RETURNING *` or `UPDATE ... RETURNING *` can return full document bodies. Never pass those straight into API responses or logs if they contain customer/tenant fields not meant to be exposed. Project minimal fields, such as ID and SKU, while enforcing Couchbase RBAC Query Select permissions on returned data.

### SpEL for DELETE in Spring Data

Spring Data Couchbase provides `#{#n1ql.delete}` and `#{#n1ql.returning}` for deleting and returning entities:

```java
@Query("#{#n1ql.delete} WHERE #{#n1ql.filter} "
     + "AND META().id = $id "
     + "AND tenantId = $tenantId "
     + "#{#n1ql.returning}")
Product deleteVisibleProduct(
    @Param("id") String id,
    @Param("tenantId") String trustedTenantId
);
```

This pattern is a method **inside `ProductRepository`** and must be tested with your active Spring Data version. `#n1ql.delete` generates `DELETE FROM` for the keyspace; `#n1ql.filter` restricts entity type; `$id` and `$tenantId` are bound values. `#n1ql.returning` generates the `RETURNING` clause for entity mapping—it does not perform permission checks on its own.

Even though a `Product` is returned, the document has already been removed from the database. A "just-deleted" object cannot serve as a durable snapshot without a proper auditing mechanism.

## 15. Indexes, Performance, and Scan Consistency

A properly bound query **does not automatically run fast**. SQL++ still requires indexes matching `WHERE` and `ORDER BY` on **the right collection**.

Suppose an API frequently searches active products by `tenantId`, `category`, and `price`:

```sql
SELECT p.sku, p.name, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.tenantId = $tenantId
  AND p.category = $category
  AND p.active = true
  AND p.price <= $maxPrice
ORDER BY p.price ASC, p.sku ASC
LIMIT $limit;
```

A candidate index to evaluate:

```sql
CREATE INDEX idx_product_tenant_category_active_price
ON `catalog`.`commerce`.`products`(
  tenantId, category, active, price, sku
);
```

This is **not a universally mandatory optimal index** for every dataset: key ordering, selectivity, and projected fields must be evaluated against actual workloads. An index on `commerce.products` is not shared with an identically named collection in another scope.

### Using `EXPLAIN` With Representative Data

To analyze plans in Query Workbench, use structurally equivalent pure SQL++ with representative literal values or Workbench query parameters:

```sql
EXPLAIN
SELECT p.sku, p.name, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.tenantId = "shop-a"
  AND p.category = "keyboard"
  AND p.active = true
  AND p.price <= 1600000
ORDER BY p.price ASC, p.sku ASC
LIMIT 20;
```

Check which index the Query Service picks, whether a document `Fetch` is needed, whether an extra `Sort` step runs, and the scan range. A `@Query` returning full entities may include ID/CAS projections and SpEL discriminator conditions; its execution plan **does not necessarily match** a simplified `SELECT p.sku` query.

### Why Is "Valid Query Misses Just-Saved Data" Not SQL++ Injection?

After saving a document via KV/Repository, the Query/Index Service may take time to reflect the new write:

```java
productRepository.save(product);
productRepository.findById(productId);     // Usually reads via KV.
productRepository.findActiveUnderPrice(
    "keyboard", 1600000L
);                                          // Query/index.
```

Under `NOT_BOUNDED` scan consistency, SQL++ may not yet see the latest write. `REQUEST_PLUS` forces the index to catch up to changes made prior to the query, at the cost of higher latency. **Binding only protects how values are passed; it does not alter scan consistency.**

### CAS, TTL, Transactions, and Reactive APIs

| Concern | Primary Mechanism | Solved Automatically by Binding? |
| --- | --- | --- |
| Values not parsed as syntax | Query parameters | **Yes, within value placeholders** |
| Read/write and tenant permissions | Authentication, authorization, RBAC, tenant predicates | **No** |
| Attribute search performance | Secondary indexes, Query Service plans | **No** |
| Reading fresh data via indexes | `NOT_BOUNDED`/`REQUEST_PLUS` per requirements | **No** |
| Preventing stale-read overwrites | CAS and `@Version` | **No** |
| Document expiration lifetime | TTL/expiry | **No** |
| Atomic multi-operation groups | Couchbase transactions | **No** |
| Async/non-blocking processing | Reactive Repository/SDK | **Does not alter binding semantics** |

`ReactiveCouchbaseRepository` can also use `@Query` with `$name`/`@Param`:

```java
import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.repository.query.Param;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $category AND active = true")
    Flux<Product> findActiveInCategory(
        @Param("category") String category
    );
}
```

`Flux<Product>` changes the result consumption model, yet **neither turns SpEL into parameter binding nor removes the need for authorization/indexes**. In WebFlux pipelines, avoid careless `block()` calls; pass validated predicates into appropriate reactive APIs.

## 16. Diagnostic Table for Input and Query Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Names with quotes break the query | Concatenated `"WHERE name = '" + input + "'"` | Write `name = $name` and bind the value |
| `@Query` has `'$1'` and fails to receive value | Placeholder is inside quotes | Use `$1` without wrapping in a literal |
| `$category` has no value | Missing or misspelled `@Param("category")` | Match placeholder name and annotation verbatim |
| `$2` receives the wrong price | Java argument order doesn't match placeholders | Check positional mapping or switch to `@Param` |
| SDK query runs yet errors on `#{#n1ql.filter}` | SDK does not evaluate Spring Data SpEL | Use pure SQL++ in SDK calls |
| `#{[0]}` injects fields yet creates risk | Unvalidated argument interpolated into query text | Pick identifiers only from trusted enums/constants |
| `WHERE $fieldName = $value` does not filter by field | Placeholders represent **values**, not field names | Use controlled fields/paths |
| `ORDER BY price $direction` fails to run | `$direction` cannot substitute `ASC/DESC` keywords | Pick direction from an enum |
| `LIKE $pattern` returns too many rows | `%` or `_` still act as wildcards | Define pattern API contract; escape or reject wildcards |
| `IN $categories` returns nothing | Empty list or wrong array type | Define empty-list contract; bind typed array |
| Null input fails to find missing fields | Confusing Java null with SQL++ `MISSING` | Use `IS NULL`/`IS MISSING`/`IS VALUED` as intended |
| Price comparisons behave strangely | Numeric price passed as a string | Use `long`/`Long` and validate ranges |
| Query returns another tenant's documents despite binding | Missing trusted tenant predicate | Use security context + tenant condition on all access paths |
| Query has tenant filter yet leaks other documents | `OR` is not parenthesized | Ensure every branch remains bound by the tenant condition |
| Query is accurate yet slow | Missing index, broad `LIKE`, large arrays, deep offset | `EXPLAIN`, cap inputs/results, design indexes |
| Query misses document right after save | Query index updates asynchronously | KV read when ID is known, or suitable consistency |
| `SELECT *` fails to map entity | Missing metadata projection expected by Spring Data | Use `#n1ql.selectEntity` for full entities |
| Workbench sees document, Repository does not | Mismatched discriminator/type filter or keyspace | Check mapping, `#n1ql.filter`, scope/collection |
| DML modifies/deletes too many documents | Missing `WHERE`, missing tenant/type, overly broad filter | Preview IDs, check permissions, and audit |
| Logs contain user names, emails, or tokens | Unfiltered query/parameter logging enabled | Mask sensitive data; restrict log retention and access |

### Distinguishing Three Incident Categories

Do not label every unexpected result as SQL++ injection. Identify the error category to fix it properly:

1. **Injection/syntax:** untrusted data is concatenated/interpolated into SQL++ text, capable of altering query structure. **Fix:** value binding and structural allowlists.
2. **Logic/authorization:** query is valid and uses binding, yet lacks tenant/role checks or misuses `AND/OR` parentheses. **Fix:** authorization design and data-invariant tests.
3. **Performance/consistency:** query enforces permissions properly, yet scans too broadly, lacks suitable indexes, or reads stale index state. **Fix:** input limits, `EXPLAIN`, indexes, and appropriate scan consistency.

In practice, all three can occur together. For example, a bound `LIKE` filter receiving `"%"` while missing a tenant filter is not placeholder syntax injection, yet it produces overly broad, unauthorized output.

## 17. Defensive Testing Strategy

A test checking only that the query string contains `$category` **is insufficient** to prove system safety. Combine unit tests for validation/allowlists with integration tests against a Couchbase test collection.

### Test Cases to Cover

| Scenario | Input | Expectation |
| --- | --- | --- |
| Normal string | `"keyboard"` | Returns only the tenant's matching products |
| String with quotes | `"Keyboard 'Pro'"` | Does not alter query structure; compares as literal |
| String with SQL++ syntax | `"keyboard OR ..."` | Treated purely as a string value, never as a predicate |
| Empty category | `""` | Rejected or skipped per contract, never dropping tenant |
| Negative price | `-1` | Rejected by validation |
| Non-numeric price string | `"abc"` | Rejected by HTTP parser/validation |
| Empty list | `[]` | Follows published contract; never queries across all tenants |
| Oversized list | Thousands of categories | Bounded or batched |
| Wildcard input | `"%"`, `"_"` | Does not unexpectedly widen a "literal" search |
| Disallowed field | `"privateNote"` | Never reaches dynamic `ORDER BY`/`WHERE` |
| Unknown sort direction | `"RANDOMSQL"` | Rejected by validation |
| Another tenant's document | KB-404 with `shop-a` caller | Never returned |
| Query with `OR` | Two condition branches | Every branch remains subject to tenant/type filter |
| Different document type | Promotion having `category` field | Never accidentally mapped into `Product` |
| Query right after save | New product | Behavior matches configured scan consistency |

### Unit Testing the Allowlist

```java
// JUnit 5; this snippet illustrates a pure Java unit test.
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ProductFieldNamesTest {
    @Test
    void shouldMapAllowedColumnToFixedSqlppPath() {
        assertEquals(
            "p.category",
            ProductFieldNames.sqlppPath(SearchField.CATEGORY)
        );
        assertEquals(
            "p.sku",
            ProductFieldNames.sqlppPath(SearchField.SKU)
        );
    }
}
```

For APIs accepting raw sort columns over HTTP, include an explicit parse step into an enum; invalid input must raise a validation error. **Have no fallback branch that "just uses the input string as the field name"**.

### Integration Testing With Couchbase

On an isolated test collection:

1. Save `Product` records via Spring Data Repository so compatible discriminators exist.
2. Create two documents belonging to two different tenants in the same category.
3. Call `@Query` with a category containing quotes and special characters; verify query structure stays intact without escaping errors.
4. Test `LIKE` with inputs containing `%`/`_` according to your literal vs. pattern contract.
5. Test `IN` with empty arrays, single-element arrays, multi-element arrays, and size limits.
6. Test sorting with every valid enum value and an invalid raw input.
7. Construct an `OR` case verifying all branches remain bound by `tenantId`.
8. Run `EXPLAIN` and verify indexes for common filter combinations.
9. When using `UPDATE/DELETE`, build a small dataset, inspect ID lists before/after mutation, and verify other tenants remain untouched.
10. If reactive, run the same scenarios on Reactive Repositories without blocking request threads.

This is a **test plan**, not tests executed during the writing of this article. Never use production documents containing real customer data to test injection scenarios or faulty DML conditions.

### Do Not Turn Security Into a Regex-Only Problem

An alphanumeric regex can validate a SKU code, yet **it is not an injection defense that replaces parameter binding**. Many valid user or product names contain apostrophes, hyphens, dots, and Unicode characters. If code is only safe because it "bans all quotes" and later relaxes input rules, the underlying string-concatenation vulnerability remains.

**Right approach:** binding for all values, validation for domain rules, allowlists for identifiers/structure, and authorization for access control.

## 18. Practice Exercises With Answers

Exercises use **the four product documents** from Section 1. For Repositories using `#{#n1ql.filter}`, assume data was saved through Spring Data converters with matching mappings and appropriate indexes exist. Results below are deduced from the sample data, not executed against a live cluster.

### Exercise 1 — Fix a Query Concatenating Values

Anti-pattern:

```java
String sql = "SELECT p.sku FROM `catalog`.`commerce`.`products` AS p "
           + "WHERE p.category = '" + userCategory + "'";
```

**Requirement:** Convert into a query usable with the Java SDK.

**Answer:**

```java
String sql = """
    SELECT p.sku
    FROM `catalog`.`commerce`.`products` AS p
    WHERE p.category = $category
    """;

JsonObject params = JsonObject.create()
    .put("category", userCategory);

QueryResult result = cluster.query(
    sql, queryOptions().parameters(params)
);
```

`userCategory` is sent separately; quotes in input can no longer break the SQL++ literal.

### Exercise 2 — Convert Positional Parameters to Named Parameters

Original:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price <= $2")
List<Product> searchByPosition(String category, long maximum);
```

**Answer:**

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice")
List<Product> searchByName(
    @Param("category") String category,
    @Param("maxPrice") long maximum
);
```

Calling `searchByName("keyboard", 1600000L)` returns KB-101 and KB-404 when no tenant filter is present. Both versions avoid concatenating data into SQL++, yet **still do not satisfy authorization requirements**.

### Exercise 3 — Fix a Missing Tenant Condition

**Prompt:** An API already binds category and price, yet must return only products belonging to the signed-in tenant.

**Answer:**

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND tenantId = $tenantId "
     + "AND category = $category "
     + "AND price <= $maxPrice "
     + "AND active = true")
List<Product> findAuthorizedInBudget(
    @Param("tenantId") String trustedTenantId,
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

If the caller belongs to `shop-a` and searches for keyboards up to 1.6 million, only KB-101 matches. `trustedTenantId` **must be obtained from the security context**; passing a client-selected tenant even with binding remains an authorization flaw.

### Exercise 4 — Design Dynamic Sorting

**Requirement:** An API allows only `sortBy = sku` or `sortBy = price`, ascending or descending. Should you write `ORDER BY $sortBy $direction`?

**Answer:** No. `$sortBy`/`$direction` are **values**, not field names or keywords. Parse the request into `SortColumn`/`SortDirection` enums, then map to constant `p.sku`/`p.price` and `ASC`/`DESC`, or use a supported Sort API. Filter conditions `category = $category` and `price <= $maxPrice` continue using normal parameter binding.

### Exercise 5 — Category Array and Empty-List Edge Case

**Requirement:** Find active products in either of two categories without manually concatenating `IN ('...')`.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true AND category IN $categories")
List<Product> findInList(
    @Param("categories") List<String> categories
);
```

**Answer:** Calling `findInList(List.of("keyboard", "mouse"))` returns KB-101, KB-202, and KB-404. If a caller passes an empty list, clarify the contract (empty result, omit filter, or error); never automatically drop tenant constraints in real APIs.

### Exercise 6 — `LIKE` and the `%` Character

**Scenario:** One user enters SKU prefix `KB-` and the UI searches all SKUs starting with that prefix; another enters `100%` intending to match a literal percent sign.

**Answer:** For prefix `KB-`, the service constructs `"KB-%"` from validated input and **binds** it to `sku LIKE $pattern`. For literal `100%`, escape `%` per SQL++ specification or pick another search predicate. Binding does not strip wildcards of their wildcard semantics; that is a **pattern-semantics** issue rather than direct injection.

### Exercise 7 — Distinguish SpEL From Placeholders

Given:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND #{[0]} = $2")
List<Product> byField(String fieldName, String expected);
```

**Question:** Which part can inject syntax from an argument?

**Answer:** `#{[0]}` inserts SQL++ text from the first Java argument; it requires a field allowlist. `$2` binds the **value** of the second argument. Replacing `#{[0]}` with `$1` does not turn it into a field name—it merely compares two values.

### Exercise 8 — Spot an `OR` Bug

**Prompt:**

```sql
WHERE p.tenantId = $tenantId
  AND p.category = $category
   OR p.price <= $maxPrice;
```

**Fixed answer when both business conditions are alternatives:**

```sql
WHERE p.tenantId = $tenantId
  AND (p.category = $category OR p.price <= $maxPrice);
```

Keep the tenant filter outside the parentheses so every branch preserves access isolation. If the real requirement is products matching category **and** price at most max, use `AND` between both predicates; parentheses cannot substitute for business analysis.

### Exercise 9 — Choose How to Handle Optional Filters

**Requirement:** A form has optional `category`, `maxPrice`, and `active`. The service layer must support either a few combinations or dozens of combinations.

**Answer:** With only a few combinations, choose dedicated static Repository/`@Query` methods. With many combinations, build predicates from **application-controlled constant SQL++ fragments** or an appropriate `CouchbaseTemplate` API; field names/operators come from allowlisted constants, while values remain bound. Tenant predicates must always be present regardless of which optional filters are omitted.

### Exercise 10 — Spot the Flaw in a DML Statement

**Prompt:**

```sql
-- DO NOT run directly.
DELETE FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = $category;
```

**Answer:** Binding `$category` prevents value injection, yet this DML statement can still delete **every document in that category across all tenants**. Add type filter / authorized tenant checks, preview candidate IDs, verify authorization, and design auditing. If deleting a single ID, consider KV `deleteById`/`remove` with permission checks and CAS where appropriate.

### Exercise 11 — Fix the "It Uses Binding So It's Safe" Testing Fallacy

**Scenario:** A unit test checks that the annotation string contains `$category`; the team concludes the endpoint is secure.

**Answer:** Add integration tests with documents across two tenants, inputs with quotes and wildcards, empty/large lists, invalid sort fields, `OR` filters, tenant permissions from security context, and query plans. A valid placeholder only proves **part of the syntactic boundary**—not authorization, input validation, indexing, or consistency.

### Exercise 12 — Draft a Review Checklist for a New Repository Method

**Requirement:** A teammate adds `findByCategoryAndStatus` and lets the client pass `category`, `active`, and `sortBy`.

**Reference Answer:**

1. `@Query` is imported from Spring Data Couchbase, not JPA.
2. `category` and `active` use typed `$name + @Param`.
3. `sortBy` is parsed into an enum and restricted to sortable public fields.
4. `#n1ql.selectEntity`/`#n1ql.filter` match full-entity requirements.
5. `tenantId` comes from security context, never arbitrary client choice.
6. `LIMIT`/`ORDER BY` are bounded and backed by indexes to avoid broad scans.
7. Test names with quotes, wildcards, invalid fields, cross-tenant data, and empty results.
8. Never dump sensitive parameters to logs or return entities carrying unnecessary internal metadata.

## 19. Self-Check Questions

1. **Why shouldn't you concatenate input into a SQL++ string?** Because input can be parsed as syntax, causing escaping errors or injection.
2. **Which parameter is `$1` in `@Query`?** The first Java argument; positional placeholders start at 1.
3. **Where does `$category` get its name?** From the name bound by Spring Data, so use explicit `@Param("category")`.
4. **Should you write `category = '$category'` so the query receives a string?** No; that puts the placeholder inside a literal and breaks binding.
5. **Is `#{#n1ql.filter}` the same as `$category`?** No; it is SpEL generating the type condition, whereas `$category` is a value placeholder.
6. **How does `#{[0]}` differ from `$1`?** SpEL accesses the first Java argument and can insert query text; `$1` binds the value of the first argument.
7. **Can `$field` substitute a JSON path name?** No. Placeholders are not identifier macros.
8. **Can `DESC` be bound into `ORDER BY $direction`?** Not as a keyword substitution; pick direction from an enum/allowlist or use a supported `Sort` API.
9. **Does binding `"%"` into `LIKE` strip `%` of its wildcard meaning?** No. Distinguish search patterns from literal searches.
10. **Does `category IN []` skip the filter automatically?** No; an empty list matches no elements.
11. **Does Java null equal a JSON `MISSING` field?** No; use `IS NULL`/`IS MISSING` according to intent.
12. **Why can a properly bound query still expose another tenant's data?** Because binding does not add or verify authorization predicates.
13. **Is concatenating constant SQL++ fragments allowed?** Yes, when fragments are **application-controlled** structure and all variable values remain bound.
14. **Does binding automatically create secondary indexes?** No; design indexes and inspect `EXPLAIN`.
15. **Does `REQUEST_PLUS` prevent SQL++ injection?** No; it governs index freshness, not value syntax.
16. **Do `@Version`/CAS replace binding?** No; CAS guards concurrent updates, whereas binding guards value syntax boundaries.
17. **Are DML queries with binding automatically safe for any user?** No; scope predicates, authorization, and write controls are still required.
18. **Should you log all query parameters while debugging?** Not if they hold sensitive data; apply masking, access controls, and retention policies.

## 20. Pre-Release Security Review Workflow

For a new Couchbase access point accepting API input, apply this review sequence:

```mermaid
flowchart TD
    A["Input from HTTP/message/import"] --> B["Parse types and validate bounds"]
    B --> C{"Value or syntax?"}
    C -->|Value| D["Bind $1 / $name"]
    C -->|Identifier, Sort, keyspace| E["Enum / allowlist + permissions"]
    D --> F["Apply mandatory type/tenant filters"]
    E --> F
    F --> G["Fixed SQL++ or trusted fragments"]
    G --> H["Functional + security tests"]
    H --> I["EXPLAIN, indexes, consistency"]
    I --> J["Release and monitor resource limits"]
```

This is a **multi-layered** control flow, not a sequence Spring Data performs automatically. Specifically:

- An input already parsed as `String` can still contain special characters; **still bind it**.
- A valid `enum` for sorting does not prove a user may view every field; **still check permissions**.
- A query containing `#n1ql.filter` can still omit tenant filters; **still isolate data**.
- A syntactically safe query can still use poor indexes or return millions of rows; **still enforce resource limits**.

## Official References

- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, positional/named parameter binding, SpEL, and Repository query mapping.
- [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): bucket/scope/collection mapping for entities.
- [Spring Data Couchbase — Template Query Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template-query-operations.html): querying and predicates via Template.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): `Cluster.query`, query parameters, `JsonObject`/`JsonArray`, and query options.
- [Couchbase SQL++ — Parameters and Queries](https://docs.couchbase.com/server/current/n1ql/n1ql-rest-api/index.html): passing query parameters when calling the Query Service.
- [Couchbase SQL++ — SELECT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/selectintro.html): `WHERE`, `ORDER BY`, `LIMIT` predicates and result shapes.
- [Couchbase SQL++ — Collection Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/collectionops.html): `ANY` and JSON array conditions.
- [Couchbase SQL++ — Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing.html): Query Service indexes and plan analysis.
- [Couchbase Server — Query Service](https://docs.couchbase.com/server/current/learn/services-and-indexes/services/query-service.html): query execution context, indexes, and the Query Service.

**Remember:** **Keep SQL++ in application-controlled structure; pass input data using `$1` or `$name`**. In Spring Data Couchbase, use explicit `@Param` and keep it distinct from SpEL `#{...}`. Field names, `ORDER BY`, and keyspaces are not value placeholders—choose them only from authorized allowlists/metadata. Binding prevents input from becoming syntax, yet **does not replace validation, authorization, indexes, CAS/TTL, transactions, or scan consistency**. A safe search or update API must satisfy both syntactic boundaries and data/operational constraints.
