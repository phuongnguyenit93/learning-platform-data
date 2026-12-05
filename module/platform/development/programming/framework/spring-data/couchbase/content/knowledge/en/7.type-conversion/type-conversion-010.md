# Impact of Custom Converters on Queries and Indexes

## 1. Core Problem: Converters Change Stored Data, SQL++ Reads Stored Data

In the **SPRING_DATA_COUCHBASE** module, applications build the Couchbase access layer using Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries. When registering a custom converter, developers often focus solely on writing and reading Java entities. Yet changes at the mapping layer can directly affect **how data is stored, how queries compare values, and which indexes can serve those queries**.

For instance, a Java property `SkuCode sku` originally stored as a JSON object:

```json
{
  "sku": {
    "value": "BOOK-2026-01"
  }
}
```

After adding a `SkuCode → String` converter, new documents are stored as:

```json
{
  "sku": "BOOK-2026-01"
}
```

Both documents are valid JSON. However:

- `WHERE p.sku.value = "BOOK-2026-01"` matches the **object** representation.
- `WHERE p.sku = "BOOK-2026-01"` matches the **string** representation.
- An old index on `sku.value` is no longer equivalent to a new index on `sku`.
- If a collection contains both shapes simultaneously, a single query can silently miss part of the dataset without throwing an exception.
- Clients using the direct SDK or SQL++ do not automatically apply Spring Data Java converters.

Thus, the question is not merely "Does the converter work?", but **"How has the actual JSON contract changed, and which query/index paths must change with it?"**

### Lesson Objectives

After this lesson, you will be able to:

1. Explain the boundary between `MappingCouchbaseConverter` and the SQL++ / Global Secondary Index (GSI) engine.
2. Analyze the impact of custom conversions across **value types**, **field paths**, **query parameters**, and **index usability**.
3. Redesign queries and indexes when changing objects to scalars, numbers to strings, enums to stable codes, or timestamps to different formats.
4. Understand differences between querying via repositories/templates versus raw SDK queries.
5. Use `EXPLAIN`, inspect actual JSON, and test read/write flows to avoid missing records after migration.
6. Plan compatible rollouts accounting for buckets/scopes/collections, TTL, CAS, transactions, and reactive APIs.

## 2. Three Layers That Must Be Separated in Design

A Spring Data Couchbase application can be divided into three layers that view data differently:

```mermaid
flowchart LR
    A["Java Entity: SkuCode sku"] --> B["MappingCouchbaseConverter"]
    C["CouchbaseCustomConversions"] -. "read/write rules" .-> B
    B --> D["JSON body: sku = string"]
    D --> E["Couchbase SQL++"]
    D --> F["Global Secondary Index"]
    E --> G["Result / projection"]
    F -. "serves query plan" .-> E
```

| Layer | What It Knows | What It Does Not Do Automatically |
| --- | --- | --- |
| **Java/Spring Data mapping** | Java types, `@Field`, `@TypeAlias`, custom conversions, entity instantiation | Does not rewrite legacy SQL++ queries or rebuild indexes automatically. |
| **JSON documents in Couchbase** | Stored fields, JSON types, values, and structure | Has no awareness of Java class `SkuCode` or `convert()` methods inside the JVM. |
| **SQL++ and GSI** | Expressions over JSON, predicates, field paths, value types, and index definitions | Does not invoke `@WritingConverter`/`@ReadingConverter` to interpret arbitrary SQL++ statements. |

**Key insight:** the SQL++ engine inspects **stored JSON**, not the original Java class. An index on `sku.value` indexes a JSON path expression, not the Java record component `value()`. Changing a converter can change **what that index expression actually evaluates**.

### 2.1. Type-Based Converters Have Broad Reach

Registering `Converter<SkuCode, String>` in `CouchbaseCustomConversions` can apply to matching `SkuCode` properties across multiple entities, nested objects, or collections. It is a **type-wide value conversion**, not restricted to a single field.

If only one property needs a different storage format, consider a property converter in supported versions or an explicit persistence DTO/mapper. Either way, whenever actual JSON types change, re-verify queries and indexes.

## 3. End-to-End Example: Converting `SkuCode` from Object to String

### 3.1. Domain Type

```java
package com.example.catalog;

public record SkuCode(String value) {
    public SkuCode {
        if (value == null || !value.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }
    }
}
```

Entity:

```java
package com.example.catalog;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public record ProductDocument(
    @Id String id,
    @Field("sku") SkuCode sku,
    @Field("status") String status,
    @Field("stock") int stock
) {}
```

### 3.2. Bidirectional Converters

```java
package com.example.catalog;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public final class SkuWritingConverter
        implements Converter<SkuCode, String> {

    @Override
    public String convert(SkuCode source) {
        return source.value();
    }
}

@ReadingConverter
public final class SkuReadingConverter
        implements Converter<String, SkuCode> {

    @Override
    public SkuCode convert(String source) {
        return new SkuCode(source);
    }
}
```

The two classes can live in separate Java files. For configurations extending `AbstractCouchbaseConfiguration`, register them in the active configuration class:

```java
import java.util.List;

@Override
protected void additionalConverters(List<Object> converters) {
    converters.add(new SkuWritingConverter());
    converters.add(new SkuReadingConverter());
}
```

`@WritingConverter` specifies the Java → storage direction; `@ReadingConverter` specifies storage → Java. **Annotations do not auto-register converters.** Confirm that the `CouchbaseCustomConversions` used by `MappingCouchbaseConverter` receives both converters.

### 3.3. V1 and V2 JSON

V1 stores a nested object:

```json
{
  "_class": "com.example.catalog.ProductDocument",
  "sku": { "value": "BOOK-2026-01" },
  "status": "ACTIVE",
  "stock": 12
}
```

V2 stores a scalar string:

```json
{
  "_class": "com.example.catalog.ProductDocument",
  "sku": "BOOK-2026-01",
  "status": "ACTIVE",
  "stock": 12
}
```

`_class` is an illustrative type hint; its value can be an alias or configured differently. Document ID `product::42` is the key and need not appear inside the JSON body.

Within the **same collection**, a new writer does not automatically rewrite V1 documents. Even writing only a few new documents turns the collection into a **mixed-schema** dataset.

## 4. Changing SQL++ Query Paths

Suppose bucket `shop`, scope `catalog`, collection `products`.

### 4.1. Query Matching V1

```sql
SELECT META(p).id AS productId,
       p.sku.value AS sku
FROM `shop`.`catalog`.`products` AS p
WHERE p.sku.value = "BOOK-2026-01";
```

### 4.2. Query Matching V2

```sql
SELECT META(p).id AS productId,
       p.sku
FROM `shop`.`catalog`.`products` AS p
WHERE p.sku = "BOOK-2026-01";
```

**There is no automatic mechanism** turning `p.sku.value` into `p.sku` simply because the application registered a converter. Both `SELECT` and `WHERE` must be reviewed against the new schema.

### 4.3. V1 Index Differs from V2 Index

Index matching the V1 path:

```sql
CREATE INDEX ix_products_sku_v1
ON `shop`.`catalog`.`products`(sku.value);
```

Index matching V2:

```sql
CREATE INDEX ix_products_sku_v2
ON `shop`.`catalog`.`products`(sku);
```

For V2 documents where `sku` is a string, the expression `sku.value` no longer points to the old value object. The V1 index may produce no useful entries for V2 documents under V2 predicates; verify query plans and indexed document coverage using `EXPLAIN` and real data.

For V1 data, a new index on `sku` indexes **objects**, whereas the predicate `sku = "BOOK-2026-01"` compares against a string. Having the new index does not mean that query handles V1 documents.

### 4.4. Transitional Query During Mixed Schema

While both V1 and V2 coexist, you can consider a transitional query:

```sql
SELECT META(p).id AS productId,
       p.sku
FROM `shop`.`catalog`.`products` AS p
WHERE p.sku = "BOOK-2026-01"
   OR p.sku.value = "BOOK-2026-01";
```

An `OR` across two expressions **is not guaranteed** to match the performance of a single predicate. The query optimizer may choose a different plan, different index coverage, or require separate indexes for each branch. Use `EXPLAIN` and test on data containing both schemas.

Never leave `OR` logic around indefinitely to mask an incomplete migration. Long-term read/write paths and indexes should converge on a single contract.

## 5. Impact on Repository Queries and Parameter Binding

A repository may declare:

```java
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductDocument, String> {

    Optional<ProductDocument> findBySku(SkuCode sku);
}
```

This is a **derived query** from the method name. However, do not assume a `SkuCode` parameter is always converted into a JSON string in every query style and every Spring Data Couchbase version:

- The **entity mapping path on save** and the **parameter binding path on query** are separate steps.
- Derived queries, custom `@Query`, template queries, and raw SDK SQL++ can go through different serialization/binding mechanisms.
- A custom conversion used to write a property does not prove all hand-written SQL++ queries convert parameters identically.
- If a query uses nested path `sku.value`, a converter does not rewrite the path to `sku`.

**Reliable approach:** write integration tests for real queries, verify parameter types/shapes via results and safely sanitized query logs, and inspect `EXPLAIN` for actual predicates.

### 5.1. Raw SQL++ Must Pass the Stored Representation

Example query using a named parameter:

```sql
SELECT META(p).id AS productId, p.sku
FROM `shop`.`catalog`.`products` AS p
WHERE p.sku = $sku;
```

The parameter must have the JSON value matching the stored field:

```json
{
  "sku": "BOOK-2026-01"
}
```

When using the Couchbase Java SDK directly, prepare the parameter explicitly from `SkuCode.value()`:

```java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;

// sku is a valid SkuCode.
JsonObject parameters = JsonObject.create()
    .put("sku", sku.value());

QueryOptions options = QueryOptions.queryOptions()
    .parameters(parameters);

// Example: cluster.query(sql, options)
// sql is the SQL++ string with predicate p.sku = $sku.
```

This snippet illustrates preparing parameters independently of Spring Data conversions without concatenating user input into SQL++. When running SQL++ through templates/repositories, check your version's API to confirm how parameters are mapped.

### 5.2. Injection Safety and Parameter Types

Always bind query parameters rather than interpolating strings into SQL++. Even with proper binding, **compatible JSON types** are still mandatory:

- JSON string `"1999"` is not JSON number `1999`.
- String `"PAID"` differs from `"paid"` in a case-sensitive enum contract.
- Object `{"value":"BOOK-2026-01"}` is not scalar `"BOOK-2026-01"`.
- An ISO timestamp string is not Unix milliseconds.

Binding solves safe parameter passing; it **does not fix schema mismatches**.

## 6. Changing JSON Types Affects Comparisons and Sorting

A custom converter can keep the field name unchanged while altering the **data type**. From SQL++'s perspective, that is a major change.

| Before Conversion | After Conversion | Query Changes to Review |
| --- | --- | --- |
| `{"sku":{"value":"A-1"}}` | `{"sku":"A-1"}` | `sku.value` → `sku`; index on the new path. |
| `{"amount_minor":1999}` | `{"amount_minor":"1999"}` | Numeric comparison → string comparison; `SUM`/ranges behave differently. |
| `{"status":"PAID"}` | `{"status":"paid"}` | Update literals/parameters, query filters, and reports. |
| `{"created_at_epoch_ms":1735689600000}` | `{"created_at":"2025-01-01T00:00:00Z"}` | Field name, type, comparison logic, and index change. |
| `{"address":{"city":"Hanoi"}}` | `{"city":"Hanoi"}` | Nesting, SQL++ paths, and index expressions change. |
| `{"payment":{"_class":"com.example.WalletPayment"}}` | `{"payment":{"_class":"wallet-payment"}}` | Queries filtering type hints must handle alias/FQCN during transition. |

### 6.1. JSON String Is Not a JSON Number

Suppose amounts are stored as decimal strings to preserve digits:

```json
{
  "amount_decimal": "100",
  "currency": "USD"
}
```

If you query:

```sql
SELECT p.amount_decimal
FROM `shop`.`billing`.`payments` AS p
WHERE p.amount_decimal > "20";
```

you are comparing **strings**, not financial numeric values. `"100"` and `"20"` do not sort lexicographically the way `100` and `20` sort numerically. Thus, a `BigDecimal → String` converter preserves precision while requiring a new strategy for range queries and monetary indexes.

Commonly evaluated solutions:

1. Use **integer minor units** as a numeric field when a fixed scale contract and safe integer range exist.
2. Keep the exact decimal string as the source of truth and maintain an explicitly constrained numeric/search field for high-performance queries.
3. Use SQL++ conversion functions and expression indexes if supported by your engine/version, proving precision and performance before relying on them for financial logic.
4. Filter/aggregate at the service layer after narrowing the dataset using an indexed predicate, if workload permits.

Never use `double` just to "make querying convenient" when it corrupts monetary amounts; design a consistent data contract and computation model.

## 7. Money: Converting `Money` to a Scalar Can Break Subfield Queries

A value object:

```java
public record Money(long amountMinor, String currency) {}
```

When mapped as an object:

```json
{
  "total": {
    "amountMinor": 155000,
    "currency": "VND"
  }
}
```

SQL++ can filter by currency and amount:

```sql
SELECT META(o).id AS orderId
FROM `shop`.`sales`.`orders` AS o
WHERE o.total.currency = "VND"
  AND o.total.amountMinor >= 100000;
```

Matching index on those expressions:

```sql
CREATE INDEX ix_orders_total
ON `shop`.`sales`.`orders`(
    total.currency,
    total.amountMinor
);
```

If you build a `Money → String` converter storing:

```json
{
  "total": "155000 VND"
}
```

then `total.currency` and `total.amountMinor` can no longer read subfields as before. To filter and aggregate, queries would have to split/parse the string using custom rules, usually complicating queries and reducing plain index usability.

**Better option when subfields must be queried:** keep `Money` as `{amountMinor,currency}` or use a persistence DTO with sibling flat fields `total_minor` and `currency`. If moving from nested to flat, update SQL++ and indexes accordingly; a single-value converter cannot automatically split a root property into two sibling fields.

### 7.1. Are Currency-Filtered Partial Indexes Useful?

If the workload mainly searches large VND orders, a conditional index can be evaluated:

```sql
CREATE INDEX ix_orders_vnd_total
ON `shop`.`sales`.`orders`(total.amountMinor)
WHERE total.currency = "VND";
```

For the optimizer to use it effectively, queries must include a matching predicate such as `total.currency = "VND"`. After changing currency fields or formats, review both the **partial index condition** and **key expressions**. Never assume the index still works just because `ix_orders_vnd_total` still exists.

## 8. Timestamps: Switching from Epoch Number to ISO String

A common choice is writing `Instant` as epoch milliseconds (JSON number) or ISO-8601 UTC (JSON string).

V1:

```json
{
  "created_at_epoch_ms": 1735689600000
}
```

V2:

```json
{
  "created_at": "2025-01-01T00:00:00Z"
}
```

### 8.1. Querying Epoch Milliseconds

```sql
SELECT META(e).id AS eventId
FROM `shop`.`audit`.`events` AS e
WHERE e.created_at_epoch_ms >= 1735689600000
  AND e.created_at_epoch_ms < 1735776000000;
```

A straightforward index:

```sql
CREATE INDEX ix_events_created_epoch
ON `shop`.`audit`.`events`(created_at_epoch_ms);
```

### 8.2. Conditional Querying on ISO Strings

If **every** value is normalized to UTC with identical format and precision, lexicographical comparison of ISO timestamps can align with chronological order:

```sql
SELECT META(e).id AS eventId
FROM `shop`.`audit`.`events` AS e
WHERE e.created_at >= "2025-01-01T00:00:00.000Z"
  AND e.created_at < "2025-01-02T00:00:00.000Z";
```

However, `Instant.toString()` can emit strings of varying fractional-second lengths (`...00Z`, `...00.123Z`). Without a uniform format, string comparisons **may no longer strictly preserve chronological order**. Values using different offsets like `+07:00` and `Z` likewise cannot be compared lexicographically to infer instant ordering.

Safer strategies for range queries:

- Store epoch milliseconds as a **number** field for filtering, with a clear precision contract.
- Or use **fixed-width normalized UTC strings** and test boundary ordering.
- Or convert via SQL++ date/time functions (such as `STR_TO_MILLIS`) and evaluate expression indexes and precision per version.

### 8.3. Expression Indexes and Loss of Sargability

If a query must wrap a field in a function:

```sql
SELECT META(e).id AS eventId
FROM `shop`.`audit`.`events` AS e
WHERE STR_TO_MILLIS(e.created_at) >= 1735689600000;
```

a plain index on `created_at` may not optimize the transformed predicate. Consider an expression index:

```sql
CREATE INDEX ix_events_created_parsed
ON `shop`.`audit`.`events`(
    STR_TO_MILLIS(created_at)
);
```

The expression index must match the query's semantics and exact expression; verify the function, time zone, precision, and `EXPLAIN` plan on your running Couchbase version. Never coerce malformed text into a "valid" timestamp via guesswork when business semantics matter.

**Note:** a timestamp field in the JSON body is not server TTL. Custom date/time converters do not extend or cancel document expiry; TTL is document metadata.

## 9. Enums, Business Codes, and Case Sensitivity

A Java enum may be stored by constant name:

```java
public enum OrderStatus {
    CREATED, PAID, CANCELLED
}
```

Common default JSON:

```json
{
  "status": "PAID"
}
```

If a custom conversion writes stable lowercase codes `"paid"`, SQL++ must filter for the actual stored value:

```sql
SELECT META(o).id AS orderId
FROM `shop`.`sales`.`orders` AS o
WHERE o.status = "paid";
```

An index on the `status` field can still match by **path**, yet:

- Query literals or bound parameters must use the new code.
- A partial index predicate `status = "PAID"` will no longer match `"paid"`.
- `GROUP BY status` will split `"PAID"` and `"paid"` into two buckets during transition.
- Order-count reports by status can undercount if filtering only one form.
- Legacy readers unaware of the new code may fail when materializing the enum.

Partial index example:

```sql
CREATE INDEX ix_paid_orders_by_created
ON `shop`.`sales`.`orders`(created_at_epoch_ms)
WHERE status = "paid";
```

If the index was defined when JSON stored `"PAID"`, changing the converter alone does not rewrite the `WHERE` clause in the index definition. Review DDL, queries, and V1/V2 data together.

### 9.1. Do Not Fix It by Calling `LOWER` in Every Query Without Checking Cost

A transitional workaround like `LOWER(o.status) = "paid"` can match both casings when values are otherwise valid. However, wrapping a field in a function impairs plain index usage; if the workload needs that predicate long-term, evaluate an expression index or—better yet—migrate to one standardized code.

For critical statuses such as `PAID` or `CANCELLED`, do not stop at lowercase normalization; define unknown enum/value handling and valid state transitions too.

## 10. `@TypeAlias` and `_class` Can Affect Queries and Indexes

Spring Data can store a type hint in `_class` to help reconstruct classes. Example before refactoring:

```json
{
  "_class": "com.example.orders.OrderDocument",
  "status": "PAID"
}
```

After adding `@TypeAlias("order-document")`:

```json
{
  "_class": "order-document",
  "status": "PAID"
}
```

If SQL++ filters by:

```sql
WHERE o._class = "com.example.orders.OrderDocument"
```

new documents carrying the alias will be missed. Conversely, a conditional index covering only the old FQCN may not serve alias-based queries properly.

**Recommendations:**

- Prefer a business discriminator like `document_kind` or `payment.kind` when queries/reports need document classification independent of Java class names.
- Treat `_class` and `@TypeAlias` as Spring Data storage metadata; never rename aliases arbitrarily.
- Audit old FQCNs/aliases before refactoring packages; adding an alias does not rewrite historical documents.
- If indexes/queries must filter `_class`, track accepted aliases/FQCNs and the migration plan.

Do not switch type mapper settings merely to optimize a query without verifying root/nested subtype reads, metadata, and entity constructors.

## 11. Arrays and Collections: Structural Conversion Can Change Array Indexes

Suppose V1 stores a list of items:

```json
{
  "items": [
    { "sku": "BOOK-2026-01", "qty": 2 },
    { "sku": "PEN-2026-02", "qty": 3 }
  ]
}
```

SQL++ query:

```sql
SELECT META(o).id AS orderId
FROM `shop`.`sales`.`orders` AS o
WHERE ANY item IN o.items
      SATISFIES item.sku = "BOOK-2026-01"
      END;
```

Example array index:

```sql
CREATE INDEX ix_orders_item_sku
ON `shop`.`sales`.`orders`(
    DISTINCT ARRAY item.sku FOR item IN items END
);
```

If custom mapping or a new DTO turns SKUs into a string array under property `skus`:

```json
{
  "skus": [
    "BOOK-2026-01",
    "PEN-2026-02"
  ]
}
```

Both the query and index must change:

```sql
SELECT META(o).id AS orderId
FROM `shop`.`sales`.`orders` AS o
WHERE ANY sku IN o.skus
      SATISFIES sku = "BOOK-2026-01"
      END;
```

```sql
CREATE INDEX ix_orders_skus
ON `shop`.`sales`.`orders`(
    DISTINCT ARRAY sku FOR sku IN skus END
);
```

These two schemas are not equivalent: V1 retains `qty` per item, while V2 keeps only SKUs. Dropping `qty` when the business needs quantities is not just a representation change—it is **data loss**. It requires a fully designed persistence DTO/mapper and migration.

Never assume a converter for a collection element automatically renames `items` to `skus`: renaming and restructuring an entire array is a schema change requiring explicit handling.

## 12. `NULL`, `MISSING`, and Impact on Indexes

These JSON payloads differ:

```json
{ "sku": "BOOK-2026-01" }
```

```json
{ "sku": null }
```

```json
{}
```

In SQL++, the last case is `MISSING`, distinct from `NULL`. With Spring Data Couchbase, `null` Java properties are normally omitted on default entity writes; SDK/import sources may write explicit JSON `null`. Custom converters are not guaranteed to receive `convert(null)` for every null value.

Impact on queries and indexes:

- `WHERE p.sku IS MISSING` finds only documents lacking the `sku` field.
- `WHERE p.sku IS NULL` finds only documents where `sku` is JSON null.
- `WHERE p.sku = "BOOK-2026-01"` matches neither case.
- Indexes/index expressions have specific rules for leading keys that are `MISSING`; never assume an index includes documents missing the field.
- If a converter change causes fields to be omitted instead of written as null, the set of documents matching predicates can shift.

Audit query example:

```sql
SELECT META(p).id AS productId,
       TYPE(p.sku) AS skuType
FROM `shop`.`catalog`.`products` AS p
WHERE p.sku IS MISSING
   OR p.sku IS NULL
   OR TYPE(p.sku) != "string";
```

Do not assume the count of documents missing `sku` equals the count with `sku = null`. For thorough audits, count each group separately and confirm queries/indexes cover the intended dataset.

## 13. Distinguishing "Index Exists" from "Query Uses the Right Index"

Creating an index only proves the DDL was accepted. It **does not prove** the optimizer chooses that index for your query, much less that the query returns all historical documents.

Check at least:

1. Do index **key expressions** match the post-conversion JSON paths?
2. Has the field's **data type** changed?
3. Does a **partial index `WHERE` clause** match new predicates and enum/alias codes?
4. Does the query wrap the field in a function, making a plain index non-sargable?
5. Did adding an `OR` for V1/V2 cause the optimizer to pick an inefficient plan?
6. Do `ORDER BY`, `GROUP BY`, or projections require extra index keys or document fetches?
7. Does data span multiple schema versions, and which index holds entries for each?
8. Do queries across repositories, `CouchbaseTemplate`, and raw SDK generate the same predicates/parameter types?

### 13.1. Using `EXPLAIN` to Inspect

```sql
EXPLAIN
SELECT META(p).id AS productId, p.sku
FROM `shop`.`catalog`.`products` AS p
WHERE p.sku = "BOOK-2026-01";
```

Inspect `EXPLAIN` output for:

- Which index was chosen, e.g., `ix_products_sku_v2`.
- Any significant index scans, document fetches, filters, or sorts.
- Whether scan spans/ranges match predicates.
- Whether it fell back to another index or broad scan because an expression did not match.

Exact operator names and details vary by Couchbase version; combine `EXPLAIN` with **execution latency and returned row counts** in a realistic environment. Never optimize from a single line of plan text.

### 13.2. Must You Always Create a New Index Immediately?

If a converter only **normalizes values** without changing field name, JSON type, or path (for example, remaining a JSON string), a simple index on the field may still work. Still check query literals and partial indexes.

If the converter changes path or type, you will likely need a new or redefined index. During migration, you can maintain **two indexes in parallel** for both schemas, then drop the legacy index once all data and queries have moved over. Factor in index build time, cluster resources, and operational procedures.

Custom converters never create GSIs automatically, and entity annotations alone do not run index DDL for you.

## 14. Read-After-Write: Mapping Bug or Index Latency?

A common test sequence:

1. `repository.save(product)` writes a document via KV.
2. Immediately afterward, SQL++ runs `WHERE sku = "BOOK-2026-01"`.
3. The query returns 0 documents.
4. Conclusion: the converter is broken.

That conclusion is **unfounded**. Global Secondary Index queries may not immediately reflect a fresh mutation unless the query's consistency setting requires it. Distinguish:

- **KV get by document key**: verifies the written document and actual body.
- **SQL++ query via GSI**: checks index visibility/state and consistency options.
- **Wrong query predicate**: string field vs. object, or literal differing from stored value.

In read-after-write integration tests, use an appropriate scan consistency (such as `REQUEST_PLUS` in supported SDK/SQL++ APIs) or mutation tokens depending on the access path, and evaluate performance. Increasing scan consistency adds latency; choose it per application requirements rather than enabling it everywhere as a blanket fix for mapping mistakes.

Similarly, with reactive repositories/templates, I/O results must be subscribed to and verified (e.g., `StepVerifier`); constructing a `Mono` or `Flux` does not mean the operation executed.

## 15. Queries via `CouchbaseTemplate` and Raw SDK Behave Differently

Access APIs follow different paths:

| Access Path | Relation to Mapping Converter | What to Verify |
| --- | --- | --- |
| `CouchbaseRepository.save/findById` | Typically goes through Spring Data entity mapping | Stored JSON, field names, type metadata, ID, round-trip. |
| Derived repository queries | Uses Spring Data's query derivation | Parameter representation, paths, projections, performance. |
| Custom repository `@Query` | Author-controlled SQL++, possibly using Spring Data placeholders/SpEL | Query text, bound values, type hints, actual JSON fields. |
| `CouchbaseTemplate` with entities | Uses Spring Data mapping configuration | Which read/write paths invoke converters, target collection. |
| `ReactiveCouchbaseRepository` / reactive template | Matching mapping rules, reactive I/O | Publisher execution, JSON contract, consistency. |
| Raw Couchbase SDK `JsonObject` | Does not automatically use Spring Data annotations/converters | Serializer, values, parameter types, JSON contract. |
| SQL++ DML / ETL | Operates directly on JSON | Does not invoke Java converters; must validate formats. |

Direct SDK paths matter especially for batch imports, Node.js/Go services, or admin scripts. A non-Spring-Data writer can keep emitting V1 schemas after Java converters upgrade to V2.

**The storage contract must be shared across all producers and consumers**, not merely between two `convert()` methods inside one service.

## 16. Testing Converter Impact on Queries and Indexes

### 16.1. Verifying JSON Representation with `MappingCouchbaseConverter`

Assume `converter` is a `CouchbaseConverter`/`MappingCouchbaseConverter` bean obtained from a Spring context with both `SkuCode` converters registered:

```java
import org.springframework.data.couchbase.core.mapping.CouchbaseDocument;

ProductDocument original = new ProductDocument(
    "product::42",
    new SkuCode("BOOK-2026-01"),
    "ACTIVE",
    12
);

CouchbaseDocument doc = new CouchbaseDocument();
converter.write(original, doc);

System.out.println(doc.export());
// Expect sku field to be String "BOOK-2026-01".

ProductDocument restored =
    converter.read(ProductDocument.class, doc);

assert restored.sku().equals(original.sku());
assert restored.status().equals(original.status());
```

This snippet lives inside a test method, is not a standalone Java file, and **does not call Couchbase Server**. It checks in-memory conversion, not queries, indexes, TTL, or CAS.

Good tests verify **actual JSON value types**, not just `read(write(entity))`. Two converters with mutually canceling bugs can pass a Java round-trip while producing JSON that breaks other clients.

### 16.2. Integration Test Checklist

In an isolated test collection:

1. Persist a new `ProductDocument` via repository/template.
2. Read the raw body via SDK by document key and confirm `sku` is a string and `status` is right.
3. Run SQL++ with a bound string parameter matching schema V2.
4. Cross-check against KV get by ID; if the query misses data, check consistency.
5. Run `EXPLAIN` to confirm which index is selected.
6. Repeat against an existing V1 `sku.value` document.
7. Test the transitional `OR` query and verify returned document counts across the mixed schema.
8. If using reactive APIs, verify full publisher emissions and completion/error signals.

Also independently test **JSON → Java** using both V1 and V2 fixtures. Confirming that a new writer emits V2 does not prove the new reader handles V1 records already in the bucket.

### 16.3. Key Test Matrix

| Scenario | Input JSON | Query / Index to Verify |
| --- | --- | --- |
| V1 nested object | `"sku":{"value":"BOOK-2026-01"}` | `sku.value`, V1 index. |
| V2 scalar string | `"sku":"BOOK-2026-01"` | `sku`, V2 index. |
| Mixed V1 and V2 | Both shapes in one collection | Transitional query drops zero documents. |
| Wrong type | `"sku":1999` | Does not match string predicate; flagged properly in audits. |
| Null | `"sku":null` | `IS NULL`; not confused with `MISSING`. |
| Missing | No `sku` | `IS MISSING`; verify index coverage. |
| Lowercase enum | `"status":"paid"` | New predicates and partial indexes. |
| Legacy uppercase enum | `"status":"PAID"` | V1/V2 reports and migration. |
| Numeric amount | `"amount_minor":1999` | Numeric ranges/indexes. |
| String amount | `"amount_minor":"1999"` | Not mistaken for a number. |
| Fixed ISO UTC | `"created_at":"2025-01-01T00:00:00.000Z"` | Contract-compliant string ranges. |
| Inconsistent ISO | Mixed offsets/precision | Do not rely on unverified lexicographical ranges. |
| Type alias | `"_class":"order-document"` | Type filter/index and reader alias resolution. |
| JSON from other SDK | Lacks Spring Data metadata | Queries follow schema; entity reader follows design. |
| Read-after-write | Fresh KV write | Separate index visibility from mapper bugs. |

## 17. Detecting Mixed Schemas with SQL++ Before Migration

Before changing production queries, profile what data actually exists.

### 17.1. Counting JSON Types of a Field

```sql
SELECT TYPE(p.sku) AS skuType,
       COUNT(1) AS documentCount
FROM `shop`.`catalog`.`products` AS p
GROUP BY TYPE(p.sku)
ORDER BY documentCount DESC;
```

Results may include `"string"`, `"object"`, `"null"`, or `"missing"` depending on data. When `MISSING` or `NULL` fields exist, check the exact semantics returned by `TYPE()` in your server version and use `IS MISSING`/`IS NULL` for detailed audits.

### 17.2. Sampling Documents Non-Compliant with V2

```sql
SELECT META(p).id AS productId,
       TYPE(p.sku) AS skuType,
       p.sku
FROM `shop`.`catalog`.`products` AS p
WHERE p.sku IS MISSING
   OR p.sku IS NULL
   OR TYPE(p.sku) != "string";
```

A document with an object `sku` may be valid V1 rather than corrupted data. Distinguish **valid legacy schema** from **actually contract-violating values**.

### 17.3. Checking Legacy Enum Codes

```sql
SELECT p.status AS statusCode,
       COUNT(1) AS documentCount
FROM `shop`.`catalog`.`products` AS p
GROUP BY p.status
ORDER BY documentCount DESC;
```

Seeing `"ACTIVE"`, `"active"`, and `"Active"` signals writers/readers have not standardized storage codes. Normalize to a published contract rather than only patching filters on one side.

### 17.4. Auditing Heterogeneous Date/Amount Fields

```sql
SELECT META(p).id AS productId,
       TYPE(p.amount_minor) AS amountType,
       TYPE(p.created_at) AS timestampType
FROM `shop`.`catalog`.`products` AS p
WHERE p.amount_minor IS NOT MISSING
   OR p.created_at IS NOT MISSING;
```

This illustrates auditing a collection containing both fields; add predicates tailored to your project schema. For money, `TYPE="number"` is only a first step and does not prove integer/scale/precision correctness.

## 18. Migrating Properly When a Converter Changes the Schema

For V1 `sku.value` → V2 `sku`, a safe rollout typically follows:

1. **Audit live data and queries.** List raw JSON, V1/V2 counts, repository methods, `@Query`, templates, SDKs, ETLs, index definitions, and reports.
2. **Define the target JSON contract.** `sku` must be a valid string; field names stay uniform across clients; null/unknown policies are explicit.
3. **Prepare compatible readers.** Transition readers must intentionally handle V1/V2 data, or V1 data must be completely migrated before deploying the new reader.
4. **Create V2 indexes before shifting workload** if needed, keeping V1 indexes for legacy queries during transition.
5. **Update writers.** Register custom conversions and verify raw JSON emitted by updated repositories/templates.
6. **Update queries and parameter binding.** Derived queries, custom `@Query`, templates, and SDK calls must use the right fields/paths/JSON types.
7. **Backfill V1 data in batches.** Include validation, idempotency, retries, CAS conflict handling, and error monitoring; avoid overwriting concurrent updates.
8. **Reconcile counts and correctness.** Compare KV gets, SQL++, result counts, `EXPLAIN`, and latencies of critical queries.
9. **Retire V1 queries/indexes safely.** Confirm all readers/writers have migrated and rollback options are verified.

### 18.1. Do Not Turn Migration into "Read and Save Everything"

Reading V1 entities through a new reader without compatible converters can fail before `save` even runs. If old objects hold fields absent from the new entity, reading and resaving can drop data. Moreover, `save` may alter CAS, expiry behavior, auditing metadata, or mutation semantics depending on API/version.

Define explicit V1 → V2 migrations, preserve unchanged fields, and guard against concurrent updates. For critical documents, use CAS/optimistic locking or appropriate transactions rather than expecting a single-value converter to coordinate multi-document consistency.

### 18.2. Evaluate Rollback from the JSON Perspective

Once new writers emit V2, rolling back application binaries to V1 that only read `sku.value` may fail to read V2 documents. That is why **deploying compatible readers before writers** is critical. If read compatibility cannot be maintained, prepare a dedicated data rollback plan rather than relying solely on binary rollback.

### 18.3. Renaming or Changing Paths Across Multiple Fields

If a converter or mapper transforms nested `Money total` into sibling fields `total_minor` and `currency`, treat it as a **document-level transformation**. Update queries/indexes from `total.amountMinor` to `total_minor` and from `total.currency` to `currency`, and verify units/scales without losing currency information.

Do not build a `Converter<Money, String>` expecting it to restructure the root document across multiple fields.

## 19. What Roles Do CAS, Transactions, TTL, and Reactive Choices Play?

These operational features relate to data access **without replacing conversion mechanics or index design**.

### 19.1. CAS / `@Version`

While backfilling a document, another writer may modify it after the job reads it. CAS detects conflicts and forces re-reading and re-evaluating before retrying. Spring Data Couchbase's `@Version` supports optimistic locking per configuration. Never blindly retry financial side effects or overwrite newly updated fields just to migrate V1 data to V2.

### 19.2. Transactions

A single-document mutation has different atomicity semantics from migrating data across multiple documents or collections. If migration spans multiple records sharing invariants, transactions or idempotent reconciliation mechanisms may be needed. Converters never open transactions themselves.

### 19.3. TTL and Expiry

Changing `createdAt` from epoch to ISO does not change server TTL metadata. An `upsert`/`replace` job without proper expiry options can alter document lifetimes depending on API/version. Test TTL before and after migration, especially for sessions, caches, audit logs, and payment records.

### 19.4. Reactive Access

Reactive repositories/templates follow the mapping rules of the corresponding Spring Data stack. They do not automatically rewrite query predicates or indexes to match converters. When benchmarking or troubleshooting, verify subscription/completion and distinguish mapping errors from async propagation, retry, or query consistency issues.

## 20. Operational Observability and KPIs After Changing Converters

During rollout, beyond code tests, monitor:

- V1/V2 document ratio via `TYPE(field)` or `schema_version`.
- Counts of reading converter errors, unknown enums, and unresolvable type aliases.
- Counts of backfilled, skipped, retried, and CAS-conflicted documents.
- Rate of queries unexpectedly returning 0 results compared to business baselines.
- Query latency p50/p95/p99 and plan/index-scan shifts post-cutover.
- Query volume hitting V1 vs. V2 indexes during the parallel window.
- Query consistency lag when read-after-write is required.
- Errors from non-Spring-Data producers and discrepancies between raw JSON and entity reads.

Metrics do not all have to be collected through the same API. What matters is **catching silent undercounts**: fast queries throwing zero exceptions while quietly missing legacy-formatted records.

## 21. Quick Diagnostic Table

| Symptom | Common Causes | How to Check |
| --- | --- | --- |
| `save` and `findById` succeed, `findBySku` returns empty | Query parameter representation or JSON path mismatches converter | Raw JSON, query binding, `EXPLAIN`. |
| SQL++ finds V2 but misses V1 | Path `sku` replaced `sku.value` | Audit `TYPE(sku)`, transitional query, and V1/V2 indexes. |
| Old index becomes ineffective after deploy | Index expression no longer matches new stored shape | Inspect DDL, `EXPLAIN`, selectivity. |
| Enum query drops part of data | `"PAID"` vs. `"paid"` | Summarize via `GROUP BY status`. |
| Monetary range query returns wrong results | String amounts compared lexicographically | Check JSON types, scales, numeric fields. |
| Date query orders inaccurately | ISO strings lack uniform time zone/precision | Audit formats and consider epoch milliseconds. |
| Alias-filtered query misses old records | `_class` used to store FQCN | Count type hints and check migration. |
| SQL++ misses freshly written record | GSI visibility / scan consistency | KV get by ID, query consistency, index state. |
| Derived query works, raw SDK query fails | Raw query bypasses Spring converters | Bind JSON-compatible parameter values explicitly. |
| Unrelated properties of same type change unexpectedly | Global converter applies by type | Test across entities; consider property converter/DTO. |
| Index filter misses `MISSING` records | Index rules for absent leading keys / `NULL` | Audit with explicit query vs. full dataset. |
| Migration causes write conflicts | Backfill lacks CAS / conditional updates | Measure conflicts, conditional retry, reconcile. |
| Reactive test returns no documents | Publisher not executed or error swallowed | Verify subscription/completion/error signals. |
| Fast query produces undercounted reports | Silent undercount from mixed schemas | Compare V1/V2 counts, raw JSON, golden fixtures. |

## 22. Guided Practice

### Exercise 1 — Observing Custom Conversion at the Storage Layer

Create `SkuCode` and `ProductDocument`, and register writing/reading converters. Write an entity with the `MappingCouchbaseConverter` bean in memory and inspect `CouchbaseDocument.export()`. Confirm `sku` is a JSON string, not an object. Read back and verify `SkuCode`.

### Exercise 2 — Comparing Two SQL++ Queries and Indexes

Prepare two V1/V2 documents with the same SKU value but different IDs in a test collection. Run queries on `sku.value` and `sku` and record result sets. Create or use matching indexes, run `EXPLAIN`, and explain which index serves which records.

### Exercise 3 — Testing Parameter Binding

Define a repository finder method by `SkuCode` alongside a raw SQL++ query using a named parameter. Compare parameter types, written JSON bodies, and results. Avoid concatenating user input into query strings. If the two paths diverge, locate where parameter conversion differed.

### Exercise 4 — From Number to Decimal String

Prepare a document with `amount_minor = 1999`, then simulate a schema using `amount_decimal = "19.99"`. Write range queries for each schema and explain why string ordering cannot replace numeric ordering. Design fields/indexes that support amount filtering while preserving precision.

### Exercise 5 — Timestamps and Expression Indexes

Create uniform UTC ISO timestamps, then add records with differing offsets and precisions. Compare lexicographical queries against queries parsing to epoch. Inspect `EXPLAIN` when using `STR_TO_MILLIS` and expression indexes, noting discrepancies on non-standard inputs.

### Exercise 6 — Lossless Migration

Create a mixed V1/V2 dataset; write SQL++ counting `TYPE(sku)`, update transitional queries, and build a CAS/retry backfill. After migration, reconcile per-schema document counts, query results, plans, and latencies; test whether rolled-back V1 code can read V2 data.

### Self-Check Questions

1. Why do Spring Data custom converters not automatically rewrite SQL++ stored in code?
2. What is the difference between an index on `sku.value` and an index on `sku`?
3. Why does creating a V2 index not automatically enable a V2 query to find V1 documents?
4. Why is `read(write(entity))` insufficient to prove queries and indexes work?
5. How do derived queries and raw SDK queries differ in parameter conversion?
6. Why does syntactically valid parameter binding not guarantee the right JSON type?
7. Is string comparison of `"100"` vs. `"20"` the same as numeric comparison?
8. When does a `Money → String` converter lose the ability to query amount/currency directly?
9. Why do ISO timestamp strings require uniform time zone, format, and precision for ordered queries?
10. How does `STR_TO_MILLIS` in a predicate affect plain indexes?
11. By what criteria is an expression index selected?
12. Does a partial index with `status = "PAID"` still match after changing codes to `"paid"`?
13. Why does a document with `sku = NULL` differ from one with `sku IS MISSING`?
14. Why must array indexes change when converting an object array to a string array?
15. How does GSI consistency differ from conversion correctness?
16. Why can an application rollback fail after a new writer emits a new schema?
17. Do CAS and transactions fix incorrect JSON representations?
18. Which metrics should you monitor to catch silent query undercounts?
19. Why can a type-wide converter alter multiple entities at once?
20. When must a migration keep both V1 and V2 queries/indexes active simultaneously?

## 23. References

- [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entity mapping, JSON fields, type metadata, and conversions.
- [Spring Data Couchbase — Custom Conversions](https://docs.spring.io/spring-data/couchbase/reference/data-commons/custom-conversions.html): registering converters and typed read/write conversion.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repositories.html): repository methods and querying.
- [Couchbase Server — SQL++ CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html): index definitions and expression indexes.
- [Couchbase Server — SQL++ EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): inspecting query plans.
- [Couchbase Server — SQL++ Array Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing-arrays.html): creating and using array indexes.
- [Couchbase Server — SQL++ Date Functions](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datefun.html): handling string/epoch timestamps.
- [Couchbase Server — SQL++ Data Types](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/datatypes.html): number/string/object, `NULL`, and `MISSING`.
- [Couchbase Java SDK — Query](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): parameter binding, scan consistency, and SQL++.
- [Spring Data Commons — Object Mapping](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): metadata and persistent entity instantiation.

> **Conclusion:** Custom converters change **stored JSON values**; SQL++ and GSI operate on those JSON values, types, and paths. Whenever changing conversions, check in order: **Java entity → converter → JSON body → query predicates/parameters → index expressions/`EXPLAIN` → historical data and other clients**. A single successful `save` is never enough to prove queries are right or reports omit no records.
