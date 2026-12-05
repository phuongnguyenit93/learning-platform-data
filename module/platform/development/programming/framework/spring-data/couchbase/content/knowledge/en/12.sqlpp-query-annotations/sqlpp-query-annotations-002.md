# SELECT, FROM, WHERE, and JSON Field Access in Couchbase SQL++

> **Goal:** Understand the three foundational clauses of SQL++ (`SELECT`, `FROM`, `WHERE`); access JSON objects, arrays, and document metadata; and apply the right syntax whether writing queries directly or through Spring Data Couchbase `@Query`.

In the **SPRING_DATA_COUCHBASE** module, Spring Data maps Java objects to JSON documents in Couchbase. Retrieving a document when its ID is known typically uses the Key/Value API. When you need to find documents by attributes or fetch only specific fields, you use **SQL++** via the Query Service. This language was formerly named **N1QL**, so Spring Data APIs and expressions sometimes still contain `n1ql`.

| Clause | Question | Function |
| --- | --- | --- |
| `SELECT` | What data should be returned? | Chooses fields, expressions, and the shape of each result row |
| `FROM` | Where should documents be read from? | Selects bucket, scope, collection, and declares aliases |
| `WHERE` | Which documents qualify? | Filters by JSON fields and logical expressions |

## 1. Sample Data: Products in a Collection

Suppose the system has bucket `catalog`, scope `commerce`, and collection `products`. Three documents are stored with their own IDs:

**Document ID: `product::KB-100`**

```json
{
  "sku": "KB-100",
  "name": "TKL Mechanical Keyboard",
  "category": "keyboard",
  "price": 1450000,
  "active": true,
  "specs": {
    "layout": "TKL",
    "connection": "wired"
  },
  "tags": ["mechanical", "office"],
  "variants": [
    { "color": "black", "stock": 12 },
    { "color": "white", "stock": 4 }
  ],
  "discount": null
}
```

**Document ID: `product::KB-200`**

```json
{
  "sku": "KB-200",
  "name": "Wireless Keyboard",
  "category": "keyboard",
  "price": 1890000,
  "active": true,
  "specs": {
    "layout": "75%",
    "connection": "wireless"
  },
  "tags": ["wireless", "office"],
  "variants": [
    { "color": "gray", "stock": 7 }
  ]
}
```

**Document ID: `product::MS-100`**

```json
{
  "sku": "MS-100",
  "name": "Office Mouse",
  "category": "mouse",
  "price": 390000,
  "active": false,
  "specs": { "connection": "wireless" },
  "tags": ["wireless"]
}
```

Documents can contain nested **objects** (`specs`), **arrays** (`tags`, `variants`), and heterogeneous fields. For example, `discount` has the value `null` in KB-100 but is completely absent from the other two documents. SQL++ must handle all of these cases.

## 2. `SELECT`: Choosing the Returned Data

`SELECT` determines which fields or expressions appear in each result row. Example of selecting only SKU, name, and price:

```sql
SELECT p.sku, p.name, p.price
FROM `catalog`.`commerce`.`products` AS p;
```

For KB-100, a result row looks like:

```json
{
  "sku": "KB-100",
  "name": "TKL Mechanical Keyboard",
  "price": 1450000
}
```

`p` is the document alias. `p.price` is the value of the `price` property in that document. To rename fields in the result, use `AS`:

```sql
SELECT p.sku AS productCode, p.price AS salePrice
FROM `catalog`.`commerce`.`products` AS p;
```

A projected row has the structure `{"productCode":"KB-100","salePrice":1450000}`. Aliases after `AS` do not alter the field names in the stored documents.

### Distinguishing `SELECT *`, `SELECT p.*`, and `SELECT RAW`

```sql
-- Returns the keyspaces under keys matching their aliases.
SELECT *
FROM `catalog`.`commerce`.`products` AS p
WHERE p.sku = "KB-100";
```

With a single source `p`, a `SELECT *` result typically has a nested shape `{"p": {"sku": "KB-100", ...}}`. Conversely:

```sql
SELECT p.*
FROM `catalog`.`commerce`.`products` AS p
WHERE p.sku = "KB-100";
```

`SELECT p.*` flattens the fields of document `p` into the top-level result object. If you only want to receive **values** rather than an object containing field names, use `SELECT RAW` (also known as `SELECT VALUE`):

```sql
SELECT RAW p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
ORDER BY p.sku;
```

With the sample data, the result set consists of two string values:

```json
["KB-100", "KB-200"]
```

This difference matters when mapping results back to Java. `SELECT p.*` or `SELECT *` does not automatically provide all the metadata Spring Data needs to construct an entity; in Repositories returning entities, consider the `#{#n1ql.selectEntity}` pattern.

### Reading the Document ID with `META`

The Couchbase ID does not have to be a field inside the JSON body. To include the ID in a SQL++ result row:

```sql
SELECT META(p).id AS documentId,
       p.sku, p.name
FROM `catalog`.`commerce`.`products` AS p
WHERE p.sku = "KB-100";
```

Corresponding result:

```json
{
  "documentId": "product::KB-100",
  "sku": "KB-100",
  "name": "TKL Mechanical Keyboard"
}
```

`META(p).id` accesses metadata managed by Couchbase, unlike `p.id` which is a JSON field if the document actually has one. In Spring Data, the property annotated with `@Id` is normally mapped from the document ID.

## 3. `FROM`: Data Source, Path, and Alias

In the example, the full source takes the form:

```sql
FROM `catalog`.`commerce`.`products` AS p
```

| Component | Value | Role |
| --- | --- | --- |
| Bucket | `catalog` | Bucket-level Couchbase storage unit |
| Scope | `commerce` | Namespace grouping collections |
| Collection | `products` | Set of documents for the Query Service to read |
| Alias | `p` | Name used in `SELECT` and `WHERE` expressions |

The **backticks** surrounding `catalog`, `commerce`, and `products` are SQL++ **identifier** quotes; the double quotes in `"keyboard"` represent a **string literal**. The path must match the application's configuration. Shortened names are only resolved within an appropriate query context; use the full three-level path when you need to avoid ambiguity.

Aliases make queries easier to read and become necessary when multiple data sources are involved. If you change `AS p` to `AS product`, the expressions `p.sku` and `p.category` must consistently change to `product.sku` and `product.category`.

## 4. `WHERE`: Document Filter Conditions

`WHERE` only keeps rows whose expression evaluates to **TRUE**. Results of `FALSE`, `NULL`, or `MISSING` are not retained.

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

The result includes KB-100 and KB-200. Adding a price condition:

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price < 1800000;
```

Only KB-100 satisfies both conditions.

| Syntax | Example | Meaning |
| --- | --- | --- |
| `=`, `!=` | `p.category = "keyboard"` | Equal / not equal |
| `<`, `<=`, `>`, `>=` | `p.price >= 1000000` | Ordered comparisons |
| `BETWEEN ... AND ...` | `p.price BETWEEN 1000000 AND 2000000` | Within range, inclusive of both endpoints |
| `IN` | `p.category IN ["keyboard", "mouse"]` | Contained in value set |
| `LIKE` | `p.name LIKE "Keyboard%"` | String pattern, `%` matches any sequence of characters |
| `AND`, `OR`, `NOT` | `p.active = true AND p.price < 2000000` | Combine and negate conditions |

### Maintaining Proper Logical Precedence

`AND` has higher precedence than `OR`. For example, `A AND B OR C` is interpreted as `(A AND B) OR C`. To retrieve **active** products belonging to either of two categories, use parentheses:

```sql
WHERE p.active = true
  AND (p.category = "keyboard" OR p.category = "mouse")
```

This is a clearer pattern when adding conditions to business queries.

### Sorting and Limiting Results

`ORDER BY` and `LIMIT` typically follow `WHERE`:

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
ORDER BY p.price DESC, p.sku ASC
LIMIT 10;
```

Without `ORDER BY`, do not assume a stable return order. For pagination, sort deterministically and include a tie-breaker field when multiple records share the same price, such as `META(p).id`.

## 5. Accessing JSON Objects and Nested Fields

SQL++ can traverse into objects using **dot notation**. For example, when a document has a `specs` object containing `layout` and `connection` properties:

```sql
SELECT p.sku,
       p.specs.layout AS keyboardLayout,
       p.specs.connection AS connection
FROM `catalog`.`commerce`.`products` AS p
WHERE p.specs.layout = "TKL";
```

`p.specs.layout` means get `specs` from document `p`, then get `layout`. With the sample data, the result contains only KB-100. If `specs` or `layout` **does not exist**, the path evaluates to `MISSING`; the equality check against `"TKL"` is then not TRUE, so the document is not selected.

### Field Names Containing Special Characters

For documents with JSON field names like `width-mm` or `screen.size`, you must distinguish **a single field name** from **a multi-level path**. For example:

```json
{
  "dimensions": {
    "width-mm": 360
  },
  "screen.size": 24
}
```

SQL++ uses backticks to enclose special names:

```sql
SELECT p.dimensions.`width-mm` AS widthMm,
       p.`screen.size` AS screenSize
FROM `catalog`.`commerce`.`products` AS p;
```

The path with the quoted field name in the SQL++ block above refers to a single field literally named `screen.size`. Writing `p.screen.size` instead means accessing object `screen` and then field `size`. The sample documents earlier do not yet contain these fields, so running the exact example above will return them as `MISSING`.

### Accessing Array Elements by Index

`variants` is an array of objects; SQL++ uses **0-based** indexing:

```sql
SELECT p.sku,
       p.variants[0].color AS firstColor,
       p.variants[0].stock AS firstStock
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

For KB-100, element `p.variants[0]` has `color = "black"` and `stock = 12`. Element `p.variants[1]` has `color = "white"`. If the array lacks an element at the requested index, the path expression evaluates to `MISSING`.

**Reading by position** is different from **checking all elements**. If you need to find any white variant, do not check only `variants[0]`.

## 6. Filtering JSON Arrays with `ANY` and Expanding with `UNNEST`

Suppose we want to find all products that have the tag `wireless` in the `tags` array. Do not write `p.tags = "wireless"` because one side is an **array** and the other is a **string**.

```sql
SELECT p.sku, p.tags
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY tag IN p.tags
      SATISFIES tag = "wireless"
      END;
```

SQL++ iterates over the values of `p.tags`, binding each in turn to the variable `tag`. `ANY ... SATISFIES ... END` is true if **at least one element** satisfies the condition. In the sample data, KB-200 and MS-100 are selected.

Arrays can also contain **objects**. For example, finding products that have at least one white variant in stock:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY v IN p.variants
      SATISFIES v.color = "white" AND v.stock > 0
      END;
```

KB-100 satisfies the condition. Here, both `v.color` and `v.stock` checks apply to **the same object** in the array. If you want to return each variant as a separate row, use `UNNEST`:

```sql
SELECT p.sku, v.color, v.stock
FROM `catalog`.`commerce`.`products` AS p
UNNEST p.variants AS v
WHERE v.stock > 0;
```

`UNNEST` can produce **multiple rows for the same document**. Choose `ANY` when filtering documents by an existence condition; choose `UNNEST` when you need to process or list individual array elements.

## 7. `NULL` and `MISSING`: Two Different States

A document with the field `discount: null` differs from a document without a `discount` field. SQL++ distinguishes:

- **`NULL`:** the field exists and holds the JSON value `null`, as in KB-100.
- **`MISSING`:** the field is absent, as in KB-200 and MS-100.

| Expression | KB-100 with `discount: null` | KB-200 missing `discount` |
| --- | --- | --- |
| `p.discount IS NULL` | TRUE | FALSE |
| `p.discount IS MISSING` | FALSE | TRUE |
| `p.discount IS NOT MISSING` | TRUE | FALSE |
| `p.discount IS VALUED` | FALSE | FALSE |

If the requirement is "documents **that have the discount field**, even if its value is `null`":

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS NOT MISSING;
```

If the requirement is "documents with an **actual discount value** that is neither `NULL` nor `MISSING`":

```sql
SELECT p.sku, p.discount
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS VALUED;
```

Do not use `p.discount = null` or `p.discount != null` to check for missing fields. Instead, choose `IS NULL`, `IS NOT NULL`, `IS MISSING`, `IS NOT MISSING`, or `IS VALUED` predicates according to the business logic. Because `WHERE` only retains TRUE results, expressions that return NULL/MISSING can cause records to be silently skipped.

## 8. From Pure SQL++ to `@Query` in Spring Data Couchbase

Spring Data Couchbase supports **derived queries** (generating queries from method names) and custom queries declared with `@Query`. SQL++ conditions in `WHERE` still use JSON paths such as `category`, `price`, and `specs.connection`.

Suppose the application is configured to connect to bucket `catalog` and the entity maps to scope `commerce`, collection `products`:

```java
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
    private Long price;
    private Specs specs;

    public Product() {}

    // In a real application, add the necessary constructors and getters/setters.
    public static class Specs {
        private String layout;
        private String connection;
        public Specs() {}
    }
}
```

A Repository can declare:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends CouchbaseRepository<Product, String> {

    // Derived query: conditions are generated from the method name.
    List<Product> findByCategory(String category);

    // String-based query: write the SQL++ conditions explicitly.
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $category "
         + "AND price <= $maxPrice "
         + "AND specs.connection = $connection")
    List<Product> findByCriteria(
        @Param("category") String category,
        @Param("maxPrice") long maxPrice,
        @Param("connection") String connection
    );
}
```

When calling `findByCriteria("keyboard", 2000000, "wireless")`, the parameters are bound to `$category`, `$maxPrice`, and `$connection`. Do not concatenate user input directly into SQL++ strings; parameterization properly handles special characters and reduces injection risks.

### Three Syntactic Layers to Distinguish

| Syntax | Processed By | Effect |
| --- | --- | --- |
| `@Query("...")` | Spring Data Couchbase | Associates the SQL++ query with the Repository method |
| `#{#n1ql.selectEntity}` | Spring Data SpEL expression | Generates `SELECT/FROM` along with the projection needed for entity mapping |
| `#{#n1ql.filter}` | Spring Data SpEL expression | Adds the document type discriminator condition managed by Spring Data |
| `$category` or `$1` | SQL++ parameter mechanism passed by Spring Data | Substitutes input values, not field names or syntax |
| `specs.connection` | Couchbase SQL++ | Accesses a nested JSON field |

The `n1ql` name in `#{#n1ql...}` is a **historical API name**, not a language different from current SQL++. `#{...}` expressions are only processed by Spring Data; do not paste them directly into Couchbase Query Workbench.

### Why Must the Projection Match the Return Type?

If you run the following statement in Query Workbench, you can get all three fields needed for display:

```sql
SELECT p.sku, p.name, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

However, that projection **does not contain all the fields and metadata** needed for Spring Data to build a `Product` entity with ID/CAS. For `List<Product>`, use `#{#n1ql.selectEntity}`; if you only need those three fields, design a corresponding DTO/projection and return type. A query running successfully in SQL++ does not guarantee valid Java mapping.

**Note on sample data:** the three illustrative documents at the start of this lesson do not yet have Spring Data's type discriminator field. If you insert them manually via Query Workbench, `#{#n1ql.filter}` may exclude them because they lack a discriminator (typically stored in `_class`). In real Repository examples, use documents written by the same Spring Data mapping mechanism, or ensure an appropriate discriminator structure.

### Positional Parameters

In addition to named parameters, Spring Data can use positional ones:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price <= $2")
List<Product> findByCategoryAndMaxPrice(String category, long maxPrice);
```

`$1` is the first parameter value, and `$2` is the second. Be consistent between positional and named parameters within a single query. **Bucket, collection, or field names are not values to be substituted with `$1`**; when building dynamic syntax parts, you need an allowlist mechanism for identifiers.

## 9. Indexes, Performance, and Result Freshness

SQL++ runs via the **Query Service**, so `WHERE` typically needs a **secondary index** to filter efficiently. For example, with category and price conditions:

```sql
CREATE INDEX idx_products_category_price
ON `catalog`.`commerce`.`products`(category, price);
```

After creating an appropriate index, you can inspect the execution plan:

```sql
EXPLAIN
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price < 1800000;
```

This is only an illustrative index design. In deployment, consider the filtered JSON paths, field ordering, value distribution, `ORDER BY`, and data traffic. Array queries with `ANY` can benefit from a dedicated **array index**. For `@Query` with `#{#n1ql.filter}`, also consider the type discriminator field when optimizing.

After a write via the Key/Value API, Query Service indexes may not update immediately. Under scan consistency mode `NOT_BOUNDED`, a `WHERE` query might temporarily miss the new document; `REQUEST_PLUS` can wait for the index to catch up, at the cost of increased latency. If the ID is already known and only one document is needed, the Key/Value read path is usually more appropriate.

In the broader Spring Data Couchbase architecture, **TTL** governs document expiration, **CAS** helps control concurrent updates, **transactions** define atomic operation boundaries, and **CouchbaseTemplate** and **reactive** Repositories are API choices. They do not change the meaning of `SELECT/FROM/WHERE`, but they influence how the data access layer is implemented for performance and consistency.

## 10. Common Errors and Self-Checks

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| Query cannot find collection | Wrong bucket/scope/collection or query context | Verify the `FROM` path and access permissions |
| `SELECT *` returns an object with key `p` | `*` selects the keyspace under its alias | Choose `p.*`, field projection, or `RAW` depending on result type |
| Cannot filter nested field | Field absent from document or wrong name/type | Inspect JSON structure; check for `MISSING` |
| `WHERE discount = null` behaves unexpectedly | `NULL` differs from `MISSING` | Use `IS NULL`, `IS MISSING`, `IS VALUED` predicates |
| `p.tags = "wireless"` returns no results | Comparing an array to a string | Use `ANY ... IN ... SATISFIES ... END` |
| `@Query` result misses ID/CAS or fails mapping | Projection unsuitable for full entity | Use `#n1ql.selectEntity` or define a projection |
| Workbench finds data but Repository does not | Different collection or discriminator used by `#n1ql.filter` | Check entity mapping and document type |
| Slow query, missing index | No index matching the conditions | Create a secondary index, inspect `EXPLAIN` |
| Document just written not visible to query | Index updates asynchronously | Consider `REQUEST_PLUS` or Key/Value read |

## 11. Practice Exercise

**Requirement:** List the code, name, and price of `keyboard` products with a `wireless` connection, priced at most 2 million, sorted in ascending order by price.

Determine on your own:

1. `FROM` must target the collection `catalog.commerce.products` and requires alias `p`.
2. `SELECT` projects only `sku`, `name`, and `price`.
3. `WHERE` combines three conditions with `AND`; access `specs.connection` with dot notation.
4. `ORDER BY` should specify the sort direction; for pagination, add a tie-breaker key.

Reference SQL++ query:

```sql
SELECT p.sku, p.name, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price <= 2000000
  AND p.specs.connection = "wireless"
ORDER BY p.price ASC;
```

With the sample data, only KB-200 satisfies the condition.

**Self-Check Questions:**

1. How does `SELECT RAW p.sku` differ from `SELECT *`? → `RAW` returns string values; `*` returns objects containing the document source.
2. How does `p.variants[0].color` differ from `ANY v IN p.variants ... END`? → The first reads strictly at index 0; the second inspects elements to find any matching value.
3. Why does `discount: null` differ from a document without `discount`? → The first is `NULL`, while the second is `MISSING`.
4. Why should `@Query` returning `Product` use `#n1ql.selectEntity`? → So Spring Data can select the data and metadata required for full entity mapping.
5. Why is writing a valid `WHERE` clause alone not necessarily enough for a good query? → You must also choose the right collection, projection, index, and consistency level.

## Official References

- [Couchbase SQL++ — SELECT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/selectintro.html): `SELECT` syntax and projection forms.
- [Couchbase SQL++ — FROM](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/from.html): selecting document sources and aliases.
- [Couchbase SQL++ — WHERE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/where.html): filter predicates.
- [Couchbase SQL++ — Collection Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/collectionops.html): `ANY` and array expressions.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, parameters, entity mapping, and consistency options.

**Remember:** `FROM` chooses the JSON document source, `WHERE` filters documents by conditions, and `SELECT` determines the result shape. When bringing queries into Spring Data Couchbase, combine them with entity mapping, parameterization, indexing, and consistency requirements so the data access layer works properly.
