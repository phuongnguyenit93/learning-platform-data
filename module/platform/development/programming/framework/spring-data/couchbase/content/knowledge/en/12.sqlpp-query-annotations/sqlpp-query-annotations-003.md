# Arrays, Nested Objects, and ANY or EVERY Expressions in Couchbase SQL++

> **Lesson Goal:** Properly access objects and arrays in JSON documents, understand how `ANY`, `EVERY`, and `ANY AND EVERY` evaluate conditions, write queries over multi-level object arrays, and use them in Spring Data Couchbase `@Query`.

In the **SPRING_DATA_COUCHBASE** module, Spring Data persists Java entities as JSON documents in Couchbase buckets/scopes/collections. Real-world data often has multi-level structures: technical attributes are objects, tag lists are string arrays, and product variants are arrays of objects. **SQL++** (formerly often called **N1QL**) lets you query these structures directly without splitting them across multiple relational tables.

One overarching rule: **JSON paths** read a value at a single location; **`ANY`** asks whether at least one element satisfies a condition; **`EVERY`** asks whether all elements satisfy a condition. Distinguishing these three ways of reading data determines the correctness of business filters.

## 1. Sample Data and Query Goals

Suppose the system has bucket `catalog`, scope `commerce`, and collection `products`. Each product is a JSON document. The four documents below illustrate common scenarios.

**Document ID: `product::KB-100`**

```json
{
  "sku": "KB-100",
  "category": "keyboard",
  "name": "TKL Mechanical Keyboard",
  "active": true,
  "specs": {
    "layout": "TKL",
    "connection": {
      "type": "wired",
      "ports": ["USB-C"]
    }
  },
  "tags": ["gaming", "rgb"],
  "variants": [
    {
      "color": "black",
      "stock": 12,
      "warehouses": [
        { "code": "HCM", "qty": 6 },
        { "code": "HAN", "qty": 6 }
      ]
    },
    {
      "color": "white",
      "stock": 0,
      "warehouses": [
        { "code": "HCM", "qty": 0 }
      ]
    }
  ]
}
```

**Document ID: `product::KB-200`**

```json
{
  "sku": "KB-200",
  "category": "keyboard",
  "name": "Office Keyboard",
  "active": true,
  "specs": {
    "layout": "75%",
    "connection": {
      "type": "wireless",
      "ports": []
    }
  },
  "tags": ["office", "wireless"],
  "variants": [
    {
      "color": "gray",
      "stock": 7,
      "warehouses": [
        { "code": "HCM", "qty": 5 },
        { "code": "HAN", "qty": 2 }
      ]
    },
    {
      "color": "white",
      "stock": 3,
      "warehouses": [
        { "code": "HCM", "qty": 3 }
      ]
    }
  ]
}
```

**Document ID: `product::MS-100`**

```json
{
  "sku": "MS-100",
  "category": "mouse",
  "name": "Office Mouse",
  "active": false,
  "specs": {
    "connection": { "type": "wireless" }
  },
  "tags": [],
  "variants": []
}
```

**Document ID: `product::HS-100`**

```json
{
  "sku": "HS-100",
  "category": "headset",
  "name": "Basic Headset",
  "active": true,
  "specs": {},
  "tags": ["audio"]
}
```

These documents pose different questions:

- **Nested objects:** does the product have `specs.connection.type = "wireless"`?
- **String arrays:** does the product have the tag `wireless` in `tags`?
- **Object arrays:** is there **at least one** white variant **in stock**?
- **Universal condition:** do **all** variants have `stock > 0`?
- **Multi-level arrays:** is there any variant stocked at warehouse `HCM` with `qty > 0`?
- **Heterogeneous data:** how does `variants: []` differ from **not having** the `variants` field at all?

The SQL++ statements below use the full path:

```sql
FROM `catalog`.`commerce`.`products` AS p
```

`catalog` is the bucket, `commerce` is the scope, `products` is the collection, and `p` is the document alias. Backticks around keyspace names are **identifier** quotes; double quotes `"white"` denote a **string value**. Indexes, query permissions, and real data must exist to run these examples on Couchbase.

## 2. Accessing Nested Objects with Dot Notation

For a `specs` object containing a `connection` object, paths use dots:

```sql
SELECT p.sku,
       p.specs.connection.type AS connectionType,
       p.specs.layout AS keyboardLayout
FROM `catalog`.`commerce`.`products` AS p
WHERE p.specs.connection.type = "wireless";
```

In the sample data, KB-200 and MS-100 have `connectionType = "wireless"`. KB-100 is `wired`; HS-100 lacks `specs.connection` and therefore does not match.

Each dot means **descending one more object level**. For example:

| Expression | Value in KB-100 | Meaning |
| --- | --- | --- |
| `p.sku` | `"KB-100"` | Root-level field |
| `p.specs` | An object | Entire technical specs object |
| `p.specs.layout` | `"TKL"` | A second-level property |
| `p.specs.connection.type` | `"wired"` | Property inside a third-level object |
| `p.specs.connection.ports` | `["USB-C"]` | An array nested inside a nested object |

### Special Property Names

If JSON has keys containing special characters such as `"screen.size"` or `"width-mm"`, you must quote **the entire property name** with backticks in SQL++:

```sql
SELECT p.`screen.size` AS screenSize,
       p.dimensions.`width-mm` AS widthMm
FROM `catalog`.`commerce`.`products` AS p;
```

The path using the quoted property name in the SQL++ block above (a single field containing a dot) differs from `p.screen.size` (a two-level path). These fields do not yet appear in the sample dataset; the snippet above illustrates the syntax for matching JSON such as `{"screen.size": 24, "dimensions": {"width-mm": 360}}`.

### Missing Field Is Not the Same as a `null` Field

In HS-100, `specs` is an empty object, so `p.specs.connection` evaluates to **MISSING**. In other JSON documents, `"connection": null` represents an existing **NULL** value. Distinguish them with predicates:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.specs.connection IS MISSING;
```

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.specs.connection IS VALUED;
```

`IS MISSING` checks for absence of the field; `IS VALUED` is true only when there is a value other than `NULL` and `MISSING`. In `WHERE`, only expressions evaluating to **TRUE** are selected; comparing a missing path will not keep the document.

## 3. JSON Arrays: Reading a Single Element and Understanding Limits

The syntax `array[index]` reads a single element by position, **0-indexed**:

```sql
SELECT p.sku,
       p.tags[0] AS firstTag,
       p.variants[0].color AS firstVariantColor,
       p.variants[0].warehouses[0].code AS firstWarehouseCode
FROM `catalog`.`commerce`.`products` AS p
WHERE p.sku = "KB-100";
```

Sample output:

```json
{
  "sku": "KB-100",
  "firstTag": "gaming",
  "firstVariantColor": "black",
  "firstWarehouseCode": "HCM"
}
```

The path `p.variants[0].warehouses[0].code` traverses **array → object → array → object**. If an array is empty, lacks an element, or lacks a property, the value can be `MISSING`. A `MISSING` value is typically omitted from the projected result object.

However, indexing `[0]` cannot express "**there exists any element** satisfying a condition". For example, KB-200 has its white variant in the second position; `p.variants[0].color = "white"` would miss KB-200. That is why array quantifier expressions are needed.

## 4. `ANY`: At Least One Element Satisfies the Condition

`ANY` is an expression that checks for the **existence** of an element satisfying a Boolean expression.

```sql
ANY variable IN arrayExpression
SATISFIES condition
END
```

Where:

- `variable` is a local variable meaningful only within the `ANY` condition.
- `arrayExpression` must evaluate to the array to inspect.
- `condition` is the predicate evaluated for each element.
- The expression returns TRUE if **at least one element** satisfies it.

### `ANY` with String Arrays

Find products with the `wireless` tag:

```sql
SELECT p.sku, p.tags
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY tag IN p.tags
      SATISFIES tag = "wireless"
      END;
```

Only KB-200 has the element `"wireless"` in `tags`. MS-100 has a wireless connection but `tags` is empty; those two fields carry different meanings. Writing `p.tags = "wireless"` compares an **array** to a **string**, which does not perform membership testing.

### `ANY` with Object Arrays

Find products that have a **white variant with positive stock**:

```sql
SELECT p.sku, p.name
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY v IN p.variants
      SATISFIES v.color = "white" AND v.stock > 0
      END;
```

The result contains only **KB-200**. KB-100 has a white variant, but `stock = 0`, so it does not match.

**An important logic trap:** writing two separate `ANY` clauses can violate the "same variant" requirement:

```sql
-- Wrong if the business rule requires that the white variant itself is in stock.
WHERE ANY v IN p.variants SATISFIES v.color = "white" END
  AND ANY w IN p.variants SATISFIES w.stock > 0 END
```

KB-100 has an out-of-stock white variant and an in-stock black variant, so **both separate `ANY` expressions are TRUE**. To ensure both conditions apply to **the same element**, place them together inside a single `SATISFIES` using the same variable `v`.

### Combining `ANY` with Non-Array Conditions

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
  AND p.category = "keyboard"
  AND ANY v IN p.variants
      SATISFIES v.stock >= 5
      END;
```

This query selects active keyboards that have **at least one variant** with 5 or more units in stock. With the sample data, both KB-100 and KB-200 match.

## 5. `EVERY`: All Elements Satisfy the Condition

While `ANY` expresses "there exists at least one", `EVERY` expresses "for **every** element". Syntax:

```sql
EVERY variable IN arrayExpression
SATISFIES condition
END
```

Example: find products where **every variant** is in stock:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE EVERY v IN p.variants
      SATISFIES v.stock > 0
      END;
```

In the sample data:

| Product | `variants` | `ANY v ... stock > 0` | `EVERY v ... stock > 0` |
| --- | --- | --- | --- |
| KB-100 | Black: 12; white: 0 | TRUE | FALSE |
| KB-200 | Gray: 7; white: 3 | TRUE | TRUE |
| MS-100 | Empty array `[]` | FALSE | **TRUE** |
| HS-100 | Missing `variants` field | Fails `WHERE` | Fails `WHERE` |

An easily overlooked detail is that **`EVERY` over an empty array returns TRUE**. This follows the logical rule "every element satisfies the condition" when **there is no counterexample element** (*vacuous truth*). For MS-100, no variant violates `stock > 0`. Therefore, `EVERY` **does not by itself guarantee that the array is non-empty**.

Meanwhile, HS-100 **completely lacks the `variants` field**. A missing field is not equivalent to an empty array `[]`; when putting an expression in `WHERE`, a document missing the field should not be treated as satisfying "every variant". You can add type and length checks to make the filtering policy explicit.

### When Business Logic Requires at Least One Variant

Add a condition ensuring the array has elements:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.variants IS ARRAY
  AND ARRAY_LENGTH(p.variants) > 0
  AND EVERY v IN p.variants
      SATISFIES v.stock > 0
      END;
```

This query returns **KB-200**. The `IS ARRAY` condition verifies the data type, while `ARRAY_LENGTH(p.variants) > 0` excludes empty arrays. This style fits the requirement "the product must have variants and all variants must be in stock".

### `ANY AND EVERY`: At Least One Element and Every Element

SQL++ also supports:

```sql
ANY AND EVERY v IN p.variants
SATISFIES v.stock > 0
END
```

This expression requires **the array to have at least one matching element and every element to match**. It returns FALSE for an empty array, whereas plain `EVERY` returns TRUE for an empty array.

Example:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY AND EVERY v IN p.variants
      SATISFIES v.stock > 0
      END;
```

In the sample data, only KB-200 is selected. Both `ANY AND EVERY` and `ARRAY_LENGTH(...) > 0 AND EVERY ...` express this goal for valid arrays. Variants where `stock` is missing or non-numeric still need to be handled according to real-world data rules.

### Comparing the Three Quantifier Expressions

| Expression | Array `[]` | Array `[0, 3]` with `x > 0` | Array `[1, 3]` with `x > 0` |
| --- | --- | --- | --- |
| `ANY x IN a SATISFIES x > 0 END` | FALSE | TRUE | TRUE |
| `EVERY x IN a SATISFIES x > 0 END` | TRUE | FALSE | TRUE |
| `ANY AND EVERY x IN a SATISFIES x > 0 END` | FALSE | FALSE | TRUE |

When solving problems, translate requirements into explicit quantifiers: **"at least one" → `ANY`**, **"all" → `EVERY`**, **"all and non-empty array" → `ANY AND EVERY`**. Avoid guessing from column names or the output of a single document.

## 6. Nested Arrays Inside Arrays: Combining Two `ANY` Clauses

Variants have a `warehouses` array listing distribution centers. To answer "is there any variant in stock at warehouse HCM?", you must traverse **two array levels**:

```sql
SELECT p.sku, p.name
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY v IN p.variants
      SATISFIES ANY w IN v.warehouses
                SATISFIES w.code = "HCM" AND w.qty > 0
                END
      END;
```

In the example, both **KB-100** and **KB-200** have variants with positive quantity at warehouse HCM. Variable `v` represents **one variant**, and `w` represents **one warehouse of that specific variant**.

If the requirement is "the **white** variant must be in stock **at HCM**", bind all conditions to the same variant variable:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY v IN p.variants
      SATISFIES v.color = "white"
        AND ANY w IN v.warehouses
            SATISFIES w.code = "HCM" AND w.qty > 0
            END
      END;
```

Only **KB-200** matches. KB-100 has stock at HCM for its **black** variant, while its **white** variant is out of stock at HCM. The parent-child relationship here is crucial: `w` must be drawn from `v.warehouses`, not from another variant's warehouse array.

You can combine an outer `ANY` with an inner `EVERY`:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY v IN p.variants
      SATISFIES ARRAY_LENGTH(v.warehouses) > 0
        AND EVERY w IN v.warehouses
            SATISFIES w.qty >= 0
            END
      END;
```

This query asks "is there at least one variant with a non-empty warehouse list where **every warehouse of that variant** has a non-negative quantity?". The array length check prevents `EVERY` from returning TRUE on an empty warehouse array. With untrusted data, you can add `v.warehouses IS ARRAY` to enforce the proper data type.

## 7. Transforming Arrays in `SELECT`: `ARRAY ... FOR ... WHEN ... END`

`ANY` and `EVERY` primarily serve **filter conditions**. When you need to return a list of values from an array, use an `ARRAY` expression:

```sql
SELECT p.sku,
       ARRAY v.color
         FOR v IN p.variants
         WHEN v.stock > 0
       END AS availableColors
FROM `catalog`.`commerce`.`products` AS p
WHERE p.variants IS ARRAY
ORDER BY p.sku;
```

Sample output:

```json
[
  { "sku": "KB-100", "availableColors": ["black"] },
  { "sku": "KB-200", "availableColors": ["gray", "white"] },
  { "sku": "MS-100", "availableColors": [] }
]
```

`FOR v IN p.variants` iterates over variants; `WHEN v.stock > 0` keeps only in-stock variants; `v.color` determines the value placed in the new array. The `p.variants IS ARRAY` predicate excludes documents with missing or wrong-typed structures from the example.

### When Each Element Should Be a Row: `UNNEST`

If the system needs to output **one row per variant**, rather than one row per product, use `UNNEST`:

```sql
SELECT p.sku, v.color, v.stock
FROM `catalog`.`commerce`.`products` AS p
UNNEST p.variants AS v
WHERE v.stock > 0
ORDER BY p.sku, v.color;
```

The result has one row for KB-100's black variant and two rows for KB-200's gray and white variants. `UNNEST` changes result cardinality: one document can produce multiple rows, and documents with empty arrays produce no rows under a standard `UNNEST`.

| Goal | Suitable Technique |
| --- | --- |
| Read an element at a fixed index | `array[index]` |
| Filter documents if a matching element exists | `ANY` |
| Filter documents when all elements match | `EVERY` |
| All elements match and array is non-empty | `ANY AND EVERY` |
| Build a new array of values from an input array | `ARRAY ... FOR ... WHEN ... END` |
| Turn each array element into a result row | `UNNEST` |

## 8. Applying `ANY` and `EVERY` in Spring Data Couchbase `@Query`

In Spring Data Couchbase, Java entities can contain nested objects and `List` fields that map to JSON objects/arrays. The Repository layer lets you write SQL++ inside `@Query`, where `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` are Spring Data helper expressions. The `n1ql` word in the API name is kept for compatibility; the resulting query is still SQL++.

Suppose the connection already selects bucket `catalog`, and the `Product` entity maps to scope `commerce` and collection `products`:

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
    private Boolean active;
    private Specs specs;
    private List<String> tags;
    private List<Variant> variants;

    public Product() {}

    public static class Specs {
        private String layout;
        private Connection connection;
        public Specs() {}
    }

    public static class Connection {
        private String type;
        private List<String> ports;
        public Connection() {}
    }

    public static class Variant {
        private String color;
        private Integer stock;
        private List<Warehouse> warehouses;
        public Variant() {}
    }

    public static class Warehouse {
        private String code;
        private Integer qty;
        public Warehouse() {}
    }

    // Add getters/setters or accessors per project convention.
}
```

Here:

- `List<String> tags` represents an array of strings.
- `List<Variant> variants` represents an array of objects.
- `Variant.warehouses` is an object array nested one level deeper.
- `Specs.connection.type` corresponds to the SQL++ path `specs.connection.type`.
- `@Id` maps the document ID from metadata without requiring an `id` field in the JSON body.

A repository querying for in-stock white variants:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends CouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $category "
         + "AND ANY v IN variants "
         + "    SATISFIES v.color = $color AND v.stock >= $minStock "
         + "    END")
    List<Product> findByVariant(
        @Param("category") String category,
        @Param("color") String color,
        @Param("minStock") int minStock
    );
}
```

Invocation example:

```java
List<Product> result =
    productRepository.findByVariant("keyboard", "white", 1);
```

Over properly mapped documents, the business result is **KB-200**. Key components:

| Component | Role |
| --- | --- |
| `#{#n1ql.selectEntity}` | Generates the `SELECT/FROM` clause enabling full entity mapping, including required metadata |
| `#{#n1ql.filter}` | Restricts documents by the entity type discriminator managed by Spring Data |
| `category = $category` | Condition on a root-level JSON field using a named parameter |
| `ANY v IN variants ... END` | Inspects objects inside the `variants` array |
| `$color` and `$minStock` | Values bound by Spring Data from `@Param` parameters |

**Important:** `$color` is a value supplied by the caller; strictly avoid concatenating user input into SQL++ snippets:

```java
// Do not do this with user input:
// String query = "... v.color = \\"" + color + "\\" ...";
```

Using named parameters `$color` or positional parameters `$1` avoids quote escaping mistakes and reduces SQL injection risk. Parameters should be used for **values**, not for passing raw field names, collection names, or dynamic syntax fragments.

### `EVERY` in Repositories

If business logic requires **every variant to be in stock and at least one variant to exist**:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 "
     + "AND ANY AND EVERY v IN variants "
     + "    SATISFIES v.stock > 0 END")
List<Product> findWithAllVariantsInStock(String category);
```

For the `keyboard` category, this query returns only KB-200 in the sample dataset. When using plain `EVERY` in real business logic, decide explicitly whether the collection is allowed to contain empty arrays `[]` and whether returning TRUE for an empty array is acceptable.

### Caution with Data Inserted via SQL++ or the SDK

The sample JSON documents at the beginning of this lesson do not contain Spring Data's type discriminator field. If you insert them manually using Query Workbench/SDK without type classification metadata, `#{#n1ql.filter}` may exclude those documents. To test Repositories, save documents using Spring Data mapping itself, or ensure the discriminator (usually `_class`) matches the entity and application configuration.

For methods returning **full entities** (`List<Product>`), keep `#{#n1ql.selectEntity}` so Spring Data generates a projection containing ID/CAS mapping info. A `SELECT sku, variants` query may run in Query Workbench, but it will not necessarily map to a complete `Product`. When you only need a few fields, design a matching projection/DTO.

### Does the Reactive API Change the Syntax?

No. A reactive repository using `ReactiveCouchbaseRepository<Product, String>` and returning `Flux<Product>` can use the exact same `@Query` form with `ANY` or `EVERY`. Reactivity changes the execution model and result streaming, not SQL++ semantics or the need for appropriate indexes.

## 9. Indexing Conditions on Arrays and Nested Objects

SQL++ queries via the **Query Service** need to be optimized with appropriate indexes. Nested fields can use a secondary index on the path:

```sql
CREATE INDEX idx_products_connection
ON `catalog`.`commerce`.`products`(specs.connection.type);
```

However, `ANY` queries on **array elements** typically need an **array index** for efficiency. For example, indexing the color of each variant:

```sql
CREATE INDEX idx_products_variant_color
ON `catalog`.`commerce`.`products`(
    DISTINCT ARRAY v.color
    FOR v IN variants
    END
);
```

The expression `DISTINCT ARRAY v.color FOR v IN variants END` creates index keys on **the color values inside the array**, rather than indexing the document as a single monolithic value. Corresponding SQL++ query:

```sql
EXPLAIN
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY v IN p.variants
      SATISFIES v.color = "white"
      END;
```

Run `EXPLAIN` to verify whether the optimizer uses the expected index. **Having an index does not guarantee every `ANY` or `EVERY` expression will be optimized**; query performance also depends on the `SATISFIES` predicate, combined conditions, index key order, selectivity, covering capability, and data statistics.

The example above indexes only `v.color`. If business logic also filters on `v.stock > 0`, finding the color via the index does not automatically prove the stock condition is satisfied by the index alone. A composite array index and corresponding predicate layout may be required; design based on `EXPLAIN` and real data rather than assuming an index on color automatically optimizes all stock predicates.

### Data Freshness After Writes

When Spring Data writes a document, the Key/Value Service may already confirm success while the Query/Index Service has not yet updated the index. Under `NOT_BOUNDED` scan consistency, queries using `ANY` or `EVERY` might temporarily miss just-written changes. Configuring `REQUEST_PLUS` waits for the index to update before executing the query, though it typically increases latency.

When the document ID is already known, reading via Key/Value by ID is usually more suitable than using SQL++ just to look up a newly saved document. **TTL** governs document lifetime, **CAS** helps detect concurrent updates, and **transactions** handle groups of operations needing atomicity; these are complementary mechanisms and do not change the meaning of `ANY` and `EVERY`. `CouchbaseTemplate` is an alternative API for building the data access layer; choosing Repository or Template does not remove the need to understand nested JSON syntax and indexing.

## 10. Common Errors and Fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `p.variants[0].color` misses the white variant | Only checks the first element | Use `ANY` for "there exists any element" requirements |
| Comparing `p.tags = "wireless"` fails to find the tag | Compares an entire array to a string | Use `ANY tag IN p.tags SATISFIES ... END` |
| Selects KB-100 even though its white variant is out of stock | Two separate `ANY` clauses can match two different variants | Combine `color` and `stock` inside the same `SATISFIES` |
| `EVERY` selects products that have no variants | `EVERY` evaluates to true on empty arrays | Use `ANY AND EVERY` or combine with an array length check |
| Confusing `variants: []` with missing `variants` | JSON distinguishes an empty array from `MISSING` | Use `IS ARRAY`, `IS MISSING`, `ARRAY_LENGTH` when needed |
| Warehouse HCM check matches the wrong variant | Warehouse condition isn't bound to the variant being checked | Nest `ANY w IN v.warehouses` inside `ANY v IN p.variants` |
| `WHERE p.specs.connection.type = ...` skips documents | Nested property may be missing | Verify the path and `MISSING`/`NULL` states |
| `@Query` does not return documents that Workbench finds | Entity discriminator or collection mapping mismatch | Check `#n1ql.filter`, scope, collection, and documents saved by Spring Data |
| `ANY` query is slow despite existing collection indexes | Standard indexes do not index individual array element keys | Consider an array index and inspect `EXPLAIN` |
| Just updated stock, but query does not reflect it | Index updates asynchronously | Consider scan consistency or KV read by ID |

## 11. Practice Exercises and Reference Answers

### Exercise 1 — Find products with a white variant having at least 2 units in stock

Requirement: return product SKUs; both color and stock conditions must apply to **the same variant**.

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY v IN p.variants
      SATISFIES v.color = "white" AND v.stock >= 2
      END;
```

**Answer with sample data:** KB-200. KB-100 has a white variant, but `stock = 0`.

### Exercise 2 — Find products with all variants in stock, excluding empty arrays

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.variants IS ARRAY
  AND ARRAY_LENGTH(p.variants) > 0
  AND EVERY v IN p.variants
      SATISFIES v.stock > 0
      END;
```

**Answer:** KB-200. Without `ARRAY_LENGTH > 0`, MS-100 would also satisfy `EVERY` because `variants = []`.

### Exercise 3 — Find products with at least one variant in stock at warehouse HCM

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE ANY v IN p.variants
      SATISFIES ANY w IN v.warehouses
                SATISFIES w.code = "HCM" AND w.qty > 0
                END
      END;
```

**Answer:** KB-100 and KB-200. The query must iterate over `variants` before iterating over `warehouses` of that variant.

### Exercise 4 — Choosing the Return Construct

The application only needs to return an array of in-stock color names to display on the product page. Choose one of three options: `ANY`, `ARRAY ... FOR`, or `UNNEST`.

**Answer:** `ARRAY ... FOR ... WHEN ... END` is best suited for building **one array of colors per product row**. `ANY` only answers a boolean condition; `UNNEST` produces multiple result rows.

### Self-Check Questions

1. Why do two independent `ANY` expressions not guarantee that both conditions occur on the same element? Because each `ANY` has its own variable and array iteration; they can match two different elements.
2. When is `EVERY` TRUE even when no element satisfies the condition? When the input is an **empty array**; there is no counterexample element.
3. What is the difference between `variants: []` and omitting the `variants` field? The first is an existing but empty array; the second is a `MISSING` value.
4. Why is `#n1ql.selectEntity` useful for `List<Product>`? It lets Spring Data generate the projection and metadata required for full entity mapping.
5. Why might an index on `category` be insufficient for an `ANY` query over `variants.color`? Because the access path needs keys inside the array; consider a suitable array index and verify via `EXPLAIN`.

## Official References

- [Couchbase SQL++ for Query — Collection Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/collectionops.html): `ANY`, `EVERY`, and `ANY AND EVERY`.
- [Couchbase SQL++ for Query — Expressions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/expressions.html): accessing JSON values, arrays, and expressions.
- [Couchbase SQL++ for Query — Array Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing-arrays.html): indexing array elements.
- [Couchbase SQL++ for Query — UNNEST](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/unnest.html): turning array elements into result rows.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, `#n1ql` expressions, parameters, and entity mapping.

**Remember:** for nested JSON, pick the exact data level before building conditions. `ANY` checks **existence**, `EVERY` checks **all elements**, and `ANY AND EVERY` adds a **non-empty array** constraint. When bringing queries into Spring Data Couchbase, always consider parameterization, entity mapping, document type conditions, array indexes, and data freshness.
