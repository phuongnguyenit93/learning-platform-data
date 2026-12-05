# NULL, MISSING Values, and Conditional Logic in Couchbase SQL++

> **Goal:** Distinguish a JSON field with a `null` value from a non-existent field; understand SQL++ four-valued logic (`TRUE`, `FALSE`, `NULL`, `MISSING`); and correctly choose `IS NULL`, `IS MISSING`, `IS VALUED`, missing-value handling functions, and `WHERE` predicates in Spring Data Couchbase.

In **SPRING_DATA_COUCHBASE**, document mapping converts Java objects into JSON documents. Unlike relational tables with fixed columns, documents in the same Couchbase collection can contain different sets of attributes. Two documents may both represent products, yet one has `discount: null` while the other **does not have** the `discount` field at all. This difference affects SQL++ queries, data returned to Java, and index design.

SQL++ is the current name of the Couchbase query language, formerly commonly known as **N1QL**. The semantics of `NULL` and `MISSING` are an essential feature of SQL++ when querying JSON data. Expressions like `#{#n1ql...}` in Spring Data Couchbase retain the historical name but generate SQL++ queries.

## 1. Data Model: `NULL` Is Not `MISSING`

Suppose the e-commerce system uses bucket `catalog`, scope `commerce`, and collection `products`. Each JSON snippet below is the body of a separate document; IDs are managed by Couchbase outside the JSON body.

**ID: `product::KB-101` — has the `discount` field with value `null`**

```json
{
  "sku": "KB-101",
  "category": "keyboard",
  "price": 1500000,
  "discount": null,
  "active": true,
  "stock": 10,
  "shipping": {
    "method": "standard",
    "fee": null
  }
}
```

**ID: `product::KB-102` — missing the `discount` field**

```json
{
  "sku": "KB-102",
  "category": "keyboard",
  "price": 900000,
  "active": true,
  "stock": 0,
  "shipping": {
    "method": "express"
  }
}
```

**ID: `product::MS-201` — has `discount = 0`**

```json
{
  "sku": "MS-201",
  "category": "mouse",
  "price": 450000,
  "discount": 0,
  "active": false,
  "stock": 7,
  "shipping": null
}
```

**ID: `product::MS-202` — has an actual discount number, but `stock = null`**

```json
{
  "sku": "MS-202",
  "category": "mouse",
  "price": 800000,
  "discount": 0.1,
  "active": true,
  "stock": null,
  "shipping": {
    "method": "express",
    "fee": 30000
  }
}
```

**ID: `product::HS-301` — missing `discount`, `active = null`**

```json
{
  "sku": "HS-301",
  "category": "headset",
  "price": 1250000,
  "active": null,
  "stock": 5,
  "shipping": {}
}
```

Three states to recognize:

| Scenario | In the JSON Document | When Accessing `p.discount` |
| --- | --- | --- |
| Property exists, value is unknown | `"discount": null` | `NULL` |
| Property does not exist | No `discount` key | `MISSING` |
| Property has a zero value | `"discount": 0` | Number `0`, neither `NULL` nor `MISSING` |

**`MISSING` is not a valid JSON value that can be stored directly like `"discount": MISSING`.** It is a state in the SQL++ expression evaluation model when a path is absent or a value cannot be found. Meanwhile, `null` is a valid JSON value and can be stored.

Strings `""`, number `0`, Boolean `false`, array `[]`, or object `{}` are all **present values**. They do not become `NULL` or `MISSING` just because they are "empty", "zero", or "false".

## 2. How Do Missing Fields Affect `SELECT` Projections?

Run SQL++ via Couchbase Query Workbench:

```sql
SELECT p.sku, p.discount
FROM `catalog`.`commerce`.`products` AS p
WHERE p.sku IN ["KB-101", "KB-102"]
ORDER BY p.sku;
```

The result looks like:

```json
[
  {
    "sku": "KB-101",
    "discount": null
  },
  {
    "sku": "KB-102"
  }
]
```

`KB-101` has the `discount` key with value `null`. `KB-102` does not have this key in its result row because projecting `p.discount` evaluates to `MISSING`; fields evaluating to `MISSING` are typically **omitted when constructing the result object**. This is an observable difference in the JSON response, not merely an internal SQL++ detail.

If you want the result to **always contain** a `discount` key with a default value, you can use `IFMISSINGORNULL` or `COALESCE`, covered later. However, substituting a default loses the distinction between "originally missing field" and "originally null value", so clarify the business meaning first.

### Nested Fields Can Also Be `MISSING`

SQL++ accesses objects using dot notation:

```sql
SELECT p.sku, p.shipping.method AS shippingMethod,
       p.shipping.fee AS shippingFee
FROM `catalog`.`commerce`.`products` AS p;
```

- In `KB-101`, `p.shipping.fee` returns `NULL` because `fee` exists and equals `null`.
- In `KB-102`, `p.shipping.fee` is `MISSING` because the `shipping` object lacks the `fee` field.
- In `HS-301`, both `p.shipping.method` and `p.shipping.fee` are `MISSING` because `shipping` is an empty object.
- In `MS-201`, `shipping` is `NULL`, so `p.shipping.method` cannot be treated as an existing property. Guard queries with object/path checks before relying on the value.

Accessing `p.noSuchField` does not raise a "column does not exist" error as in some relational databases; SQL++ can simply return `MISSING`. This makes querying JSON flexible, though it can easily hide field-name typos.

## 3. Comparing Against `NULL` or `MISSING`: Why `= null` Is Not Enough

The following query is **not the right way** to find every document where `discount` is null:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount = null;
```

In SQL++, with standard comparison operators like `=`, `!=`, `<`, and `>`, if an operand is `NULL` the expression can return `NULL`; if an operand is `MISSING` it can return `MISSING`. The `WHERE` condition then **does not evaluate to TRUE**, so it will not select the documents beginners typically expect. Similarly, writing `p.discount != null` does not reliably express "the value exists and is non-null".

To check for presence, use the **`IS` operator family**:

```sql
-- Only products where discount is the JSON null value.
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS NULL;
```

```sql
-- Products that do not have the discount field.
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS MISSING;
```

```sql
-- The discount field must exist AND have a non-null value.
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS VALUED;
```

Results with the sample dataset:

| `WHERE` Condition | Selected SKUs | Explanation |
| --- | --- | --- |
| `p.discount IS NULL` | KB-101 | Has field, value is `null` |
| `p.discount IS MISSING` | KB-102, HS-301 | Does not have the `discount` field |
| `p.discount IS NOT MISSING` | KB-101, MS-201, MS-202 | Has the `discount` field, even when the value is `null` |
| `p.discount IS VALUED` | MS-201, MS-202 | Has field with value `0` or `0.1` |
| `p.discount IS NOT VALUED` | KB-101, KB-102, HS-301 | Either `NULL` or missing field |

Two easily confused pairs:

- **`IS NOT MISSING`** only requires **the field to be present**, so it still accepts a `NULL` value.
- **`IS VALUED`** requires **the field to be present and non-`NULL`**, so it excludes both `NULL` and `MISSING`.

When business logic needs to confirm **an actual value exists**, use `IS VALUED`; when checking **field presence**, use `IS NOT MISSING`; when looking for either unknown state, use `IS NOT VALUED`. Only use `IS NOT NULL` when you have verified how it handles `MISSING` fields under the semantics of the Couchbase version in use.

### `IS VALUED` Does Not Mean "Non-Zero" or "Not False"

MS-201's `discount = 0` satisfies `IS VALUED`. Similarly, `active = false` is still a present Boolean value. To check for a "positive discount", add an explicit condition:

```sql
SELECT p.sku, p.discount
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS VALUED
  AND p.discount > 0;
```

This query returns `MS-202`. With external data that might have mismatched types, you can add `ISNUMBER(p.discount)` or enforce type/schema constraints to avoid unexpected cross-type comparisons.

## 4. Four-Valued Conditional Logic: `TRUE`, `FALSE`, `NULL`, and `MISSING`

Standard SQL uses three-valued logic with `TRUE`, `FALSE`, and `UNKNOWN/NULL`. Because SQL++ processes JSON, it must also distinguish `MISSING`. Therefore, a **conditional expression** in SQL++ can evaluate to **four states**: `TRUE`, `FALSE`, `NULL`, or `MISSING`.

In `WHERE`, a document is retained only when the condition evaluates to **TRUE**. `FALSE`, `NULL`, and `MISSING` all prevent a document from passing the filter, even though the nature of those three states differs.

### `AND`, `OR`, and `NOT` Do Not Only Return Booleans

Representative cases from the truth table:

| Expression | Result | Explanation |
| --- | --- | --- |
| `TRUE AND TRUE` | `TRUE` | Both sides are true |
| `TRUE AND NULL` | `NULL` | Second side is unknown |
| `TRUE AND MISSING` | `MISSING` | Second side is missing |
| `FALSE AND NULL` | `FALSE` | One false side is enough to conclude the whole expression is false |
| `FALSE AND MISSING` | `FALSE` | The false side determines the result |
| `TRUE OR MISSING` | `TRUE` | One true side is enough |
| `FALSE OR NULL` | `NULL` | Neither side is true; an unknown value remains |
| `FALSE OR MISSING` | `MISSING` | Information is missing on the other side |
| `NULL AND MISSING` | `MISSING` | Missing information wins in this `AND` |
| `NULL OR MISSING` | `NULL` | Specific combination rule of `OR` |
| `NOT TRUE` | `FALSE` | Boolean negation |
| `NOT NULL` | `NULL` | Negation does not turn unknown into true |
| `NOT MISSING` | `MISSING` | Negation does not turn a missing field into true |

You can test standalone expressions in Query Workbench without reading a collection:

```sql
SELECT TRUE AND MISSING AS andMissing,
       FALSE AND MISSING AS andFalse,
       TRUE OR MISSING AS orTrue,
       FALSE OR NULL AS orNull,
       NOT NULL AS notNull;
```

In the JSON output, the `andMissing` column with value `MISSING` may **not appear**; that does not mean the evaluation failed. Column `andFalse` is `false`, `orTrue` is `true`, while `orNull` and `notNull` are `null`.

### Business Scenario: Find Products That Are Active or Have a Positive Discount

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true OR p.discount > 0
ORDER BY p.sku;
```

Evaluation per document:

| Product | `p.active = true` | `p.discount > 0` | `OR` Result | Selected? |
| --- | --- | --- | --- | --- |
| KB-101 | TRUE | NULL | TRUE | Yes |
| KB-102 | TRUE | MISSING | TRUE | Yes |
| MS-201 | FALSE | FALSE | FALSE | No |
| MS-202 | TRUE | TRUE | TRUE | Yes |
| HS-301 | NULL | MISSING | NULL | No |

The query returns KB-101, KB-102, and MS-202. The key point is that **`TRUE OR MISSING` is still TRUE**, whereas **`FALSE OR MISSING` does not become FALSE**. Understand expression evaluation before interpreting `WHERE` results.

### Why Doesn't `NOT (discount > 0)` Select Missing Fields?

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE NOT (p.discount > 0);
```

This condition selects `MS-201` because `discount = 0`, so `0 > 0` is FALSE and `NOT FALSE` is TRUE. It **does not** select KB-101, KB-102, or HS-301: the comparison expression for those documents yields `NULL` or `MISSING`, and negation preserves the unknown state.

If the business rule genuinely means "products **without a positive discount**, including undeclared and null", express it explicitly:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.discount IS NOT VALUED
   OR (ISNUMBER(p.discount) AND p.discount <= 0);
```

With the sample data, this query selects KB-101, KB-102, MS-201, and HS-301. If there are documents where `discount` is a string or object, define an explicit policy for wrong-typed data instead of assuming they are numeric.

### Operator Precedence When Combining `AND` and `OR`

`NOT` has higher precedence than `AND`, and `AND` has higher precedence than `OR`. Therefore:

```sql
WHERE p.category = "keyboard"
  AND p.active = true
   OR p.discount > 0
```

is interpreted as `(category = "keyboard" AND active = true) OR (discount > 0)`. It can return products outside the keyboard category if they have a positive discount. If you want only keyboards while accepting either of the other two conditions:

```sql
WHERE p.category = "keyboard"
  AND (p.active = true OR p.discount > 0)
```

Use explicit parentheses to avoid logic errors, especially when some fields can be `NULL` or `MISSING`.

## 5. Functions for Handling Unknown Values: `IFMISSING`, `IFNULL`, `IFMISSINGORNULL`

SQL++ provides fallback-selection functions. Three functions have similar names but **differ in which states they skip**.

| Function | Which Values Are Skipped? | When to Use |
| --- | --- | --- |
| `IFMISSING(a, fallback)` | Only `MISSING` | Provide a value when **a field is missing**, while keeping explicit `NULL` |
| `IFNULL(a, fallback)` | Only `NULL` | Replace `NULL` values, while preserving distinction from `MISSING` |
| `IFMISSINGORNULL(a, fallback)` | Both `NULL` and `MISSING` | Need a common default value for both states |
| `COALESCE(a, fallback)` | Both `NULL` and `MISSING` | Alternative name for `IFMISSINGORNULL` |

Example:

```sql
SELECT p.sku,
       IFMISSING(p.discount, 0) AS ifMissing,
       IFNULL(p.discount, 0) AS ifNull,
       IFMISSINGORNULL(p.discount, 0) AS effectiveDiscount
FROM `catalog`.`commerce`.`products` AS p
ORDER BY p.sku;
```

Logical output for the two key cases:

| `p.discount` | `IFMISSING(p.discount, 0)` | `IFNULL(p.discount, 0)` | `IFMISSINGORNULL(p.discount, 0)` |
| --- | --- | --- | --- |
| `NULL` | `NULL` | `0` | `0` |
| `MISSING` | `0` | `MISSING` | `0` |
| `0` | `0` | `0` | `0` |
| `0.1` | `0.1` | `0.1` | `0.1` |

If `ifNull` evaluates to `MISSING`, that key may be omitted from the result object even though the query declares an alias. When you need stable JSON output and a clear default policy, `IFMISSINGORNULL` or `COALESCE` is usually convenient.

### Default Values in `SELECT` and Conditions in `WHERE`

Suppose the business rule states: **undeclared or null means discount equals 0**. You can project a computed field:

```sql
SELECT p.sku,
       p.price,
       COALESCE(p.discount, 0) AS effectiveDiscount
FROM `catalog`.`commerce`.`products` AS p;
```

Or filter by the normalized discount rate:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE COALESCE(p.discount, 0) >= 0.05;
```

With the sample dataset, only MS-202 matches. **Default values are a business decision**, not a rule Couchbase infers automatically. In accounting or operations systems, `NULL` might mean "pending approval" while `MISSING` means "not applicable"; do not automatically merge them if you need to preserve state history.

### `NULLIF`: Turning a Specific Value into `NULL`

`NULLIF(a, b)` returns `NULL` when `a` equals `b`; otherwise it returns `a` (with special rules when inputs are `NULL/MISSING`). Example:

```sql
SELECT p.sku,
       NULLIF(p.discount, 0) AS nonZeroDiscount
FROM `catalog`.`commerce`.`products` AS p;
```

`MS-201` has `discount = 0`, so `nonZeroDiscount` is `NULL`. This function is useful when `0` is defined as a sentinel for "no discount", though it should be used carefully since it alters semantics and projected data.

## 6. `CASE WHEN`: Explicitly Classifying States Before Applying Rules

When `NULL` and `MISSING` carry two distinct meanings, using the **searched CASE** form gives better control:

```sql
SELECT p.sku,
       CASE
         WHEN p.discount IS MISSING THEN "not-provided"
         WHEN p.discount IS NULL THEN "explicit-null"
         WHEN p.discount = 0 THEN "no-discount"
         ELSE "positive-discount"
       END AS discountState
FROM `catalog`.`commerce`.`products` AS p
ORDER BY p.sku;
```

Expected output:

| `sku` | `discountState` |
| --- | --- |
| KB-101 | `explicit-null` |
| KB-102 | `not-provided` |
| MS-201 | `no-discount` |
| MS-202 | `positive-discount` |
| HS-301 | `not-provided` |

The branch order distinguishes a missing field, a null value, and a zero value before reaching `ELSE`. With heterogeneous data types, you can insert `WHEN NOT ISNUMBER(p.discount) THEN "invalid-type"` before `ELSE`.

**Do not** replace this with `CASE p.discount WHEN NULL THEN ...` expecting to match NULL via ordinary equality. Use `WHEN p.discount IS NULL` or `WHEN p.discount IS MISSING` to express both cases unambiguously.

If a `CASE` has no `ELSE` and no `WHEN` branch matches, the default result is `NULL`. Therefore, declare a meaningful `ELSE` branch whenever the API expects a status code to always be present.

## 7. Designing Safe Conditions for Heterogeneous JSON Data

Translate business requirements into explicit conditions rather than assuming `NULL` and `MISSING` mean the same thing. The following four questions arise frequently in applications:

### Only Retrieve Products Having a Shipping Info Field

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.shipping IS NOT MISSING;
```

In the sample data, all five documents have the `shipping` field, including `MS-201` with `shipping: null` and `HS-301` with `shipping: {}`. This query accurately answers "has the field", **not** whether the field holds a usable object.

If you need an object that has a value and complete details:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE ISOBJECT(p.shipping)
  AND p.shipping.method IS VALUED;
```

This query selects KB-101, KB-102, and MS-202. `ISOBJECT(...)` is a type-checking function; `IS VALUED` requires `method` to exist and be non-null. `HS-301` has `shipping: {}` but lacks `method`, so it is excluded.

### Only Retrieve Active Products

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true;
```

This query selects KB-101, KB-102, and MS-202. `MS-201` has `active: false` and is not selected; `HS-301` has `active: null` and is also not selected. When you need to distinguish "disabled" from "undetermined", keep `false` and `null` as two separate states across schema, DTOs, and queries.

### Defaulting a Boolean When Business Rules Allow

Suppose the rule says: a product missing an active status or having a null status is considered **inactive**:

```sql
SELECT p.sku,
       COALESCE(p.active, false) AS effectiveActive
FROM `catalog`.`commerce`.`products` AS p;
```

The `effectiveActive` value for HS-301 becomes `false`, without modifying the original JSON. If `NULL` means "pending review" and differs from `false` meaning "disabled", do not collapse both values into the same state.

### Find Products With Undeclared or Blank Shipping Fee

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.shipping.fee IS NOT VALUED;
```

The result includes KB-101 (fee is null), KB-102 (fee is missing), MS-201 (shipping is null), and HS-301 (shipping is empty). MS-202 has `fee: 30000` and does not match. If the business rule specifically requires shipping fee to be **explicitly null**, do not lump together missing fee and missing parent object: inspect each level explicitly.

### JSON Types and Conditional Operators

`0`, `false`, `""`, `[]`, and `{}` are neither `NULL` nor `MISSING`. Some conditional expressions in SQL++ interpret non-Boolean values via truthiness rules, but in business code you should **compare explicitly** for maintainability:

```sql
-- Explicit: stock must be a number and greater than 0.
WHERE ISNUMBER(p.stock) AND p.stock > 0

-- Explicit: active status must be Boolean true.
WHERE p.active = true
```

The condition `p.stock IS VALUED` only proves a value exists; if `stock` is the string `"10"` or array `[]`, it is still considered valued. To check data types, use functions like `ISNUMBER(...)`, `ISSTRING(...)`, `ISBOOLEAN(...)`, `ISARRAY(...)`, and `ISOBJECT(...)`.

## 8. From SQL++ to Spring Data Couchbase Repositories

Spring Data Couchbase allows direct queries via `@Query` on a Repository. When a method returns **full entities**, use `#{#n1ql.selectEntity}` to generate the `SELECT/FROM` clause matching mapping metadata; add `#{#n1ql.filter}` to restrict documents to the entity type managed by Spring Data.

Suppose Spring Boot is configured to connect to bucket `catalog`; the entity resides in scope `commerce`, collection `products`:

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
    private BigDecimal price;
    private BigDecimal discount;
    private Boolean active;
    private Integer stock;

    public Product() {}

    // Add getters/setters, constructors, or accessors suitable for your project.
}
```

Choose `BigDecimal` for financial values; `Boolean` and `Integer` are wrapper types that can represent `null` in Java. Primitives like `boolean` typically cannot represent an unknown state. However, **a `null` wrapper in Java cannot by itself distinguish** whether the JSON had the field with value `null` or lacked the field altogether.

A Repository with queries expressing the business rules accurately:

```java
import java.math.BigDecimal;
import java.util.List;

import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    // The discount field is completely absent from the JSON document.
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND discount IS MISSING")
    List<Product> findWithoutDiscountField();

    // The discount field has the JSON null value.
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND discount IS NULL")
    List<Product> findWithExplicitNullDiscount();

    // Both NULL and MISSING cases are treated as having no value.
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND discount IS NOT VALUED")
    List<Product> findWithoutEffectiveDiscount();

    // Business convention: both NULL and MISSING default to 0.
    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND COALESCE(discount, 0) >= $minDiscount")
    List<Product> findWithEffectiveDiscountAtLeast(
            @Param("minDiscount") BigDecimal minDiscount);
}
```

To find products discounted at `5%` or more, call:

```java
List<Product> discounted = repository.findWithEffectiveDiscountAtLeast(
    new BigDecimal("0.05")
);
```

With the sample dataset and matching mapping, only MS-202 has `discount = 0.1`. The value `$minDiscount` is bound as a SQL++ parameter: never concatenate user input into queries using string addition.

**Distinguish three layers:**

| Component | Responsibility |
| --- | --- |
| `@Query("...")` | Declares the query on the Repository |
| `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` | Spring Data substitutes these via SpEL before sending the SQL++ statement |
| `IS NULL`, `IS MISSING`, `IS VALUED`, `COALESCE` | Couchbase Query Service evaluates these on JSON documents |
| `$minDiscount` | Query parameter value bound from Java `@Param` |

The `#n1ql` variables are historical API names. Do not paste raw `#{#n1ql.selectEntity}` into Query Workbench expecting Couchbase to understand the expression.

### Note When Manually Inserting Documents via Workbench or SDK

The sample JSON documents in this lesson intentionally focus on business fields, so they do not include an entity type discriminator field. Spring Data usually writes type metadata (such as `_class`) when saving entities. Therefore, when manually inserting sample JSON outside Spring Data, Repository queries containing `#{#n1ql.filter}` **may not see those documents**, even though pure SQL++ in Workbench sees them. Use documents saved via the same mapping, or ensure type metadata is consistent with the actual configuration.

### Does Java Mapping Lose the `NULL` vs. `MISSING` Distinction?

It can. When read into `Product.discount` of type `BigDecimal`, both `"discount": null` and an absent field can be represented as `null` in Java. A simple entity does not automatically store an extra marker indicating which source produced `null`. If business rules require preserving the distinction:

- Query using `IS NULL` / `IS MISSING` directly in Couchbase when selecting documents.
- If exposed via an API, add an explicit status such as `discountState` using `CASE WHEN` or a DTO containing a `fieldPresent` flag.
- When you must preserve the difference for writing documents back, work with raw JSON or a domain model with explicitly designed presence flags. Check the serializer/mapping policy of your active version.

Do not assume that calling `save(entity)` preserves the missing/null distinction of the input document. Behavior depends on serialization, mapping, and configuration annotations.

### `CouchbaseTemplate` and Reactive Repositories

You can build conditions via `CouchbaseTemplate` instead of `@Query` if your application needs dynamic queries, or use the reactive API returning `Flux<Product>`. Neither choice alters SQL++ semantics: `NULL`, `MISSING`, and four-valued logic are still evaluated at the Query Service. Choosing an API depends on application structure, performance, consistency, and operational requirements.

## 9. Indexes and Performance for Conditions With Missing Fields

SQL++ queries with `WHERE` typically need secondary indexes to avoid arbitrary full scans. Example:

```sql
CREATE INDEX idx_products_discount
ON `catalog`.`commerce`.`products`(discount);
```

**Important note:** a standard secondary index may **not include documents whose leading index key is `MISSING`**. Therefore, do not assume that creating an index on `discount` gives a `discount IS MISSING` query an optimal access path. Check the actual query and execution plan, especially when searching for many documents missing an optional field.

When business logic always filters on a defaulted value:

```sql
WHERE COALESCE(discount, 0) >= 0.05
```

a regular index on `discount` is not necessarily compatible directly with the `COALESCE`-transformed expression. You can consider an **expression index** matching the same expression:

```sql
CREATE INDEX idx_products_effective_discount
ON `catalog`.`commerce`.`products`(
    COALESCE(discount, 0)
);
```

Then use `EXPLAIN` to verify the optimizer actually picks the index:

```sql
EXPLAIN
SELECT p.sku, p.discount
FROM `catalog`.`commerce`.`products` AS p
WHERE COALESCE(p.discount, 0) >= 0.05;
```

Expression indexes add storage and write-maintenance overhead; they are an option to **evaluate** based on data and workload, not a rule to create blindly for every nullable field. In systems with multiple conditions, consider key ordering, composite indexes, type discriminator presence, and pagination needs.

### Impact of Scan Consistency

A document just written via the Key/Value API may not appear immediately in SQL++ results because indexes update asynchronously. Under `NOT_BOUNDED` scan consistency, `WHERE discount IS MISSING` or `WHERE discount IS VALUED` queries may not reflect the latest write yet. `REQUEST_PLUS` instructs the Query Service to wait until the index catches up as of the query request, though it can increase latency.

If the document ID is known and you want to check the current value of one document, the Key/Value read path may be more appropriate. **TTL** governs document expiration; **CAS** helps control concurrent writes; **transactions** define atomic operation scopes. These mechanisms solve different problems; they do not turn `MISSING` into `NULL` or alter the SQL++ truth table.

## 10. Common Errors When Handling `NULL` and `MISSING`

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `WHERE discount = null` fails to find expected documents | Standard comparisons yield unknown on `NULL`/`MISSING` | Use `IS NULL` or `IS MISSING` per business logic |
| `WHERE discount != null` fails to filter "has discount" properly | Negating a comparison with `null` does not test for a value | Use `IS VALUED` and any needed numeric condition |
| JSON response has rows without the `discount` key | Projection receives `MISSING` so it omits the key | If a default is needed, use `IFMISSING`/`COALESCE` per convention |
| `IS NOT MISSING` still selects `discount: null` | Checks field presence, not value presence | Use `IS VALUED` if a non-null value is required |
| `IS VALUED` still selects `discount = 0` | `0` is a valid present value | Add `discount > 0` when positive values are desired |
| `NOT (discount > 0)` skips documents missing the field | `NOT MISSING` stays `MISSING`, `NOT NULL` stays `NULL` | Add `IS NOT VALUED` when both states should be included |
| `IFNULL(discount, 0)` does not replace missing fields | `IFNULL` only skips `NULL` | Use `IFMISSINGORNULL` or `COALESCE` |
| Java entity has `discount == null` but original JSON state is unclear | Mapping to a single wrapper field can lose presence state | Query state directly or design a model with presence flags |
| Workbench shows documents, Repository does not | `#n1ql.filter` excludes documents lacking discriminator or targeting wrong collection | Check type mapping, bucket/scope/collection, and how data was inserted |
| `IS MISSING` query is slow | Index may not index `MISSING` keys | Inspect `EXPLAIN` and design an index suited to the filter |

## 11. Practice Exercises and Self-Check

### Exercise 1 — Distinguish Three Discount States

Write SQL++ returning `sku` and status labels `missing`, `null`, `zero`, `positive`.

```sql
SELECT p.sku,
       CASE
         WHEN p.discount IS MISSING THEN "missing"
         WHEN p.discount IS NULL THEN "null"
         WHEN p.discount = 0 THEN "zero"
         WHEN ISNUMBER(p.discount) AND p.discount > 0 THEN "positive"
         ELSE "unexpected-value"
       END AS discountStatus
FROM `catalog`.`commerce`.`products` AS p
ORDER BY p.sku;
```

**Expected answer:** KB-101 → `null`, KB-102 → `missing`, MS-201 → `zero`, MS-202 → `positive`, HS-301 → `missing`.

### Exercise 2 — Only Retrieve Products With a Valid Shipping Fee

```sql
SELECT p.sku, p.shipping.fee AS shippingFee
FROM `catalog`.`commerce`.`products` AS p
WHERE ISOBJECT(p.shipping)
  AND ISNUMBER(p.shipping.fee)
  AND p.shipping.fee >= 0;
```

**Expected answer:** MS-202 has `fee = 30000`. KB-101 has null fee; KB-102 and HS-301 are missing fee; MS-201 has null shipping.

### Exercise 3 — Negating a Condition

Given `discount` values `NULL`, `MISSING`, `0`, and `0.1`, which case is selected by `NOT (discount > 0)`?

**Answer:** Only `0`, because `0 > 0` is FALSE so its negation is TRUE. `NULL` and `MISSING` remain unknown, while `0.1 > 0` is TRUE so its negation is FALSE.

### Exercise 4 — Expressing "Has a Value"

Explain the difference between `discount IS NOT MISSING`, `discount IS VALUED`, and `discount IS NOT VALUED`.

**Answer:** `IS NOT MISSING` accepts `NULL` as long as the field exists; `IS VALUED` accepts only values other than `NULL` and `MISSING`; `IS NOT VALUED` matches both `NULL` and `MISSING` states.

### Exercise 5 — Predict the Result of `AND` and `OR`

| Expression | Answer |
| --- | --- |
| `FALSE AND MISSING` | `FALSE` |
| `TRUE AND MISSING` | `MISSING` |
| `TRUE OR NULL` | `TRUE` |
| `FALSE OR NULL` | `NULL` |
| `NOT MISSING` | `MISSING` |

Run a `SELECT` with these expressions in Query Workbench to observe that a column evaluating to `MISSING` may not appear in the resulting JSON object.

## Official References

- [Couchbase — Boolean Logic](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/booleanlogic.html): four-valued logic and condition evaluation.
- [Couchbase — Logical Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/logicalops.html): truth tables for `AND`, `OR`, and `NOT`.
- [Couchbase — Comparison Operators](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/comparisonops.html): `IS NULL`, `IS MISSING`, `IS VALUED`, and comparisons.
- [Couchbase — Conditional Functions for Unknowns](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/condfununknown.html): `IFMISSING`, `IFNULL`, `IFMISSINGORNULL`, `COALESCE`, `NULLIF`.
- [Couchbase — Type Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/typefun.html): `ISNUMBER`, `ISOBJECT`, and JSON type-checking functions.
- [Spring Data Couchbase — Couchbase Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query` queries, `#n1ql` SpEL variables, and parameter binding.

**Remember:** `NULL` means the property holds the JSON value `null`; `MISSING` means there is no value at the accessed path. `WHERE` selects only when the result is **TRUE**, while `AND`/`OR`/`NOT` can produce `NULL` or `MISSING`. Use `IS MISSING`, `IS VALUED`, `IS NOT VALUED`, and default-handling functions according to your exact business semantics, especially when combining SQL++ with Spring Data Couchbase entity mapping and Repository `@Query`.
