# #n1ql.selectEntity, #n1ql.fields, and Metadata Needed for Mapping

> **Learning Goal:** Distinguish `#{#n1ql.selectEntity}` from `#{#n1ql.fields}` in `@Query`; explain why mapping a **Spring Data Couchbase entity** requires the document body, ID, CAS, and document type info; recognize errors caused by manually replacing `SELECT` with a metadata-missing projection; and choose the right query for entities, projections, and reports.

In the **SPRING_DATA_COUCHBASE** module, Spring Data helps build the Couchbase data access layer with document mapping, Repositories, `CouchbaseTemplate`, and **SQL++** queries. Each document belongs to a bucket/scope/collection and has a **JSON body** plus **metadata** managed by Couchbase. When the ID is known, applications usually read via Key/Value; when searching by attributes, Repositories can use SQL++ through the Query Service.

SQL++ was formerly called **N1QL**. The `n1ql` name still appears in Spring Data's **Spring Expression Language (SpEL)** expressions, such as `#{#n1ql.selectEntity}`. This historical name does not mean a different language is being used.

**Central problem:** A SQL++ query may be valid and return JSON, yet that JSON **may not have the right shape for Spring Data to reconstruct an entity**. Spring Data needs the document ID to populate `@Id`, CAS to support `@Version`/optimistic locking, body data for Java fields, and sometimes a discriminator to select only the right entity type.

| Component | Primary Role | Where Is It Used? |
| --- | --- | --- |
| `#{#n1ql.selectEntity}` | Generates the **`SELECT ... FROM ...`** portion compatible with entity mapping | Start of a `@Query` returning full entities |
| `#{#n1ql.fields}` | Generates the **`SELECT` expression list** needed to build the entity | After `SELECT` when writing `FROM` manually |
| `#{#n1ql.filter}` | Generates the entity type filter condition | Inside `WHERE` |
| `META(p).id` | Reads the Couchbase-managed document ID | Pure SQL++ |
| `META(p).cas` | Reads the document's CAS | Pure SQL++ |
| `$1`, `$category` | **Value** placeholders bound from Java | `WHERE` business predicates |

## 1. Document Model: Body Differs From Metadata

Suppose a product management app uses bucket `catalog`, scope `commerce`, and collection `products`. Three sample documents:

**Document ID: `product::KB-100`**

```json
{
  "sku": "KB-100",
  "name": "TKL Mechanical Keyboard",
  "category": "keyboard",
  "price": 1500000,
  "active": true,
  "specs": {
    "connection": "wired",
    "layout": "TKL"
  }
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
  "specs": {
    "connection": "wireless",
    "layout": "75%"
  }
}
```

**Document ID: `product::MS-100`**

```json
{
  "sku": "MS-100",
  "name": "Office Mouse",
  "category": "mouse",
  "price": 450000,
  "active": false,
  "specs": {
    "connection": "wireless"
  }
}
```

These are the **business bodies** of the documents. The ID `product::KB-100` does not have to sit under a JSON key named `id`. CAS does not have to appear inside the JSON body either. Additionally, when saving an entity via Spring Data, the converter may add a **type discriminator field** (usually `_class`) into the JSON; the condensed bodies above do not show that field yet.

| Data | Source | Example | Role When Read Into Java |
| --- | --- | --- | --- |
| Document ID | Couchbase metadata | `product::KB-100` | Mapped to the `@Id` field |
| CAS | Couchbase metadata | An opaque version value | Can be mapped to a `@Version` field |
| Document body | Stored JSON | `sku`, `price`, `specs` | Maps entity properties |
| Type discriminator | Field managed by Spring Data mapping | Usually `_class` | Distinguishes entity types |
| Expiration/TTL | Document lifecycle metadata | Expiration timestamp | Determines whether the document still exists |

**Do not equate "Couchbase metadata" with the `_class` field.** `META(...)` is a SQL++ function for reading Couchbase document metadata. The `_class` discriminator is normally a **JSON body field used by Spring Data for type mapping**, not `META().id` or `META().cas`.

### Example Entity With `@Id` and `@Version`

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("products")
public class Product {
    @Id
    private String id;

    @Version
    private long version;

    private String sku;
    private String name;
    private String category;
    private Long price;
    private Boolean active;
    private Specs specs;

    public Product() {}

    public static class Specs {
        private String connection;
        private String layout;
        public Specs() {}
    }

    // Add constructors and getters/setters per project convention.
}
```

With configuration selecting bucket `catalog`, `@Scope("commerce")` and `@Collection("products")` route the entity to the right collection. When a document is read using matching mapping:

- `Product.id` represents the **document key**, not a required `id` JSON field.
- `Product.version` ties into **CAS** when using Spring Data's optimistic locking; do not manually mutate the version field in business logic.
- `sku`, `price`, `active`, and `specs` come from the JSON body.

For this reason, **having all business JSON fields still does not guarantee enough information to build an entity that can be safely saved back**.

## 2. Pure SQL++: Observing `META().id` and `META().cas`

To query directly from Couchbase Query Workbench:

```sql
SELECT META(p).id AS documentId,
       META(p).cas AS documentCas,
       p.sku,
       p.name,
       p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
ORDER BY p.sku;
```

The query returns the two documents KB-100 and KB-200. Each row contains `documentId`, `documentCas`, and the properties specified in the projection. **Actual CAS values depend on the document's current state**, so never hardcode an illustrative CAS number as a fixed constant.

### `META(p).id` Differs From `p.id`

`META(p).id` reads the document ID from Couchbase metadata. By contrast, `p.id` reads a **field named `id` inside the JSON body** if one exists. For the sample documents, the body lacks `id`, yet `META(p).id` still has a value.

```sql
SELECT META(p).id AS documentId,
       p.id AS bodyId
FROM `catalog`.`commerce`.`products` AS p
WHERE p.sku = "KB-100";
```

In this example `bodyId` evaluates to `MISSING`, so the `bodyId` key may be omitted from the JSON result. `documentId` remains `product::KB-100`.

### `META(p).cas` Differs From a `version` Field in the Body

`META(p).cas` is the **Compare-And-Swap (CAS)** value, reflecting the document's current version in Couchbase. It is not synonymous with an arbitrary JSON field like `"version": 12`.

```sql
SELECT META(p).id AS documentId,
       META(p).cas AS currentCas
FROM `catalog`.`commerce`.`products` AS p
WHERE p.sku = "KB-100";
```

CAS changes whenever the document is modified and is an **opaque** value: never subtract an old CAS from a new CAS to count updates, or treat it as a UI timestamp. Its main role is detecting writes based on a stale version.

### Expiration Metadata

Couchbase also maintains metadata for **TTL/expiration**:

```sql
SELECT META(p).id AS documentId,
       META(p).expiration AS expiration
FROM `catalog`.`commerce`.`products` AS p
WHERE p.sku = "KB-100";
```

Expiration helps inspect document lifetime, but **does not mean expiration data is automatically mapped into a Java `@Version` field**. CAS and TTL address two distinct concerns: concurrent update control and document lifecycle.

## 3. Why Is `SELECT *` Not Enough for Entity Mapping?

Beginners in SQL++ often try:

```sql
SELECT *
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

With alias `p`, a row can come back as an object wrapped under the keyspace alias:

```json
{
  "p": {
    "sku": "KB-100",
    "name": "TKL Mechanical Keyboard",
    "category": "keyboard",
    "price": 1500000,
    "active": true
  }
}
```

The JSON snippet above is abbreviated, omitting `specs` and other fields to highlight **the wrapper structure**. `SELECT *` does not automatically return ID/CAS metadata in the fields Spring Data's mapper expects.

Changing it to:

```sql
SELECT p.*
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

flattens `p`'s fields to the top level of each row. That is a cleaner body projection, yet it **still does not generate the ID/CAS metadata aliases required by Spring Data's contract**.

| Projection | Output Shape | Sufficient to Hydrate a Full Spring Data Entity? |
| --- | --- | --- |
| `SELECT *` | Usually wraps document under alias key `p` | **Not guaranteed** |
| `SELECT p.*` | Flattens JSON body fields to top level | **Not guaranteed** to include ID/CAS |
| `SELECT p.sku, p.price` | Only two business fields | Insufficient for full entity |
| `SELECT META(p).id AS documentId, p.sku` | Custom-named ID and `sku` | Does not automatically match mapper aliases |
| `#{#n1ql.selectEntity}` | Projection and keyspace generated by Spring Data | **Recommended pattern** for full entities |

Key principle: **valid SQL++** does not mean **valid mapping output**. For Repository methods returning `Product`, `List<Product>`, or `Optional<Product>`, prefer the pattern provided by Spring Data.

## 4. `#{#n1ql.selectEntity}`: Generating Both `SELECT` and `FROM`

According to Spring Data Couchbase documentation, `#n1ql.selectEntity` supplies the `SELECT ... FROM ...` clause needed for a query returning the Repository's entity, including fields and metadata for constructing the entity (especially **document ID** and **CAS**).

Illustrative Repository:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $category AND price <= $maxPrice")
    List<Product> findByCategoryAndPriceLimit(
        @Param("category") String category,
        @Param("maxPrice") long maxPrice
    );
}
```

Call:

```java
List<Product> result =
    repository.findByCategoryAndPriceLimit("keyboard", 1600000L);
```

If documents were saved with a matching Spring Data discriminator, the business result is only KB-100. KB-200 exceeds the limit, and MS-100 is not in the keyboard category.

### Breaking the Query Structure Into Parts

```text
#{#n1ql.selectEntity}  WHERE  #{#n1ql.filter}  AND  category = $category
|___________________|         |____________|       |__________________|
    SELECT + FROM           type discriminator     business condition
                                                     (bound value)
```

- `#{#n1ql.selectEntity}` is **SpEL**; Spring Data replaces it with SQL++ syntax matching entity mapping and keyspace.
- `WHERE` is the SQL++ keyword written once by the developer.
- `#{#n1ql.filter}` is **SpEL**; Spring Data replaces it with the entity type discrimination predicate.
- `category = $category` is a condition on a JSON field with a **SQL++ placeholder**; `@Param` passes the value.

**Do not prepend `SELECT` before `#{#n1ql.selectEntity}`**, since that expression already generates `SELECT/FROM`. Likewise, do not add another `FROM` right after the expression expecting two independent sources. That is a common cause of invalid SQL++.

### When Is `selectEntity` the Default Choice?

Whenever a method needs **full entities**:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true")
List<Product> findActive();
```

In this case, Spring Data can populate `@Id`, `@Version`, and JSON fields, rather than receiving an arbitrary two-field projection.

Do not try to guess or hardcode the exact metadata alias names generated by `selectEntity`: alias names, identifier quoting, keyspace resolution, and mapping details can depend on the Spring Data version and entity configuration. **Use the macro for its intended purpose instead of hardcoding a previously observed SQL++ string.**

## 5. `#{#n1ql.fields}`: Field List for `SELECT`, Without `FROM`

`#n1ql.fields` has a **narrower** scope than `#n1ql.selectEntity`. Per Spring Data Couchbase documentation, `fields` generates the expression list needed to hydrate an entity in **the `SELECT` clause**; the query author must supply `SELECT`, `FROM`, and the remaining clauses.

Comparison:

```java
// Option 1: generates full SELECT/FROM for the entity.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> findWithSelectEntity(String category);
```

```java
// Option 2: write SELECT/FROM manually; fields only generates the projection list.
@Query("SELECT #{#n1ql.fields} "
     + "FROM #{#n1ql.collection} "
     + "WHERE #{#n1ql.filter} AND category = $1")
List<Product> findWithFields(String category);
```

**Spring Data Couchbase documentation describes both forms above as equivalent within the corresponding Repository and keyspace context.** Depending on version and specific bucket/scope/collection configuration, shortened collection names may depend on **query context**; the simplest way to avoid keyspace mismatches is to use `selectEntity`.

### Three Easily Confused Patterns

| Syntax | Meaning | Evaluation |
| --- | --- | --- |
| `#{#n1ql.selectEntity} WHERE ...` | Generates full `SELECT/FROM` | **Correct** for entities |
| `SELECT #{#n1ql.fields} FROM ... WHERE ...` | `fields` generates only the projection list | **Correct** if `FROM`/keyspace is valid |
| `SELECT #{#n1ql.selectEntity} FROM ...` | Layers extra `SELECT/FROM` around a macro that already produces them | **Invalid structure** |
| `#{#n1ql.fields} WHERE ...` | Missing `SELECT` keyword and `FROM` source | **Invalid structure** |
| `SELECT * FROM ... WHERE ...` | SQL++ may be valid, yet output shape does not guarantee mapping | **Avoid** for full entities |

A quick mnemonic:

```text
selectEntity = [SELECT + fields + FROM + keyspace]
fields       = [selected expressions, including data needed for mapping]

SELECT #{#n1ql.fields} FROM ... WHERE ...
        └───────────┘
        projection only
```

This is a **conceptual diagram**, not an internal definition or promise of exact SQL++ output across every version. Spring Data may emit different aliases and expressions to map entities, ID/CAS, or projections.

### `#n1ql.bucket`, `scope`, and `collection`

Beyond those two expressions, Spring Data provides SpEL variables for keyspaces:

| Variable | Resolved Output | Notes |
| --- | --- | --- |
| `#{#n1ql.bucket}` | Bucket name escaped with backticks | Bucket alone is not necessarily enough to pinpoint target collection |
| `#{#n1ql.scope}` | Escaped scope name | Used in the corresponding bucket context |
| `#{#n1ql.collection}` | Escaped collection name | May resolve relative to query context |

Pure SQL++ with full path:

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

When rewriting with SpEL, confirm how **your application's version** resolves bucket/scope/collection so it actually targets the same keyspace. **Never assume `#n1ql.bucket` by itself represents the three-level path**, and never substitute user-supplied names into identifiers without validation.

### Should You Use `fields` Instead of `selectEntity` Everywhere?

No. For a standard entity-returning `@Query`, `selectEntity` is shorter and avoids forgetting `FROM`. `fields` is only advantageous when **you need to control part of `SELECT/FROM` manually**, such as integrating into a custom query while still preserving the entity projection.

If the expected output is a **DTO containing only `sku` and `price`**, do not pick `fields` just because it has "fields" in its name: that expression is for **hydrating full entities**, not just two DTO properties. Design an explicit projection matching your return type and verify mapping support in your active Spring Data version.

## 6. `#{#n1ql.filter}` and Discriminator: Entity Type Metadata

When Spring Data stores multiple entity types in a single collection, the converter may write object type information into JSON, typically under the `_class` key. This example shows an **illustrative** structure, not a guarantee of the exact discriminator value in any given project:

```json
{
  "sku": "KB-100",
  "category": "keyboard",
  "price": 1500000,
  "_class": "com.example.catalog.Product"
}
```

When `#{#n1ql.filter}` is used, Spring Data adds a predicate based on the entity type metadata known to the mapper. This prevents accidentally reading documents belonging to other Java classes in the same collection.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> findByCategory(String category);
```

The conditions split into:

- **Discriminator:** `#{#n1ql.filter}` — ensures the document belongs to the entity type managed by the Repository per mapping rules.
- **Business condition:** `category = $1` — filters by the product category supplied by the caller.

**Do not treat `#n1ql.filter` as a user authorization mechanism.** It does not check tenant, role, or record-level access permissions. In multi-tenant systems sharing a collection, add trusted tenant predicates and enforce authorization at the proper layer.

### Workbench Finds Documents, Yet Repository Returns Empty

Suppose you manually insert the three sample JSON documents via SDK or Workbench **without** a discriminator. The SQL++ statement:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

finds two keyboards. Yet a Repository using `#{#n1ql.filter}` may return empty because the documents lack the type metadata Spring Data expects.

To test properly, save test records via **the same Spring Data converter** or include a discriminator compatible with configuration; never guess class names, aliases, or type fields in production environments.

### When Can You Omit `filter`?

Some queries that **do not return entities**, such as collection-wide counts or statistics, can write SQL++ without `#n1ql.filter` if the business intent is explicitly to aggregate across all documents. However, for Repositories returning `Product`, keep the discriminator condition to prevent mis-mapping. Any decision to omit the filter must have a clear data reason and test coverage.

## 7. CAS and `@Version`: Metadata Feeding Optimistic Locking

Spring Data Couchbase can use Couchbase **CAS** for optimistic locking via `@Version`:

```java
@Document
@Scope("commerce")
@Collection("products")
public class Product {
    @Id
    private String id;

    @Version
    private long version;

    private String name;
    private Long price;

    public Product() {}
    // getters/setters...
}
```

When reading documents via Repository/Template with an appropriate projection, Spring Data can load the current CAS into `version`. Later upon saving, optimistic locking compares CAS to avoid overwriting someone else's changes.

### Simulating Two Users Editing the Same Document

```mermaid
sequenceDiagram
    participant A as User A
    participant B as User B
    participant C as Couchbase
    A->>C: Read Product, CAS=C1
    B->>C: Read Product, CAS=C1
    A->>C: Save changes with CAS=C1
    C-->>A: Success, CAS becomes C2
    B->>C: Save changes with CAS=C1
    C-->>B: CAS conflict / optimistic locking
```

This is a conceptual diagram: `C1` and `C2` are merely symbols for two distinct CAS values. Never compare CAS numbers with greater-than/less-than in business logic.

A service might run:

```java
Product product = repository.findById("product::KB-100")
    .orElseThrow();

// Update property through domain/getter-setter method.
product.setPrice(1600000L);
repository.save(product);
```

This snippet assumes the entity has a `setPrice` method. If the document was modified by another thread after being read, saving can throw `OptimisticLockingFailureException` per Spring Data behavior. Depending on business rules, reload the data and retry the **entire** read-modify-write cycle or return a conflict error to the caller. Never manually overwrite `version` or bypass CAS checks to "force through" a conflict.

**Limitation:** `#n1ql.selectEntity` ensures the projection carries mapping metadata, yet **a `SELECT` query itself does not lock documents**. Actual concurrency control occurs during writes that verify version/CAS.

## 8. Mapping JSON Field Names and Nested Objects

Document bodies do not have to use exact Java property names. Spring Data Couchbase supports field name mapping via `@Field`, so hand-written SQL++ must reference **the actual JSON field names stored on the server**, not just Java identifiers.

Suppose a document holds:

```json
{
  "sku": "KB-100",
  "unit_price": 1500000,
  "specs": {
    "connection_type": "wired"
  }
}
```

Corresponding Java entity:

```java
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class ProductWithMappedFields {
    private String sku;

    @Field("unit_price")
    private Long unitPrice;

    private Specs specs;

    public static class Specs {
        @Field("connection_type")
        private String connectionType;
    }

    // constructors/getters/setters...
}
```

This entity illustrates **field renaming**; in a real app, add ID and keyspace mapping as in earlier `Product` examples.

In pure SQL++:

```sql
SELECT p.sku, p.unit_price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.unit_price <= 1600000
  AND p.specs.connection_type = "wired";
```

`p.unit_price` and `p.specs.connection_type` are **the JSON paths stored on the server**. When writing conditions manually in `@Query`, do not assume Java names `unitPrice`/`connectionType` will automatically be translated into stored field names under every parser path.

Entity projection pattern:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND unit_price <= $1")
List<ProductWithMappedFields> findWithMappedPrice(long maximum);
```

In this example, for the method to work, the Repository must manage `ProductWithMappedFields` with matching scope/collection mapping. **`#n1ql.selectEntity` handles the entity projection, while `unit_price <= $1` is written by the developer using the JSON field name.**

### Mistakes Related to Field Names

- **Non-existent JSON field:** SQL++ may return `MISSING`, causing `WHERE` to skip documents silently instead of raising a "column does not exist" error like relational SQL.
- **Names with special characters:** quote identifiers with backticks; for instance, a path to JSON field `width-mm` must quote that field name in SQL++. Do not confuse a field name containing a dot with a nested path.
- **Renamed Java field:** Java code may compile, yet static `@Query` strings must still be updated if the stored JSON field name changes.
- **Result aliases:** `SELECT p.unit_price AS price` creates a result field `price` without renaming the field in the stored document.

For custom projections, inspect actual JSON output alongside your active Spring Data version's converters to avoid silent mapping mistakes.

## 9. Full Entities vs. Projections, Scalars, and Aggregates

`#n1ql.fields` has "fields" in its name, yet **that does not mean it is a way to pick an arbitrary pair of fields for a DTO**. It generates the expression list needed to **hydrate the entity** managed by the Repository. When you only need a few fields, design your return type and projection deliberately.

### Returning Full Entities

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> findAllProductsOfCategory(String category);
```

Result rows aim to carry all data needed to build `Product`, including ID/CAS; suited for flows where callers will further manipulate or save entities.

### Returning a Subset of Fields for Display

Pure SQL++ for a catalog list view:

```sql
SELECT p.sku AS sku,
       p.name AS name,
       p.price AS price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
ORDER BY p.sku;
```

Each row has three business fields. You might define a dedicated DTO:

```java
public record ProductListItem(String sku, String name, Long price) {}
```

However, **do not assume every version of `@Query` automatically maps every custom `SELECT` into a record/DTO**. Repository documentation highlights support for single-value scalar projections (such as `COUNT`) in string queries; mapping a multi-field DTO depends on the specific API/converters. When certainty is required, use the Couchbase Java SDK to read `JsonObject` rows and build DTOs manually, or use a projection API verified and integration-tested for your project version.

An example executing via the SDK:

```java
import java.util.ArrayList;
import java.util.List;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public class ProductListService {
    private final Cluster cluster;

    public ProductListService(Cluster cluster) {
        this.cluster = cluster;
    }

    public record ProductListItem(String sku, String name, Long price) {}

    public List<ProductListItem> listActive() {
        String statement = """
            SELECT p.sku, p.name, p.price
            FROM `catalog`.`commerce`.`products` AS p
            WHERE p.active = $enabled
            ORDER BY p.sku
            """;

        JsonObject params = JsonObject.create().put("enabled", true);
        QueryResult result = cluster.query(
            statement,
            queryOptions().parameters(params)
        );

        List<ProductListItem> items = new ArrayList<>();
        for (JsonObject row : result.rowsAsObject()) {
            items.add(new ProductListItem(
                row.getString("sku"),
                row.getString("name"),
                row.getLong("price")
            ));
        }
        return items;
    }
}
```

This is a Java 17+ example using text blocks and `record`; `Cluster` must be configured/managed and reused across the application. Direct SDK queries **do not process `#n1ql` SpEL**, so keyspace, parameters, and projections must be declared explicitly.

### Aggregations Have No Single Product Document ID

```sql
SELECT p.category AS category,
       COUNT(*) AS totalProducts,
       AVG(p.price) AS averagePrice
FROM `catalog`.`commerce`.`products` AS p
GROUP BY p.category;
```

Each row represents **group statistics**, not a `Product` document. You cannot expect `#n1ql.selectEntity` to attach a document ID/CAS for "the keyboard group": a group does not have a single product's document key or CAS.

For a simple count, a Repository can return an appropriate scalar type where supported by the API/version:

```java
@Query("SELECT RAW COUNT(*) "
     + "FROM #{#n1ql.collection} "
     + "WHERE category = $1")
long countByCategoryRaw(String category);
```

**Note:** This illustrates the scalar `COUNT` concept. Verify the `SELECT`/`RAW` forms supported by your Spring Data version and how keyspaces resolve in your application. In practice, a derived `countByCategory(...)` method is often shorter and lower risk when counting by a single field.

### Choosing an API by Result Shape

| Goal | Desired Result | Suggestion |
| --- | --- | --- |
| Read full document with ID/CAS | `Product` | Repository + `#n1ql.selectEntity` |
| Read single document by known ID | `Optional<Product>` | `findById(id)` via Key/Value |
| Display a few fields | DTO/projection | Verified projection API or SDK mapping JSON rows |
| Count records | A number | Derived `countBy...` or suitable scalar query |
| Group aggregations | Multiple summary rows | Dedicated SQL++ + DTO/SDK |
| Complex dynamic conditions | Entity or DTO | Consider `CouchbaseTemplate` or parameterized SDK queries |

Do not force every query through a `Product` return type; **result shape is part of the data contract**.

## 10. Metadata and Indexes: Complete Projection Does Not Mean Fast Query

Spring Data generates the right projection for entities, yet **the Query Service still needs suitable indexes to locate matching documents**. For example, the method:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 AND price <= $2")
List<Product> findByCriteria(String category, long maxPrice);
```

might evaluate a secondary index on the two JSON fields:

```sql
CREATE INDEX idx_products_category_price
ON `catalog`.`commerce`.`products`(category, price);
```

To inspect, run `EXPLAIN` on pure SQL++ with matching predicates:

```sql
EXPLAIN
SELECT p.sku, p.category, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.price <= 1600000;
```

This is only an initial check. The actual Spring Data query can differ because:

- `#n1ql.filter` adds an entity-type discriminator predicate.
- `#n1ql.selectEntity` has a broader projection, including ID/CAS metadata and body.
- `@Field` can cause actual JSON paths to differ from Java property names.
- `ORDER BY`, `LIMIT`, `ANY` expressions, and index state also alter the execution plan.

**An index can satisfy `WHERE` without being covering for a full-entity projection.** If `SELECT` needs the entire JSON body, the Query Service may have to `Fetch` documents. Therefore, do not judge an entity query solely by `EXPLAIN SELECT p.sku` and expect identical performance when projecting the full body and metadata.

### Indexing Metadata

Couchbase lets you query and, in supported cases, index metadata expressions like `META().id` or `META().cas`. However, **that does not mean every Repository entity query needs indexes on ID and CAS**.

If a document's ID is already known, Key/Value access is more direct and suitable. When searching by `category`, `price`, or array attributes, design secondary indexes around **filter predicates** rather than indexing `META().cas` simply because the entity uses `@Version`.

### CAS Values and Sensitive Data

CAS is not an authentication secret, yet you should avoid leaking unnecessary internal metadata in public APIs. Document IDs may embed internal conventions, customer codes, or business keys. Use DTOs to specify explicitly which fields appear in responses instead of exposing raw entity objects carrying metadata the UI does not need.

## 11. Consistency: Metadata Is Right, Yet Query Misses Recent Writes

Couchbase separates **Key/Value Service** and **Query/Index Service** with distinct index-update characteristics. After `repository.save(product)` succeeds, data is readable by ID, while a SQL++ attribute query may not see the new write immediately if the index is still catching up.

```java
Product saved = repository.save(product);

// Usually uses KV when ID is known.
repository.findById(saved.getId());

// Uses Query/Index Service to search by category.
repository.findByCategoryAndPriceLimit("keyboard", 2000000L);
```

This snippet assumes the entity has `getId()`. For the Query Service:

| Scan Consistency | General Meaning | Tradeoff |
| --- | --- | --- |
| `NOT_BOUNDED` | Can read from current index state without waiting for all recent writes | Typically lower latency, but may miss the latest changes |
| `REQUEST_PLUS` | Waits for the index to catch up to changes prior to query start | Can increase response time |

**Do not confuse two kinds of "correct":**

1. **Correct mapping:** result rows contain the fields and metadata Spring Data needs; `selectEntity` solves this.
2. **Correct freshness:** the index has caught up to the level business logic requires; this requires choosing scan consistency and is not guaranteed by `selectEntity`.

If the application needs to read back the exact document just saved and knows its ID, use Key/Value. If it must search by SQL++ predicates with strict freshness requirements, configure appropriate consistency and benchmark real latency.

### TTL, Transactions, and Reactive APIs Do Not Replace Metadata

- **TTL:** document expiration lifetime. Expired documents stop appearing in the Query Service once changes propagate.
- **CAS:** supports version-based concurrent write detection; ties directly to `@Version`.
- **Transactions:** manage groups of operations needing atomicity/consistency; not created merely by a `SELECT`.
- **Reactive API:** changes how results are emitted/consumed (such as `Flux<Product>`), yet entity mapping and SQL++ metadata must still be accurate.

Reactive Repository example:

```java
import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $1")
    Flux<Product> findProductsByCategory(String category);
}
```

`Flux<Product>` does not make a `SELECT *` projection carry ID/CAS. When returning full entities in a reactive repository, continue generating the proper projection and evaluating indexes/scan consistency just as with synchronous APIs.

## 12. Diagnosing Errors From Symptoms

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `SELECT *` runs in Workbench but Repository fails to map `Product` | Rows wrapped under alias or missing ID/CAS metadata | Use `#n1ql.selectEntity` |
| `SELECT p.*` has the body but `id` is null | Document ID is not inside the JSON body | Read `META(p).id` in pure SQL++; use entity macros in Repositories |
| `@Version` is not populated properly on query | Projection/CAS metadata does not match mapping | Check `#n1ql.fields`/`selectEntity` and converters |
| `SELECT #{#n1ql.selectEntity} FROM ...` errors out | Macro already generates `SELECT/FROM` | Use the macro alone at the start of the query |
| `#{#n1ql.fields} WHERE ...` errors out | `fields` does not generate `SELECT` or `FROM` | Write `SELECT #{#n1ql.fields} FROM ... WHERE ...` |
| `#n1ql.collection` resolves to wrong source | Mismatched query context or scope/collection mapping | Check keyspace; prefer `selectEntity` when returning entities |
| Workbench shows data, Repository returns empty | Missing `_class` discriminator or `#n1ql.filter` mismatch | Create test data using the same Spring Data mapping |
| Query returns wrong document type | Missing entity type filter in shared collection | Use `#n1ql.filter` and design document classification |
| `@Field("unit_price")` reads wrong/missing values | Hand-written SQL++ uses `unitPrice` instead of JSON name `unit_price` | Check stored field names and mapping |
| `GROUP BY` report query forced into `Product` | Results are no longer individual product documents | Use a matching DTO/projection or SDK row mapping |
| Query is slow even without mapping errors | Missing index, low selectivity, full body Fetch | Analyze `EXPLAIN` on the actual query |
| Read by ID succeeds, query misses document | Index not yet synced per scan consistency | Evaluate `REQUEST_PLUS` or KV path |
| Saving entity throws optimistic locking exception | CAS changed due to concurrent write | Reload and resolve conflict per business logic |
| API leaks unnecessary ID/CAS | Returning raw entity instead of field-limited DTO | Design response DTO containing only public fields |

### Pre-Conclusion Checklist

1. Confirm the **Repository manages the right entity** and scope/collection/bucket.
2. Confirm `@Query` uses **`#n1ql.selectEntity` for full entities** or `SELECT #{#n1ql.fields} FROM ...` with a valid keyspace.
3. Confirm `WHERE #{#n1ql.filter}` is present when document type filtering is required.
4. Check the difference between `META().id`/`META().cas` and JSON body fields `id`/`version`.
5. Verify actual stored field names when using `@Field`.
6. Verify test data was saved with matching converters so the discriminator exists.
7. Verify return type: entity, scalar, DTO, or aggregate results.
8. Inspect indexes, `EXPLAIN`, and scan consistency if results are slow or stale.

When debugging, log only metadata, SQL++, and parameters allowed by your system's security policy. Never dump entire documents containing private data into logs just to verify ID/CAS.

## 13. Practice Exercises With Answers

The following exercises assume the three documents `KB-100`, `KB-200`, and `MS-100` were saved via **Spring Data Couchbase mapping** for the `Product` entity, with compatible discriminators and required collection indexes.

### Exercise 1 — Choose the Right Macro for a Full-Entity Repository

**Requirement:** Write a method returning all products in category `keyboard`, preserving `@Id` and `@Version` mapping.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> findFullKeyboardEntities(String category);
```

**Answer:** Calling `findFullKeyboardEntities("keyboard")` finds KB-100 and KB-200. `selectEntity` hydrates entities; `filter` restricts document type; `$1` binds the passed category.

The method name is illustrative only; in real applications pick a name reflecting the parameter, such as `findByCategoryWithQuery(...)`, so readers do not mistake the category as hardcoded to keyboard.

### Exercise 2 — Rewrite Using `#n1ql.fields`

**Requirement:** Write an equivalent projection form while declaring `SELECT` and `FROM` explicitly.

```java
@Query("SELECT #{#n1ql.fields} "
     + "FROM #{#n1ql.collection} "
     + "WHERE #{#n1ql.filter} AND category = $1")
List<Product> findWithExplicitSelect(String category);
```

**Answer:** `#n1ql.fields` only supplies **the field list**; you must still provide `SELECT` and `FROM`. This follows usage described in Spring Data Couchbase docs. In real projects, confirm collection names resolve accurately in your query context; if you do not need custom `FROM` control, prefer `selectEntity`.

### Exercise 3 — Predict the Output of `META(p).id` and `p.id`

Suppose document KB-100 only has the JSON body from Section 1, with no `id` field inside. Run:

```sql
SELECT META(p).id AS documentId,
       p.id AS bodyId
FROM `catalog`.`commerce`.`products` AS p
WHERE p.sku = "KB-100";
```

**Answer:** `documentId = "product::KB-100"`; `bodyId` is `MISSING`, so the `bodyId` key may be omitted from JSON output. This explains why `@Id` does not have to come from an `id` JSON field.

### Exercise 4 — Explain an Optimistic Locking Exception

Two requests read the same `Product` when CAS is `C1`. Request A updates the price and saves first, advancing CAS to `C2`. Request B still tries to save its stale copy based on `C1`.

**Answer:** When the entity uses `@Version` and optimistic locking is active, Request B's save fails because its CAS no longer matches the current CAS. Handle the conflict per business rules: reload and repeat the read-modify-write cycle or return a conflict response; never manually assign a new version to force an overwrite.

### Exercise 5 — Pick the Right Projection for a List Table

**Requirement:** An API only needs `sku`, `name`, and `price`, with no entity write-back. Should it default to returning `List<Product>` with `#n1ql.selectEntity`?

**Reference Answer:** Not necessarily. For display-only data, a three-field SQL++ projection and a matching DTO/projection can reduce payload transfer. Verify DTO mapping capabilities in your active Spring Data/SDK version rather than assuming a three-field query can hydrate `Product`. Whenever you need to edit and save entities with optimistic locking, read with full ID/CAS.

### Exercise 6 — Why Does Valid SQL++ Work While Repository Returns Empty?

Workbench query:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

returns two documents. Repository:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> findKeyboard(String category);
```

returns nothing.

**Answer:** A common reason is that the documents inserted via Workbench lack a **discriminator** matching `Product`'s mapping, so `#n1ql.filter` does not match them. Other causes include wrong bucket/scope/collection or parameter mismatches. Check entity type metadata and how data was inserted rather than reflexively removing the filter.

### Exercise 7 — Optimizing a Query Using `#n1ql.selectEntity`

**Requirement:** A query filtering by `category` and `price` is slow. Should you remove `#n1ql.selectEntity` and select only `sku` while still returning `Product`?

**Answer:** Do not sacrifice valid mapping to trim fields while still returning full entities. Inspect `EXPLAIN`, indexes, data distribution, discriminator predicates, and whether `Fetch` occurs. If business logic only needs `sku`, **change the return type contract to a suitable DTO/projection**; if full entities are required, keep the proper projection and optimize queries/indexes on that basis.

### Exercise 8 — Pre-Release Verification

Perform on a test environment (requires Couchbase Server or Capella and Spring Data configuration):

1. Create the collection in the right bucket/scope and insert three documents via a Spring Data Repository.
2. Read KB-100 by ID and observe the entity's `id` and `version`.
3. Query using `#n1ql.selectEntity` and confirm `id`/`version` are populated properly.
4. Try `SELECT #{#n1ql.fields} FROM #{#n1ql.collection} ...` with the proper query context; compare mapping behavior.
5. Try pure `SELECT p.*` and observe differences compared to Spring Data's macro output.
6. Update a document and test CAS/`@Version` when two threads attempt to update from the same stale version.
7. Run `EXPLAIN` with real business predicates; compare full-entity and DTO projections.
8. Save a new document and compare KV reads against SQL++ queries under your current scan consistency setting.

This is a **recommended practice workflow**, not test runs executed inside this document. When writing tests, use isolated data, never hardcode specific CAS numbers, and never assume result order without `ORDER BY`.

## 14. Knowledge Self-Check

1. **What part of SQL++ does `#n1ql.selectEntity` generate?** The `SELECT/FROM` portion with projections required to hydrate the entity.
2. **Does `#n1ql.fields` generate `FROM` automatically?** No. It only generates the `SELECT` expression list.
3. **Why isn't `SELECT p.*` guaranteed sufficient for `List<Product>`?** It may lack ID/CAS metadata and aliases expected by the mapper contract.
4. **Where does `META(p).id` read its data from?** Couchbase document metadata, not a body field `p.id`.
5. **What is `META(p).cas` used for?** Identifying the current document version to support concurrent update detection.
6. **How does `@Version` relate to `#n1ql.fields`?** Entity projections must include matching CAS metadata so the mapper can populate the version field and support optimistic locking.
7. **Does `#n1ql.filter` replace `category = $1`?** No; `filter` checks entity type, while `category` is a business filter.
8. **Is the `_class` discriminator the same as `META().cas`?** No; the discriminator is typically JSON body data managed by Spring Data mapping.
9. **Should `#n1ql.selectEntity` be used for `GROUP BY COUNT(*)`?** No; aggregate results are summary rows, not individual entity documents.
10. **Why doesn't a valid macro guarantee a fast query?** Performance also depends on indexes, predicates, projections, `Fetch`, sorting, and data volume.
11. **Why might a category query miss a newly saved document?** Query Service indexes can update asynchronously depending on scan consistency.
12. **When the document ID is already known, what should be preferred?** Usually the Key/Value API, such as `findById(id)`.

## Official References

- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `#n1ql.selectEntity`, `#n1ql.fields`, `#n1ql.filter`, projections, and `@Query` queries.
- [Spring Data Couchbase — StringBasedN1qlQueryParser API](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/query/StringBasedN1qlQueryParser.html): distinct roles of `SPEL_SELECT_FROM_CLAUSE` and `SPEL_ENTITY`.
- [Spring Data Couchbase — N1qlUtils API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/query/support/N1qlUtils.html): generating entity projections with document content, ID, and CAS.
- [Spring Data Couchbase — Optimistic Locking](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): entity mapping and `@Version` using CAS.
- [Couchbase SQL++ — META()](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/metafun.html): reading metadata such as ID, CAS, and expiration.
- [Couchbase SQL++ — Indexing Metadata](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing-meta-info.html): indexing capabilities on selected metadata expressions.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): executing SQL++ and mapping results at the SDK level.

**Remember:** **`#{#n1ql.selectEntity}` generates `SELECT/FROM`**, whereas **`#{#n1ql.fields}` generates only the `SELECT` expression list**. Both exist to support **full-entity** mapping—specifically JSON body, document ID, and CAS. Combine them with **`WHERE #{#n1ql.filter}`** to restrict document types, and use `$1`/`$name` to bind business conditions. Never equate valid SQL++ results with metadata-complete entities, nor confuse valid mapping with optimal performance or freshness.
