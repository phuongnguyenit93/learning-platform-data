# Data Mutation Queries and Choosing RETURNING Results in Couchbase SQL++

> **Goal:** Write and read SQL++ document mutation statements (`INSERT`, `UPSERT`, `UPDATE`, `DELETE`, and know when to consider `MERGE`); choose `RETURNING` to return fields, document IDs, or mapping data; understand `#{#n1ql.delete}` and `#{#n1ql.returning}` in Spring Data Couchbase; and control target scope, permissions, CAS/TTL, indexes, transactions, and risks of bulk operations.

In the **SPRING_DATA_COUCHBASE** module, the data layer commonly uses Spring Data Repositories and `CouchbaseTemplate` to save/read documents by ID. When the ID is known, the **Key/Value (KV)** path suits single-document operations and supports mechanisms like CAS. However, applications may also need to **modify or delete multiple documents matching JSON conditions**—such as disabling every product in a category. For that, Couchbase **SQL++** provides data manipulation statements (Data Manipulation Language — DML).

SQL++ was formerly named **N1QL**; thus, **Spring Expression Language (SpEL)** helpers for `@Query` in Spring Data Couchbase still bear the `#n1ql` name. SQL++ executes on the Query Service, while `#{#n1ql.delete}` and `#{#n1ql.returning}` are **resolved by Spring Data** before sending the statement.

**Core point:** DML mutates data, whereas `RETURNING` **determines what the statement returns**, not whether the mutation is safe. A `DELETE` with `RETURNING` that forgets `WHERE` can still wipe every document in the keyspace.

| Statement | Primary Effect | Example Scenario | What Is `RETURNING` Used For? |
| --- | --- | --- | --- |
| `INSERT` | Creates a document with a new key; does not overwrite existing keys | Create a new SKU | Retrieve newly created ID and values |
| `UPSERT` | Creates or replaces a document by key | Sync snapshot by ID | Confirm data after upsert |
| `UPDATE` | Modifies fields of documents matching conditions | Change prices, mark inactive | Retrieve fields/metadata after update |
| `DELETE` | Deletes documents matching conditions | Clean up authorized removable records | Return info about deleted documents |
| `MERGE` | Combines insert/update/delete logic by matching source and target | Synchronize multiple records | Return results per supported version/syntax |

## 1. Data Model, Keyspace, and Safety Scope

Suppose an e-commerce application manages:

| Component | Illustrative Value |
| --- | --- |
| Bucket | `catalog` |
| Scope | `commerce` |
| Collection | `products` |
| Full keyspace | `catalog.commerce.products` |
| Spring Data entity | `Product` |
| Repository | `ProductRepository` |

Create three sample documents using a write path **compatible with Spring Data converters**. To keep the illustrative SQL++ type-filter queries easy to follow, bodies show discriminator `_class` as `catalog-product`. This is only an example of a type-alias configuration; actual type fields and values must be verified against your project.

**Document ID: `product::KB-101`**

```json
{
  "_class": "catalog-product",
  "sku": "KB-101",
  "category": "keyboard",
  "name": "TKL Mechanical Keyboard",
  "price": 1450000,
  "stock": 10,
  "active": true,
  "tenantId": "shop-a"
}
```

**Document ID: `product::KB-202`**

```json
{
  "_class": "catalog-product",
  "sku": "KB-202",
  "category": "keyboard",
  "name": "Wireless Keyboard",
  "price": 1950000,
  "stock": 3,
  "active": true,
  "tenantId": "shop-a"
}
```

**Document ID: `product::MS-301`**

```json
{
  "_class": "catalog-product",
  "sku": "MS-301",
  "category": "mouse",
  "name": "Office Mouse",
  "price": 420000,
  "stock": 0,
  "active": false,
  "tenantId": "shop-b"
}
```

Examples also assume the collection may contain other entities such as `Promotion` or legacy documents missing discriminators. Hence, all DML statements below explicitly bound **keyspace, document type, tenant, and business conditions**, rather than assuming every JSON document in the collection is a `Product`.

Java entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@TypeAlias("catalog-product")
@Scope("commerce")
@Collection("products")
public class Product {
    @Id
    private String id;

    @Version
    private long version;

    private String sku;
    private String category;
    private String name;
    private Long price;
    private Integer stock;
    private Boolean active;
    private String tenantId;

    public Product() {}

    // Getters/setters or constructors per application convention.
}
```

Bucket `catalog` is selected in Spring Data configuration. `@Id` represents **the document key**, not necessarily an `id` body field; `@Version` can use CAS for optimistic locking. When running direct SQL++ mutations, you **do not automatically go through `repository.save`'s callbacks, converters, or version checks**.

### Two Principles Before Running Any DML Statement

1. **Verify the target document set:** run a preview `SELECT` with matching `FROM` and `WHERE` first, checking IDs, type discriminator, tenant, and expected row count.
2. **Define the result contract:** do you need to know how many documents changed, IDs for auditing, post-update values, or the deleted entity? Choose `RETURNING` and Java types explicitly instead of assuming every DML always returns `Product`.

> The `INSERT/UPDATE/DELETE` queries in this lesson **mutate real data if executed**. Practice only on dedicated lab buckets/collections or test environments; never paste them straight into production.

## 2. `INSERT`: Creating a New Document With a Unique ID

To add a product with document key `product::HS-401`:

```sql
INSERT INTO `catalog`.`commerce`.`products` (KEY, VALUE)
VALUES (
  "product::HS-401",
  {
    "_class": "catalog-product",
    "sku": "HS-401",
    "category": "headset",
    "name": "Wired Headset",
    "price": 850000,
    "stock": 6,
    "active": true,
    "tenantId": "shop-a"
  }
)
RETURNING META().id AS documentId, sku, category, price;
```

When the ID does not yet exist, this creates one document and returns a row containing `documentId`, `sku`, `category`, and `price`. `META().id` is **the Couchbase-managed ID**, not an arbitrary field inside the JSON body.

**`INSERT` never overwrites an existing document with the same key.** If you run it again with key `product::HS-401` while the document exists, the operation fails with a duplicate key error instead of updating like `UPSERT`.

### Returning Minimal Necessary Output

```sql
INSERT INTO `catalog`.`commerce`.`products` (KEY, VALUE)
VALUES (
  "product::HS-402",
  {
    "_class": "catalog-product",
    "sku": "HS-402",
    "category": "headset",
    "name": "Wireless Headset",
    "price": 1250000,
    "stock": 8,
    "active": true,
    "tenantId": "shop-a"
  }
)
RETURNING META().id AS documentId;
```

When an API only needs to confirm the document key, returning the entire body increases payload size without adding business value.

### Do Not Confuse SQL++ `INSERT` With `repository.save`

`repository.save(product)` uses Spring Data's mapping mechanism. Hand-written `INSERT` must supply **the exact stored JSON fields**, including any type discriminator needed when reading back via Repositories. If `@Field` renames properties, SQL++ `INSERT` does not automatically know the corresponding Java names.

When adding a single document with a known ID, the Key/Value or Repository API is usually easier to control. SQL++ `INSERT` is useful in workflows constructing documents from queries or conditional bulk imports.

## 3. `UPSERT`: Inserting or Replacing a Document

`UPSERT` combines insert and replace behavior for a document key:

```sql
UPSERT INTO `catalog`.`commerce`.`products` (KEY, VALUE)
VALUES (
  "product::KB-202",
  {
    "_class": "catalog-product",
    "sku": "KB-202",
    "category": "keyboard",
    "name": "Wireless Keyboard New Edition",
    "price": 1890000,
    "stock": 5,
    "active": true,
    "tenantId": "shop-a"
  }
)
RETURNING META().id AS documentId, name, price, stock;
```

If the key already exists, `UPSERT` writes **a brand-new document value** rather than patching only the fields mentioned. Consequently, if the new body omits `tenantId`, `category`, or the discriminator, those fields disappear from the document afterward.

| Scenario | `INSERT` | `UPSERT` |
| --- | --- | --- |
| Key does not exist | Creates new document | Creates new document |
| Key already exists | Duplicate key error | Replaces document value |
| Need to preserve unmentioned fields | Not applicable | **Do not assume they are preserved** |
| Want to change a single field on an existing document | Unsuitable | Careful since it replaces the body; consider `UPDATE` or KV sub-document |

**Distinguish UPSERT from CAS-checked updates:** SQL++ UPSERT does not automatically use Spring Data's `@Version` to guard against overwriting stale reads. If business logic prohibits concurrent overwrites, use an appropriate version check or transaction mechanism; never swap `INSERT` to `UPSERT` just to silence duplicate-key errors.

## 4. `UPDATE`: Modifying Fields Matching JSON Conditions

`UPDATE` modifies fields on existing documents. For example, applying a 5% discount to active keyboard products belonging to tenant `shop-a`:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
SET p.price = ROUND(p.price * 0.95)
WHERE p._class = "catalog-product"
  AND p.tenantId = "shop-a"
  AND p.category = "keyboard"
  AND p.active = true
  AND ISNUMBER(p.price)
RETURNING META(p).id AS documentId,
          p.sku AS sku,
          p.price AS newPrice;
```

Run against **the original dataset** (prior to mutations in other sections), KB-101 and KB-202 are updated. Discounted prices become 1,377,500 and 1,852,500 VND respectively. Checking `ISNUMBER(p.price)` avoids arithmetic on documents where price is `NULL`, `MISSING`, or non-numeric.

**Each DML example in this lesson should be run independently against restored sample data**, unless a practice exercise asks for sequential execution. If `UPSERT` from Section 3 ran earlier, the numbers in the calculation above will differ.

### `SET`, `UNSET`, and the `NULL/MISSING` Difference

Suppose `KB-101` has a `promotionCode` field to remove:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-101"
UNSET p.promotionCode
RETURNING META(p).id AS documentId,
          p.promotionCode AS promotionCode;
```

`UNSET` removes the field from the JSON body: `p.promotionCode` becomes **MISSING**. Since projected `MISSING` values may be omitted from JSON rows, only `documentId` remains in the output. Using `SET p.promotionCode = NULL` keeps the field present holding JSON null. These two operations carry different semantics.

To set a value explicitly:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-101"
SET p.active = false
WHERE p._class = "catalog-product"
  AND p.tenantId = "shop-a"
RETURNING META(p).id AS documentId,
          p.active AS isActive;
```

Here `USE KEYS` narrows update candidates to one known document ID; `WHERE` preserves type and tenant checks. **Never drop permission/tenant checks just because a statement has `USE KEYS`.**

### Updating Nested Fields

Suppose a product contains:

```json
{
  "specs": {
    "connection": "wired",
    "layout": "TKL"
  }
}
```

When parent field `specs` exists as an object, SQL++ can update a nested field:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-101"
SET p.specs.connection = "wireless"
WHERE p._class = "catalog-product"
  AND ISOBJECT(p.specs)
RETURNING p.sku AS sku,
          p.specs.connection AS connection;
```

If `specs` might be `NULL/MISSING` or wrong-typed, define an object initialization rule before assigning nested fields. Never assume all JSON documents share the exact same shape.

### Updating Inventory: Guard Conditions Are Not a Full Transaction

A business example:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-101"
SET p.stock = p.stock - 2
WHERE p._class = "catalog-product"
  AND p.tenantId = "shop-a"
  AND ISNUMBER(p.stock)
  AND p.stock >= 2
RETURNING META(p).id AS documentId,
          p.stock AS remainingStock;
```

Against the original data, the returned row has `remainingStock = 8`. If no document satisfies the conditions, `RETURNING` produces no row for that document. However, **do not treat this single predicate as a complete order-processing transaction**, especially when stock updates tie into orders, payments, and high concurrency. Evaluate transactions or KV operations with CAS, retries, and idempotency across the full workflow.

### Why Is Omitting `WHERE` So Dangerous?

```sql
-- DANGEROUS EXAMPLE, DO NOT RUN:
UPDATE `catalog`.`commerce`.`products` AS p
SET p.active = false
RETURNING META(p).id;
```

Without `WHERE` or `USE KEYS`, the statement can update **every document in the keyspace**. A small `LIMIT` only caps how many documents are affected in one execution, **not which documents are selected**; never rely on `LIMIT` without key/type/tenant filters to pick the right targets.

## 5. `DELETE`: Controlled Deletion and Returning Deleted Data

`DELETE` removes documents from a keyspace. To delete one specific authorized document:

```sql
DELETE FROM `catalog`.`commerce`.`products` AS p
USE KEYS "product::MS-301"
WHERE p._class = "catalog-product"
  AND p.tenantId = "shop-b"
  AND p.active = false
RETURNING META(p).id AS documentId,
          p.sku AS sku,
          p.category AS category;
```

Run independently against the original data, only `product::MS-301` matches. `RETURNING` provides the ID, SKU, and category of **the deleted document** so the app knows the outcome or can log an audit entry.

**Do not mistake `DELETE ... RETURNING` for "re-reading the document".** The document has already been removed from the collection; the `RETURNING` row is merely output from the operation, not proof that the object still exists for further updates.

### Filtered Deletes: Always Separate a Preview Step

Before bulk-deleting discontinued products, inspect candidate keys:

```sql
SELECT META(p).id AS documentId,
       p.sku,
       p.tenantId
FROM `catalog`.`commerce`.`products` AS p
WHERE p._class = "catalog-product"
  AND p.tenantId = "shop-b"
  AND p.active = false;
```

Only after verifying the IDs, permissions, and rollback plan should you run the DML with identical conditions:

```sql
DELETE FROM `catalog`.`commerce`.`products` AS p
WHERE p._class = "catalog-product"
  AND p.tenantId = "shop-b"
  AND p.active = false
RETURNING META(p).id AS documentId, p.sku AS sku;
```

**Previewing with `SELECT` does not lock the document set.** Between `SELECT` and `DELETE`, documents may be added, edited, or deleted. If business logic requires the candidate set not to shift, use an appropriate synchronization/transaction strategy or re-verify conditions and versions rather than treating two separate statements as an immutable snapshot.

### `AND/OR` Precedence Bugs Can Bypass Tenant Filters

The following can delete outside the intended scope:

```sql
-- ANTI-PATTERN EXAMPLE, DO NOT RUN:
DELETE FROM `catalog`.`commerce`.`products` AS p
WHERE p.tenantId = "shop-a" AND p.active = false
   OR p.stock = 0;
```

Because `AND` binds tighter than `OR`, `p.stock = 0` can match **regardless of tenant `shop-a`**. Parenthesize properly:

```sql
DELETE FROM `catalog`.`commerce`.`products` AS p
WHERE p._class = "catalog-product"
  AND p.tenantId = "shop-a"
  AND (p.active = false OR p.stock = 0)
RETURNING META(p).id AS documentId;
```

Even this corrected query **must only run if business rules genuinely allow deleting those products**. Using `RETURNING` to inspect aftermath does not replace reviewing `WHERE` before execution.

### Delete by ID or by Condition?

When the ID is known and one document must be deleted, `repository.deleteById(id)` or KV remove is usually simpler, optionally combined with CAS if supported by your API/version. SQL++ `DELETE` fits better when deleting **by filter predicates** or using `RETURNING` output for reports/auditing. Both paths must enforce tenant and permission policies consistently.

## 6. `RETURNING`: Choosing the Output Shape

SQL++ allows placing `RETURNING` **after mutation clauses** to return results for the affected documents. Its semantics resemble `SELECT` projections, except **the data source is the executed DML operation**.

| Option | Result Shape | When Appropriate? |
| --- | --- | --- |
| No `RETURNING` | No DML data rows returned | Only care about success/failure or mutation counts from metrics |
| `RETURNING *` | Document fields per projection engine, possibly wrapped under keyspace alias | Lab debugging or needing the full body |
| `RETURNING META().id AS documentId` | Object rows containing only ID | Auditing affected document keys |
| `RETURNING sku AS sku, price AS price` | Object rows with explicit fields | Returning lightweight DTO responses |
| `RETURNING RAW META().id` | Each row is a single ID scalar | Flows needing only a list of IDs |
| `#{#n1ql.returning}` in Spring Data | `RETURNING` projection tailored for entity mapping | `@Query` deleting and returning mapper-compatible entities |

### `RETURNING *` vs. `RETURNING p.sku, p.price`

Example updating a single document:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-101"
SET p.active = false
RETURNING *;
```

`RETURNING *` can return an object containing the whole document wrapped under the keyspace/alias, similar to `SELECT *`. Do not assume it matches a Java DTO structure or exposes document ID as `id`.

An explicit field projection:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-101"
SET p.active = false
RETURNING META(p).id AS documentId,
          p.sku AS sku,
          p.active AS active;
```

Business result from original data:

```json
[
  {
    "documentId": "product::KB-101",
    "sku": "KB-101",
    "active": false
  }
]
```

This is an **illustrative shape** of the result array, omitting Query Service envelope metadata such as `requestId` and metrics, and does not imply an actual live query execution.

### `RETURNING RAW` for Scalar Results

If you only need the IDs of updated documents:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-101"
SET p.active = false
RETURNING RAW META(p).id;
```

Returned rows are **ID strings**, not objects with a `documentId` key. Therefore, Java code must use a scalar result decoder; do not attempt `rowsAsObject()` on a `RETURNING RAW` query.

### Does `RETURNING` Behave Identically Across `INSERT`, `UPDATE`, and `DELETE`?

Not entirely:

| Statement | Data Described by `RETURNING` | Notes |
| --- | --- | --- |
| `INSERT` | Document just inserted into keyspace | Can return newly created ID |
| `UPSERT` | Document created/replaced by key | May have overwritten the entire old body |
| `UPDATE` | Document after applying changes | Does not automatically return both "before" and "after" |
| `DELETE` | Document data from the delete operation | Document no longer exists in keyspace after successful delete |
| `MERGE` | Results of DML actions executed by the statement | Inspect specific action branches and actual query |

An `UPDATE ... RETURNING p.price` returns the post-update price, **not the old price**. If auditing requires both before and after prices, implement a dedicated audit/changelog mechanism or transaction/CDC workflow. Never assume from `RETURNING` that Couchbase automatically retains document history.

### `RETURNING` Is Not a Success Condition

The Query Service executes DML and returns status metadata. If no document matches, the result array can be empty. A valid `DELETE` that deletes **0 documents** can still succeed at execution level.

Conversely, without `RETURNING`, returned data rows can be empty **even when documents were modified**. To observe mutation counts, rely on query metrics if enabled and supported by your SDK, or design an explicit return contract—never use `rowsAsObject()` length on a statement lacking `RETURNING` as a mutation count.

### Limiting Returned Payload Size

`RETURNING *` can produce huge payloads across hundreds of thousands of documents and leak internal fields into logs/APIs. Return only genuinely needed fields such as ID, SKU, and new status. When deletion audit trails are required, use a durable auditing workflow with proper access and retention policies instead of relying solely on a DML response that could be lost on client network errors.

## 7. `MERGE`: Option When Mutating From Another Data Source

`MERGE` combines **source** and **target** data and executes actions based on matching rules. In modern SQL++, `MERGE` supports `WHEN MATCHED` and `WHEN NOT MATCHED` clauses to update/insert/delete per branch.

Illustrative example showing only an **update** branch from a small source array:

```sql
MERGE INTO `catalog`.`commerce`.`products` AS p
USING [
  { "documentId": "product::KB-101", "nextPrice": 1490000 },
  { "documentId": "product::KB-202", "nextPrice": 1790000 }
] AS src
ON META(p).id = src.documentId
   AND p._class = "catalog-product"
   AND p.tenantId = "shop-a"
WHEN MATCHED THEN
  UPDATE SET p.price = src.nextPrice
RETURNING META(p).id AS documentId, p.price AS newPrice;
```

This example follows the **ANSI MERGE** form; join strategy and target indexes affect execution conditions and performance. When you do not need multi-source matching or multi-action branching, standard `UPDATE` is usually easier to verify.

**Do not confuse `MERGE` with `UPSERT`:** `UPSERT` acts directly by document key and new body; `MERGE` joins a source with a target on predicates and can pick distinct actions. When transferring data across collections, consider key generation, type discriminators, TTL, and fields absent from projections.

### Caution With `MERGE ... RETURNING`

`RETURNING` output may contain rows from different action branches; if an API must distinguish "inserted" from "updated", define explicitly how the action type is derived or recorded. Never assume `RETURNING` automatically includes a standard `action` field unless SQL++ emits one.

For large merges, prepare indexes and permissions on both **source** and **target**, check `EXPLAIN`, and evaluate concurrency/transaction conditions. Test on a lab collection with known document counts first.

## 8. Spring Data Couchbase: `#{#n1ql.delete}` and `#{#n1ql.returning}`

Spring Data Couchbase provides two SpEL variables for `@Query` deletions:

| SpEL Expression | Purpose | Differs From |
| --- | --- | --- |
| `#{#n1ql.delete}` | Generates `DELETE FROM ...` for the Repository's entity/keyspace | `#{#n1ql.selectEntity}` which is for `SELECT/FROM` |
| `#{#n1ql.returning}` | Generates `RETURNING` clause with fields and metadata for entity mapping | `RETURNING sku, price` which is a custom projection |
| `#{#n1ql.filter}` | Filters by the entity's type discriminator | Business/permission `WHERE tenantId = ...` |

Spring Data Couchbase documentation shows an example like:

```java
@Query("#{#n1ql.delete} WHERE #{#n1ql.filter} "
     + "AND username = $1 #{#n1ql.returning}")
UserInfo removeUser(String username);
```

On our illustrative `Product` entity, a Repository method can be declared as:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    @Query("#{#n1ql.delete} WHERE #{#n1ql.filter} "
         + "AND META().id = $id "
         + "AND tenantId = $tenantId "
         + "#{#n1ql.returning}")
    Product deleteAndReturnForTenant(
        @Param("id") String documentId,
        @Param("tenantId") String trustedTenantId
    );
}
```

Service invocation example:

```java
Product deleted = productRepository.deleteAndReturnForTenant(
    "product::MS-301", "shop-b"
);
```

With matching discriminator and tenant, the goal is to **delete exactly one document** and obtain a result row carrying enough data for Spring Data to hydrate `Product`. However, **return types and empty-result behavior must be tested against your active Spring Data version**; examples here do not replace integration tests.

### Explaining Each Piece

```text
#{#n1ql.delete}    WHERE  #{#n1ql.filter}
      |                         |
  DELETE FROM                type discriminator
      |
      +-- AND META().id = $id AND tenantId = $tenantId
                                     |
                             business/permission condition

#{#n1ql.returning}
      |
  RETURNING full projection for entity mapping
```

**Do not prepend `DELETE FROM` before `#{#n1ql.delete}`**; that variable already generates the delete prefix. **Do not prepend `RETURNING` before `#{#n1ql.returning}`**; it already generates the RETURNING clause. A statement must have only one `WHERE` clause combining predicates.

### Why Use `#n1ql.returning` Instead of `RETURNING *`?

Spring Data has its own mapping contract for ID/CAS. `RETURNING *` can wrap JSON under an alias and omit metadata aliases with the exact names converters expect. `#n1ql.returning` is defined by Spring Data to generate **the right projection when hydrating returned entities from a delete statement**.

Do not hardcode an alias list copied from another parser version. If your goal is solely ID and SKU for auditing, the SDK API with `RETURNING META().id AS documentId, sku AS sku` can be clearer than reconstructing the entire deleted entity.

### Deleting Does Not Mean the Returned Entity Can Simply Be Saved Back

The `deleted` object above is a **snapshot of data returned from the deletion**, not an entity still existing in the database. Passing it to `repository.save(deleted)` afterward will insert/update according to repository and CAS semantics, not serve as a default "safe undo".

If undo functionality is needed, design it explicitly: controlled audit copies, permission policies, TTL, and idempotent recovery workflows. Never rely on an in-memory returned object as durable backup.

### Can `@Query UPDATE` Be Used With Entities Just Like `SELECT`?

SQL++ supports `UPDATE` and `RETURNING`, yet Spring Data Couchbase **should not be assumed to automatically handle mapping, callbacks, optimistic locking, and return types on hand-written `@Query UPDATE` statements the same way `repository.save` does**. DML syntax and support in Repositories depend on version.

For complex conditional updates needing custom DTO outputs, use `CouchbaseTemplate`/Couchbase Java SDK via supported APIs or an integration-tested custom repository. When updating a single entity while preserving `@Version`, `findById`, mutating the object, and calling `save` with optimistic locking usually provides a clearer contract.

### Avoid Confusing With JPA's `@Modifying`

This module's SQL++ examples use:

```java
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;
```

Do not copy `@Modifying` annotations or `:name` parameter syntax directly from Spring Data JPA assuming Couchbase behaves identically. In Spring Data Couchbase, the `#n1ql.delete` and `#n1ql.returning` pattern is explicitly documented in the Repository guide.

## 9. Couchbase Java SDK: Executing DML and Reading `RETURNING` Rows

When you need full control over SQL++ mutations and DTO results, the Couchbase Java SDK provides `Cluster.query(...)`. The example below updates price for a known ID and returns the ID and new price:

```java
import java.util.ArrayList;
import java.util.List;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public class ProductPriceMutationService {
    private final Cluster cluster;

    public ProductPriceMutationService(Cluster cluster) {
        this.cluster = cluster;
    }

    public record PriceUpdate(String documentId, Long price) {}

    public List<PriceUpdate> updatePrice(
            String documentId,
            String authorizedTenantId,
            long price) {

        if (price < 0) {
            throw new IllegalArgumentException("Price must be >= 0");
        }

        String sql = """
            UPDATE `catalog`.`commerce`.`products` AS p
            USE KEYS $documentId
            SET p.price = $price
            WHERE p._class = "catalog-product"
              AND p.tenantId = $tenantId
            RETURNING META(p).id AS documentId,
                      p.price AS price
            """;

        JsonObject parameters = JsonObject.create()
            .put("documentId", documentId)
            .put("tenantId", authorizedTenantId)
            .put("price", price);

        QueryResult result = cluster.query(
            sql,
            queryOptions().parameters(parameters)
        );

        List<PriceUpdate> updated = new ArrayList<>();
        for (JsonObject row : result.rowsAsObject()) {
            updated.add(new PriceUpdate(
                row.getString("documentId"),
                row.getLong("price")
            ));
        }
        return updated;
    }
}
```

This example uses Java 17+ (`record`, text blocks). `Cluster` should be configured and reused across the application's lifecycle. `authorizedTenantId` **must come from an authenticated security context**, never trusted blindly from a tenant parameter sent by an HTTP caller.

### Why Use Binding Instead of String Concatenation?

`$documentId`, `$tenantId`, and `$price` are **SQL++ value placeholders** bound by the SDK from `JsonObject`. They cannot substitute collection or field names. Never concatenate `documentId` or `tenantId` into SQL++ strings with quotes; doing so invites escaping bugs and injection risks.

The keyspace path `catalog.commerce.products` is **application-controlled syntax**. If configuration must choose among collections, pick from a trusted identifier set and enforce authorization rather than trying to use a `$collection` placeholder in `FROM`.

### Result Contract of the Example

- Returns **one `PriceUpdate` item** when exactly one document matches ID, type, and tenant.
- Returns **an empty list** if no document matches—such as a wrong ID or unauthorized tenant; the app decides how to translate that into an HTTP/service response.
- On permission, index, binding, or timeout errors, the SDK throws an exception; **never equate exceptions with empty results**.
- Even with `RETURNING`, the SDK does not automatically persist a durable audit log.

### The `RETURNING RAW` Case

```sql
DELETE FROM `catalog`.`commerce`.`products` AS p
USE KEYS "product::MS-301"
WHERE p.tenantId = "shop-b"
RETURNING RAW META(p).id;
```

Each returned row is a scalar, so do not parse it with `rowsAsObject()` like the `PriceUpdate` example above. When designing APIs, pick **aliased object rows** if you want `JsonObject` and multi-field DTO mapping; pick `RAW` when clients genuinely want simple scalar values.

### Without `RETURNING`

`QueryResult` still holds query metadata and can include metrics when requested. If you only need mutation counts, rely on query metrics per your SDK API/version rather than checking `result.rowsAsObject().size()` on a DML statement without `RETURNING`—where row count can be 0 despite successful mutations.

## 10. Type Discriminator, Tenant, and Permissions on DML Statements

A single collection can hold multiple entity types. While `ProductRepository` uses `#{#n1ql.filter}` to restrict `Product` in `SELECT`, a **hand-written SQL++ `UPDATE`/`DELETE` through the SDK** does not get that condition added automatically.

Fully controlled example:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
SET p.active = false
WHERE p._class = "catalog-product"
  AND p.tenantId = "shop-a"
  AND p.category = "keyboard"
  AND p.active = true
RETURNING META(p).id AS documentId;
```

In this lab, alias `catalog-product` assumes our described mapping. In real applications, type key and alias must match **how Spring Data converters actually persist data**, never hardcoded from an example if your configuration differs.

### Authorization Must Be Enforced on Both Read and Write Paths

A query with `tenantId = $tenantId` is unsafe if the tenant argument is taken unverified from the client. The service must pull tenant from an authorized token/session/security context and verify the caller's role permits **mutating** data.

Never treat `#{#n1ql.filter}` as an authorization policy: it only handles **entity type**. Even a `@Query` returning valid `Product` instances can expose another tenant's documents if a tenant predicate is missing.

### Couchbase RBAC for DML

Couchbase Query Service checks permissions by operation and keyspace:

| Scenario | Permission Group to Evaluate |
| --- | --- |
| `INSERT` | Query Insert on target |
| `UPSERT` | Query Insert and Query Update on target |
| `UPDATE` | Query Update on target |
| `DELETE` | Query Delete on target |
| `MERGE` | Query Select on source; appropriate Insert/Update/Delete on target |
| DML with `RETURNING` | May additionally require Query Select on keyspaces read in `RETURNING` |

This summarizes Couchbase documentation; exact permissions also depend on branches, subqueries, and accessed resources. A user permitted to update documents **does not necessarily have permission to read contents via RETURNING**. Never use an admin account to bypass permission errors in production; grant least-privilege roles per business needs.

### Hard Delete or Soft Delete?

Many systems require preserving business history, so consider **soft delete** using an `active` or `deletedAt` field:

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-202"
SET p.active = false
WHERE p._class = "catalog-product"
  AND p.tenantId = "shop-a"
RETURNING META(p).id AS documentId, p.active AS active;
```

Soft delete requires every read query to exclude marked documents or restrict historical views to authorized roles. Hard delete may be necessary for data retention/compliance policies, paired with proper auditing and operational approvals.

## 11. Indexes, `EXPLAIN`, and Impact of Bulk Mutations

For `UPDATE` or `DELETE` filtering by JSON attributes, the Query Service must locate target documents. A matching secondary index avoids overly broad scans:

```sql
CREATE INDEX idx_products_tenant_type_category_active
ON `catalog`.`commerce`.`products`(
  tenantId, _class, category, active
);
```

This is a **candidate index** for the example filter. Optimal key ordering depends on selectivity, range predicates, `ORDER BY` in read queries, and real data statistics. Indexes belong to a specific **collection**, not every collection in the bucket.

### Inspecting the Plan Before Writing

You can run:

```sql
EXPLAIN
UPDATE `catalog`.`commerce`.`products` AS p
SET p.active = false
WHERE p.tenantId = "shop-a"
  AND p._class = "catalog-product"
  AND p.category = "keyboard"
  AND p.active = true
RETURNING META(p).id AS documentId;
```

`EXPLAIN` is for analyzing plans, **not for executing real mutations**. It helps detect missing indexes, broad scans, and `Fetch` stages. Afterward, run an equivalent `SELECT` to inspect expected IDs before executing DML.

### `USE KEYS` Differs From Index-Based Filtering

`UPDATE/DELETE ... USE KEYS ...` names target **document keys** directly, which is useful when the caller already knows IDs. It does not give SQL++ the exact CAS contract of the KV API; permissions, `WHERE` predicates, and concurrency still need attention.

When modifying one document by ID, consider `repository.save` or KV `mutateIn`/`replace` with CAS/expiry to avoid unnecessary Query Service hops. Across hundreds of thousands of documents by category, SQL++ DML can be the right tool, provided you **batch updates operationally**, monitor metrics, trim `RETURNING` payloads, and watch index impact.

### `LIMIT` Is Not a "Safe" Random Selector

SQL++ supports `LIMIT` on certain DML statements, yet without a deterministic selection of IDs, row limits can produce **non-repeatable mutation sets**. In particular, never replace `WHERE` with `UPDATE ... LIMIT 100` hoping to "safely edit just 100 right documents".

A clean batch workflow: query candidate IDs with clear filters and ordering; process each batch with permission/idempotency checks; track progress; and handle retries per contract. For high-risk changes, add version checks or transactions as appropriate.

## 12. CAS, TTL, Scan Consistency, and Transactions

These mechanisms **are not automatically handled by `RETURNING`**. They determine whether updates are safe and operationally sound.

### CAS and `@Version`

Couchbase CAS detects when a document was modified since it was last read. In Spring Data, `@Version` ties to CAS for **optimistic locking** when saving entities.

A typical single-document workflow:

```java
Product p = productRepository.findById("product::KB-101")
    .orElseThrow();

p.setPrice(1500000L);
productRepository.save(p);
```

Assuming the entity defines `setPrice`. If another thread modified the document, `save` with the stale version throws `OptimisticLockingFailureException`. Handle this by retrying—re-reading and re-applying business logic—rather than overwriting CAS manually.

**Direct SQL++ DML does not automatically apply `repository.save`'s `@Version` contract.** If CAS semantics are needed, design an explicit mechanism and test concurrency/transaction behavior. A simple SQL++ predicate `WHERE META(p).cas = $expectedCas` should not be assumed equivalent to KV compare-and-swap under every contention scenario without testing.

### TTL and Expiration Preservation Policies

Couchbase lets documents have a time-to-live. `INSERT/UPSERT` may need expiry metadata for short-lived data; `UPDATE` can affect whether expiration is preserved or reset depending on **preserve expiry** parameters, bucket/collection settings, and version.

**Never assume SQL++ updates always preserve existing TTL.** Before bulk-updating sessions, tokens, temporary jobs, or TTL-managed documents, check Query Service docs and preserve-expiry options. `RETURNING META(p).expiration` helps inspect expiry state where permitted, yet returning metadata does not preserve TTL by itself.

### Scan Consistency Does Not Equal Optimistic Locking

For index-backed queries, `NOT_BOUNDED` can read current index state without waiting for recent writes. `REQUEST_PLUS` waits for indexes to update before identifying candidate rows, increasing latency.

If step 1 runs a `SELECT` over an eventually consistent index and step 2 runs an `UPDATE`, enabling `REQUEST_PLUS` does not merge those two steps into **one transaction**. Another actor can still mutate the document between steps. Consistency governs query freshness, CAS governs document conflict detection, and transactions govern multi-operation atomicity/isolation—three distinct concerns.

### Transactions for Multi-Document Workflows

If placing an order must decrement inventory, create an Order, and update Payment/Reservation under a single invariant, evaluate **Couchbase transactions** and idempotent designs. A single `UPDATE ... RETURNING` cannot guarantee a multi-step business workflow succeeded end to end.

With retrying transactions, avoid triggering external side effects (sending emails, charging external payment gateways) without accounting for transaction retries. Use an outbox/idempotency pattern or platform-appropriate coordination.

### Reactive APIs

Spring Data Couchbase Reactive Repositories, `ReactiveCouchbaseTemplate`, or the reactive SDK alter **how results are programmed**, not the semantics of `DELETE/UPDATE/RETURNING`. High-throughput reactive mutations still require permission checks, indexes, scoped predicates, CAS/TTL awareness, and consistency decisions. Avoid calling `block()` carelessly inside WebFlux request pipelines.

## 13. Common Errors When Using DML and `RETURNING`

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `INSERT` reports duplicate key | Document ID already exists | Verify creation requirement; use `UPSERT` only if replacement is permitted |
| `UPSERT` drops `tenantId` or `_class` | Upsert body replaces the old document rather than patching a few fields | Send complete body or use `UPDATE`/KV mutate as appropriate |
| `UPDATE` modifies more documents than expected | Missing `WHERE`, wrong `AND/OR`, or missing tenant/type filter | Preview with `SELECT`, parenthesize `OR`, and bind all required predicates |
| `DELETE` succeeds yet returns 0 rows | No document matched predicates or `RETURNING` was omitted | Distinguish 0 mutations from unprojected rows; inspect query metrics |
| `RETURNING *` fails to map `Product` | JSON rows lack aliases/metadata expected by Spring Data | Use `#{#n1ql.returning}` for Repository delete patterns or DTO/SDK |
| `RETURNING RAW` breaks `rowsAsObject()` | Output consists of scalars, not JsonObjects | Use your SDK version's scalar-reading method |
| `@Query` ignores `#{#n1ql.delete}` | Wrong annotation import or incompatible API/version | Check Spring Data Couchbase Repository `@Query` and version docs |
| Statement with `RETURNING` fails with permission denied | Missing Query Select alongside Query Update/Delete | Grant minimal Query Select permission on read keyspaces |
| `DELETE` by `category` deletes `Promotion` too | Missing type discriminator filter in shared collection | Keep proper type predicate and verify real data |
| Workbench query edits a different keyspace than the app | Different bucket/scope/collection or query context | Use full three-level paths and compare actual SQL++ |
| DML runs slowly | Missing index, overly broad filter, heavy `RETURNING *` | Run `EXPLAIN`, optimize indexes, and narrow projections |
| After `UPDATE`, TTL disappears or resets | Preserve-expiry policy was not configured | Check preserve-expiry options and document expiration settings |
| Reading old Java entity later throws CAS conflict | DML modified document while Java object held old `@Version` | Reload entity / handle optimistic locking; never bypass CAS |
| Running `DELETE` twice only returns results once | First run deleted the document; second finds no match | Design idempotency and response status for delete operations |
| `MERGE` finds no target index | Source-target join conditions lack an efficient access path | Create index supporting join keys and inspect `EXPLAIN` |
| Parameters containing quotes cause SQL++ errors | Input was concatenated into query string instead of bound | Use `$1`/`$name` with `@Param` or SDK parameters |
| Wanted "old price and new price" but saw only new price | `RETURNING` does not emit before/after pairs by default | Build explicit auditing or controlled transaction workflow |

### Pre-Execution Checklist for Data-Mutating SQL++

1. **Right keyspace?** Confirm bucket, scope, and collection; avoid ambiguous shortened query contexts.
2. **Right authorized actor?** Derive tenant from authentication context, never from an untrusted request field.
3. **Right entity type?** Verify stored discriminators and check for legacy documents.
4. **Right ID set?** Run an equivalent `SELECT`, review sample rows and expected count, remembering the set can still change before DML runs.
5. **Right statement?** `INSERT` differs from `UPSERT`; `SET` differs from `UNSET`; hard `DELETE` differs from soft delete.
6. **Right output contract?** Choose `RETURNING` for scalar, DTO, or full entity; define zero-row handling.
7. **Right consistency?** Review CAS, retries, TTL, transactions, and read-after-write index lag.
8. **Right performance?** Inspect indexes, `EXPLAIN`, DML batch size, and projected fields.
9. **Audit/rollback plan ready?** For bulk deletes or updates, establish restore points, audit logs, and approvers.

## 14. Practice Exercises With Answers

Each exercise starts from **the three original documents** in Section 1, unaffected by DML from other exercises. Run on a separate test collection, never production data.

### Exercise 1 — Choose the `RETURNING` Projection Needed for an API

**Requirement:** Create a new product and return only its document ID. Write a sample `INSERT`.

```sql
INSERT INTO `catalog`.`commerce`.`products` (KEY, VALUE)
VALUES (
  "product::HS-501",
  {
    "_class": "catalog-product",
    "sku": "HS-501",
    "category": "headset",
    "name": "Studio Headset",
    "price": 1750000,
    "stock": 7,
    "active": true,
    "tenantId": "shop-a"
  }
)
RETURNING META().id AS documentId;
```

**Answer:** When the key does not exist yet, one row returns containing `documentId = "product::HS-501"`. Running again with the same ID causes `INSERT` to raise a duplicate-key error rather than updating.

### Exercise 2 — Distinguish `UPSERT` and `UPDATE`

**Scenario:** KB-101 already has `sku`, `category`, `price`, `stock`, `active`, and `tenantId`. The app only wants to change `price`.

**Answer:** Use `UPDATE` with `SET p.price = $newPrice` and ID/type/tenant conditions, or use an appropriate KV path since ID is known. Do not use `UPSERT` with a body containing only `{"price": 1500000}`, because all other document fields would be replaced/lost.

### Exercise 3 — Predict Output of `UPDATE ... RETURNING`

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-101"
SET p.stock = p.stock - 3
WHERE p.tenantId = "shop-a"
  AND p._class = "catalog-product"
  AND p.stock >= 3
RETURNING META(p).id AS documentId,
          p.stock AS stock;
```

**Answer:** KB-101's stock drops from 10 to 7; the returned row has `documentId = "product::KB-101"` and `stock = 7`. KB-202 and MS-301 are untouched because `USE KEYS` targets one ID. This is not a complete order-placement transaction.

### Exercise 4 — Fix a Delete Condition Bypassing Tenant

**Dangerous prompt:**

```sql
-- DO NOT RUN:
DELETE FROM `catalog`.`commerce`.`products` AS p
WHERE p.tenantId = "shop-a" AND p.active = false
   OR p.stock = 0;
```

**Fixed Answer:**

```sql
DELETE FROM `catalog`.`commerce`.`products` AS p
WHERE p._class = "catalog-product"
  AND p.tenantId = "shop-a"
  AND (p.active = false OR p.stock = 0)
RETURNING META(p).id AS documentId;
```

In the original dataset, no `shop-a` product is inactive or out of stock, so the deleted set is empty. MS-301 has `stock = 0`, yet it belongs to `shop-b` and is not deleted.

### Exercise 5 — Delete and Return Entity With Spring Data

**Requirement:** Declare a Repository method using `#n1ql.delete`, `#n1ql.filter`, and `#n1ql.returning` to delete by document ID for an authenticated tenant.

```java
@Query("#{#n1ql.delete} WHERE #{#n1ql.filter} "
     + "AND META().id = $id AND tenantId = $tenantId "
     + "#{#n1ql.returning}")
Product removeAndReturn(
    @Param("id") String id,
    @Param("tenantId") String trustedTenantId
);
```

**Answer:** `#n1ql.delete` emits `DELETE FROM`, `#n1ql.filter` filters entity type, `$id` and `$tenantId` are bound values, and `#n1ql.returning` emits the projection for entity mapping. Test against your active Spring Data version and derive tenant from security context.

### Exercise 6 — `RETURNING RAW` or `RETURNING ... AS ...`?

**Requirement:** One service needs only a list of deleted IDs; another API needs ID, SKU, and category for display.

**Answer:** The first service can use `RETURNING RAW META().id` and read scalar results. The second API should use `RETURNING META().id AS documentId, sku AS sku, category AS category` to receive object rows with explicit fields. Do not call `rowsAsObject()` on scalar output expecting a `documentId` key.

### Exercise 7 — Identify the Effect of Omitting `RETURNING`

```sql
UPDATE `catalog`.`commerce`.`products` AS p
USE KEYS "product::KB-202"
SET p.active = false
WHERE p.tenantId = "shop-a";
```

**Answer:** If the query succeeds, KB-202 is updated, yet the result row list has no `RETURNING` projection. Do not judge row list length to conclude 0 documents were modified; inspect query metadata/metrics or re-read the document in a test environment.

### Exercise 8 — Compute Post-Discount Prices

**Requirement:** Against the original data, discount active `shop-a` keyboards by 5% using `ROUND(price * 0.95)`.

**Answer:** KB-101: 1,450,000 → 1,377,500; KB-202: 1,950,000 → 1,852,500. MS-301 fails tenant/category/active checks. Running the same statement again on the discounted prices **discounts the new price by another 5%**; this operation is not idempotent. Guard with conditions, campaign flags, or versions to prevent unintended re-application.

### Exercise 9 — Updating a Document With TTL

**Requirement:** A document expires in 24 hours. Running `UPDATE` to change its price—can you assume its TTL remains unchanged?

**Answer:** Do not assume so. Check SQL++ preserve-expiry behavior and bucket/collection settings for your version, then test before/after mutation in a lab. `RETURNING META().expiration` helps observe expiration, yet does not automatically preserve the old TTL.

### Exercise 10 — Choose the API for Each Problem

| Scenario | Recommended Choice |
| --- | --- |
| Read then update a `Product` by ID, requiring optimistic locking | Repository/KV with CAS and `@Version` |
| Bulk-disable products by category/tenant | Controlled SQL++ `UPDATE ... WHERE ... RETURNING ...` |
| Delete a document and return the entity in a Repository | `@Query` with `#n1ql.delete` and `#n1ql.returning`, integration-tested |
| Sync a full-body snapshot by document key | `UPSERT` or KV upsert, only when full overwrite is intended |
| Sync data from another source with multi-branch actions | `MERGE` after designing matching keys and indexes |
| Purge millions of expired documents | Consider TTL and suitable lifecycle/batch processes rather than assuming one huge `DELETE` is best |

### Exercise 11 — Integration Test Scenario

On an isolated test collection, run this verification sequence:

1. Insert test data via Spring Data so real discriminators exist.
2. Read ID/CAS/expiration and initial document count prior to mutations.
3. Run `INSERT` with a new key, check `RETURNING` rows, and verify duplicate-key error handling.
4. Run `UPDATE USE KEYS` with `RETURNING` and compare before/after fields.
5. Compare `UNSET` (`IS MISSING`) against `SET ... = NULL`.
6. Run `DELETE` with type/tenant predicates, verify `RETURNING` output, and confirm the document is gone by ID.
7. Compare a DML statement without `RETURNING` against SDK metrics.
8. Test `#n1ql.delete`/`#n1ql.returning` through a Repository against your real mapping version.
9. Simulate concurrent updates to verify CAS/transactions; test documents with TTL.
10. Run `EXPLAIN` on DML and verify indexes on the target collection before and after adding conditions.

These steps are a **practice plan**, not test executions run during the writing of this article.

## 15. Self-Check Questions

1. **How does `INSERT` differ from `UPSERT`?** INSERT never overwrites existing keys; UPSERT creates or replaces by key.
2. **Can `UPDATE` remove a field?** Yes, using `UNSET`; this differs from `SET field = NULL`.
3. **Does `DELETE ... RETURNING` keep the document in Couchbase?** No; it only returns data from the deleted document.
4. **Is `RETURNING *` always suitable for mapping to a Spring Data entity?** No; row shape and metadata must match.
5. **Does `RETURNING RAW META().id` return a JsonObject?** No; each row is a scalar ID.
6. **Does `#n1ql.delete` generate the entire delete statement?** It generates the `DELETE FROM` portion for the entity; `WHERE` predicates must still be written properly.
7. **Does `#n1ql.returning` make a delete statement safe by itself?** No; it generates the return projection for entity mapping.
8. **Does a DML statement without RETURNING returning 0 rows mean no data changed?** No; check query metadata/metrics and statement contract.
9. **Why must tenant be checked?** Because type discriminators are not authorization and a collection can hold multiple tenants.
10. **Does `REQUEST_PLUS` automatically enforce optimistic locking?** No; it governs index freshness, not CAS or transactions.
11. **How does `MERGE` differ from `UPSERT`?** MERGE joins source and target on conditions and can pick multiple actions; UPSERT acts directly by key/value.
12. **Why is a 5% price reduction update not idempotent?** Running it repeatedly applies another reduction on the already reduced price.
13. **Can Query Select be required when adding `RETURNING`?** Yes; verify keyspace read permissions per Query Service documentation.
14. **Why can `UPDATE` alter TTL?** Preserve-expiry policies and expiration handling may not preserve TTL by default; verify explicitly.
15. **Does direct SQL++ DML invoke Spring Data entity callbacks?** Do not assume so; raw queries can bypass the mapper/Repository lifecycle.

## Official References

- [Couchbase SQL++ — INSERT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/insert.html): creating documents by key, `VALUES`, and `RETURNING`.
- [Couchbase SQL++ — UPSERT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/upsert.html): inserting or replacing documents.
- [Couchbase SQL++ — UPDATE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/update.html): `SET`, `UNSET`, `USE KEYS`, and `RETURNING`.
- [Couchbase SQL++ — DELETE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/delete.html): delete predicates, limits, and `RETURNING`.
- [Couchbase SQL++ — MERGE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/merge.html): merging source/target with insert, update, and delete actions.
- [Couchbase Server — Manipulate Data with Queries](https://docs.couchbase.com/server/current/guides/manipulate.html): DML guide, permissions, and change control.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, `#n1ql.delete`, `#n1ql.returning`, and parameter binding.
- [Spring Data Couchbase — Query Parser API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/query/StringBasedN1qlQueryParser.html): SpEL expressions for Delete/Returning.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): `Cluster.query`, query parameters, `QueryResult`, and consistency.

**Remember:** With SQL++ DML, **the document key determines where `INSERT/UPSERT` creates or replaces; `WHERE` or `USE KEYS` limits which documents `UPDATE/DELETE` modifies or removes; and `RETURNING` decides what data comes back**. `INSERT` never overwrites, `UPSERT` can replace the entire body, `UPDATE` modifies fields, `DELETE` removes documents, and `MERGE` applies actions from matched sources. In Spring Data Couchbase, `#{#n1ql.delete}` and `#{#n1ql.returning}` help delete and hydrate entities, yet never substitute for tenant checks, CAS, TTL, transactions, indexes, or auditing. For risky mutations, always verify keyspace, preview candidate IDs, restrict permissions, and validate in a test environment.
