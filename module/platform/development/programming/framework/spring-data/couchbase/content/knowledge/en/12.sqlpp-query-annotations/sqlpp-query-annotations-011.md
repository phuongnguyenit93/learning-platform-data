# #n1ql.bucket, #n1ql.scope, and #n1ql.collection in Spring Data Couchbase

> **Lesson Goal:** Understand how Spring Data Couchbase resolves **bucket, scope, and collection** when generating SQL++ queries; distinguish SpEL variables `#{#n1ql.bucket}`, `#{#n1ql.scope}`, and `#{#n1ql.collection}` from `#{#n1ql.selectEntity}`, `#{#n1ql.fields}`, and `$1/$name` parameters; write `@Query` statements targeting the right keyspace; and resolve issues involving wrong collections, query contexts, or dynamic identifiers.

In the **SPRING_DATA_COUCHBASE** module, developers build the Couchbase data access layer using **document mapping**, Repositories, `CouchbaseTemplate`, and **SQL++** queries. A single system may hold millions of JSON documents organized by **bucket → scope → collection**. Placing data in the right keyspace is the foundation for search, indexing, TTL, CAS, transactions, and reactive APIs to operate on the intended targets.

SQL++ is the current name of the language formerly called **N1QL**. Spring Data still retains `#n1ql` in several **Spring Expression Language (SpEL)** expressions for API compatibility. Therefore, `#{#n1ql.collection}` is a **Spring Data** SpEL variable, not pure SQL++ syntax you can send directly to the Couchbase Query Service.

A SQL++ statement can be **syntactically valid yet read from the wrong collection**. In multi-scope applications, this mistake is worse than just returning an empty list: it can read data from another domain or, if access predicates are also wrong, expose unauthorized data.

| Component | Role | Example in This Lesson |
| --- | --- | --- |
| Bucket | Top-level Couchbase storage container | `catalog` |
| Scope | Logical grouping of collections within a bucket | `commerce` |
| Collection | Holds JSON documents and serves as the unit for indexes | `products` |
| Full keyspace | Three-level path in SQL++ | `catalog.commerce.products` |
| `#{#n1ql.bucket}` | SpEL expression for the mapped bucket name | Does not substitute a search value |
| `#{#n1ql.scope}` | SpEL expression for the mapped scope name | Not SQL++ `$scope` |
| `#{#n1ql.collection}` | SpEL expression for the mapped collection name | Not SQL++ `$collection` |

## 1. Bucket, Scope, and Collection Hierarchy

Couchbase organizes data hierarchically:

```text
Cluster
└── bucket: catalog
    ├── scope: commerce
    │   ├── collection: products
    │   └── collection: promotions
    └── scope: inventory
        ├── collection: stock_events
        └── collection: reservations
```

In this structure, `products` and `promotions` live in the same `commerce` scope yet are **two separate collections**. A query targeting `catalog.commerce.products` will not automatically search documents in `catalog.commerce.promotions`.

### Keyspace Path in SQL++

SQL++ typically represents a full three-level keyspace using identifiers quoted with **backticks**:

```sql
SELECT p.sku, p.name
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true;
```

Where:

- `catalog` is the bucket;
- `commerce` is the scope;
- `products` is the collection;
- `p` is the **data source alias** inside the SQL++ statement, not a collection name or Java variable.

Backticks enclose **identifiers**. They differ from quotes used for **string literals**, such as `"keyboard"` or `'keyboard'`. Bucket, scope, and collection names are part of the query structure; never treat them as value parameters.

### Why Distinguish All Three Levels?

Two scopes can hold collections with identical names:

```text
catalog.commerce.products
catalog.archive.products
```

Knowing only "the collection is `products`" is not enough to identify the exact source if the query context is unset or wrong. Likewise, an index on `catalog.commerce.products` is not an index on `catalog.archive.products`.

## 2. Sample Data and Entities Mapped to Collections

Suppose an e-commerce app stores three product documents in `catalog.commerce.products`.

**Document ID `product::KB-101`**

```json
{
  "sku": "KB-101",
  "name": "TKL Mechanical Keyboard",
  "category": "keyboard",
  "price": 1450000,
  "active": true,
  "stock": 12
}
```

**Document ID `product::KB-202`**

```json
{
  "sku": "KB-202",
  "name": "Wireless Keyboard",
  "category": "keyboard",
  "price": 1950000,
  "active": true,
  "stock": 4
}
```

**Document ID `product::MS-301`**

```json
{
  "sku": "MS-301",
  "name": "Office Mouse",
  "category": "mouse",
  "price": 420000,
  "active": false,
  "stock": 0
}
```

Collection `catalog.commerce.promotions` holds a **different kind of document**:

**Document ID `promotion::KBDISCOUNT`**

```json
{
  "code": "KBDISCOUNT",
  "name": "Keyboard Discount",
  "category": "keyboard",
  "active": true,
  "discountPercent": 10
}
```

In `catalog.inventory.stock_events` there may be an inventory event with `sku = "KB-101"`, yet it is **not a Product** and does not belong to the `products` collection. The JSON snippets above only show business fields; when saved via Spring Data Couchbase, converters may add a type discriminator field such as `_class`.

### Product Entity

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
    private Integer stock;

    public Product() {}

    // Getters/setters or constructors per project convention.
}
```

`@Document` marks a Spring Data Couchbase entity. `@Scope("commerce")` and `@Collection("products")` specify the entity's scope/collection. Bucket `catalog` is chosen via the application's Spring Data/SDK configuration, not derived from the `Product` class name.

`@Id` maps the document key such as `product::KB-101`; this key does not have to appear as an `id` JSON field. `@Version` can map CAS to support optimistic locking. Consequently, when returning full entities via SQL++, Spring Data needs a projection carrying the right metadata, not just `sku` and `price`.

### Corresponding Repository

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {
}
```

When calling `repository.findById("product::KB-101")`, Spring Data can read directly via the **Key/Value** path by ID and mapping. When searching by category or price, a `@Query` using SQL++ depends on the Query Service's keyspace and indexes.

## 3. The Three SpEL Variables `#n1ql.bucket`, `#n1ql.scope`, `#n1ql.collection`

Spring Data Couchbase exposes SpEL expressions derived from entity metadata:

| Expression | Represents | What Not to Assume |
| --- | --- | --- |
| `#{#n1ql.bucket}` | Bucket name resolved by Spring Data | Does not automatically mean "full three-level path" |
| `#{#n1ql.scope}` | Scope name matching the entity | Does not identify a collection on its own |
| `#{#n1ql.collection}` | Collection name matching the entity | Cannot substitute bucket/scope outside query context |

These expressions are evaluated by Spring Data **before SQL++ runs**. In versions supporting them, their values serve as **query identifiers** prepared by Spring Data from metadata; they are not arbitrary Java strings concatenated into the statement.

For example, for `Product` above, the corresponding logical values are:

```text
#n1ql.bucket      -> catalog
#n1ql.scope       -> commerce
#n1ql.collection  -> products
```

This is a diagram of **logical name values**, not a promise of exact emitted SQL++ text. The library may quote identifiers and apply **query context** according to version and configuration. Before assembling paths from variables yourself, verify the syntax in your actual Spring Data Couchbase version.

### Common Pitfall: `#n1ql.collection` Is Not a Full URI by Itself

There is no universal rule that writing:

```sql
FROM products
```

in every environment will always target `catalog.commerce.products`. A bare collection name omits bucket/scope and can be interpreted relative to the current **query context**. If query context is unset, points to the wrong scope, or multiple scopes in the same bucket contain a `products` collection, results can diverge from expectations or the query can fail.

In a `@Query` returning full entities, the lowest-risk approach is usually `#{#n1ql.selectEntity}` so Spring Data generates `SELECT/FROM` from actual metadata.

## 4. Using `#{#n1ql.selectEntity}` When Queries Return Full Entities

In `ProductRepository`, the following method finds active products in a category:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND active = true")
List<Product> findActiveInCategory(
    @Param("category") String category
);
```

This is a **method declaration inside the `ProductRepository` interface**. `#{#n1ql.selectEntity}` is resolved by Spring Data into a `SELECT/FROM` clause matching the Repository's entity and collection.

Call:

```java
List<Product> keyboards =
    productRepository.findActiveInCategory("keyboard");
```

With the three sample documents and matching Spring Data mapping, results include KB-101 and KB-202. MS-301 has `active = false` and `category = "mouse"`, so it is excluded. The promotion document `KBDISCOUNT` resides in **a different collection**, not the source of this query.

### Why Don't You Need to Assemble the Three Variables Manually?

`#n1ql.selectEntity` not only knows the keyspace; it also builds the projection matching document mapping:

- The entity's JSON body;
- Document ID needed for `@Id`;
- CAS if the mapper uses `@Version`;
- Projection names/aliases expected by Spring Data.

To return full entities, selecting `SELECT p.sku, p.price` and trying to map into `Product` is not enough. `#n1ql.selectEntity` lowers the risk of getting either **FROM** or **metadata** wrong.

### What Is the Role of `#{#n1ql.filter}`?

`#n1ql.filter` generates the entity type/discriminator predicate according to Spring Data mapping. If a collection holds multiple Java entities, this filter prevents reading unrelated documents that happen to share field names.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND price <= $maxPrice")
List<Product> findBelowPrice(
    @Param("maxPrice") long maxPrice
);
```

**Do not confuse `filter` with bucket/scope/collection**: the keyspace identifies **the source document set**, while the discriminator identifies **the entity type within that source**. The filter also does not replace tenant predicates or authorization checks.

### Write Only One `WHERE`

```java
// Right: FROM generated by selectEntity, one WHERE, multiple conditions.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> good(String category);

// Invalid structure: selectEntity already generates SELECT/FROM.
@Query("SELECT #{#n1ql.selectEntity} "
     + "FROM #{#n1ql.collection} WHERE category = $1")
List<Product> bad(String category);
```

Never add another `SELECT`/`FROM` before or after `selectEntity`. Another error is writing `WHERE #{#n1ql.filter} WHERE category ...`, giving SQL++ two `WHERE` clauses.

## 5. When to Use `#{#n1ql.fields}` and `#{#n1ql.collection}`?

When you need to write the `SELECT/FROM` portion of a full-entity query manually, Spring Data provides `#n1ql.fields` to generate the **projection list** for mapping. Unlike `selectEntity`, it **does not emit the `SELECT` keyword or `FROM` clause**.

Example form described in Spring Data Couchbase documentation:

```java
@Query("SELECT #{#n1ql.fields} "
     + "FROM #{#n1ql.collection} "
     + "WHERE #{#n1ql.filter} AND category = $1")
List<Product> findByCategoryWithExplicitSelect(String category);
```

A crucial condition is that the shortened collection name in `FROM` resolves properly under the application's **query context**. When a full three-level query is required, build a path valid for your active version's bucket/scope/collection.

### Comparing Expressions by Scope

| Expression | Includes | Author Must Add |
| --- | --- | --- |
| `#{#n1ql.selectEntity}` | `SELECT/FROM` and required projections | `WHERE`, `ORDER BY`, business predicates as needed |
| `#{#n1ql.fields}` | Expressions inside the `SELECT` list | `SELECT`, `FROM`, `WHERE` as needed |
| `#{#n1ql.collection}` | Collection name from mapping | Keyspace levels outside query context if needed |
| `#{#n1ql.bucket}` | Bucket name from mapping | Scope/collection if targeting a sub-collection |
| `#{#n1ql.scope}` | Scope name from mapping | Bucket/collection if full keyspace is needed |

Conceptual example of a full path:

```text
bucket        scope        collection
   │           │               │
catalog  .  commerce  .       products
   └───────────┴───────────────┘
             keyspace
```

Depending on how a specific Spring Data version exposes keyspace variables, a query might assemble the path using SpEL expressions:

```java
// Pattern to verify against your active version and actual query context.
@Query("SELECT #{#n1ql.fields} "
     + "FROM #{#n1ql.bucket}.#{#n1ql.scope}.#{#n1ql.collection} "
     + "WHERE #{#n1ql.filter} AND active = true")
List<Product> findActiveWithExplicitKeyspace();
```

**Attention:** this illustrates referencing each keyspace level. Identifier escaping, `fields` aliases, and `FROM` resolution can differ across Spring Data/SDK versions. Never ship such a template to production without running integration tests comparing the final SQL++. Unless you have a specific reason to author `FROM` yourself, prefer `#{#n1ql.selectEntity}`.

### Distinguishing Keyspace Name From Query Alias

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard";
```

`p` is only a local SQL++ alias. `#n1ql.collection` is not the alias `p`; it represents the entity's collection name. If Spring Data's generated projection references a specific alias, do not arbitrarily rename the alias in `FROM` without checking mapping effects.

## 6. Query Context and Unqualified Collection Names

A SQL++ query can use a full keyspace or run with a **query context** specifying default bucket/scope. These are two distinct ways of identifying a data source:

```sql
-- Independent of query context for keyspace resolution.
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true;
```

```sql
-- Valid only when the corresponding query context is set.
SELECT p.sku
FROM `products` AS p
WHERE p.active = true;
```

In the second query, `products` is a shortened collection name. The Query Service must know the **current bucket/scope** to resolve it as `catalog.commerce.products`. If the query context is `catalog.archive`, the same `products` name points elsewhere or fails if the collection does not exist.

### Where Does Query Context Come From?

Depending on the environment, query context may be configured in Query Workbench, Couchbase SDK query statements/options, or set by Spring Data from mapping configuration. Do not assume "the app connected to bucket `catalog`" automatically means every query defaults to scope `commerce`.

When troubleshooting, verify all four elements:

1. Bucket the application connects to / targets.
2. Scope mapped on the entity or set in query context.
3. Collection mapped on the entity or written after `FROM`.
4. Permissions and indexes on **that exact** collection queried by the Query Service.

### Do Not Use `#n1ql.collection` to Guess Query Context

Knowing Spring Data yields the collection name `products` **does not prove** a shortened query will work in a raw SDK call lacking query context. Calling `Cluster.query(...)` directly through the SDK does not evaluate `#{#n1ql.collection}` SpEL and may not inherit the Spring Data Repository's context.

For tools outside Spring Data, use **full three-level keyspace paths** or explicitly set query context via that tool's API.

## 7. `@Scope`, `@Collection`, and Keyspace Changes

Spring Data Couchbase reads keyspace mapping from entities. To illustrate, a `Promotion` entity is stored at `catalog.commerce.promotions`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Scope;
import org.springframework.data.couchbase.repository.Collection;

@Document
@Scope("commerce")
@Collection("promotions")
public class Promotion {
    @Id
    private String id;
    private String code;
    private String name;
    private String category;

    public Promotion() {}

    // Getters/setters or constructors per project convention.
}
```

This Repository carries **different entity metadata** from `ProductRepository`:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;

public interface PromotionRepository
        extends CouchbaseRepository<Promotion, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $1")
    List<Promotion> findByCategory(String category);
}
```

Even though the `@Query` string looks identical to `ProductRepository`, `selectEntity` and the keyspace variables use **Promotion**'s metadata, so the Repository targets `promotions` instead of `products`. With the sample data, `promotionRepository.findByCategory("keyboard")` selects `KBDISCOUNT`, not KB-101 or KB-202.

### Changing Annotations Does Not Move Documents

Suppose you change:

```java
@Scope("commerce")
@Collection("products")
```

to:

```java
@Scope("archive")
@Collection("products")
```

Editing source code **does not automatically move stored documents** from `catalog.commerce.products` to `catalog.archive.products`. Repository methods may start querying a different collection, returning empty or unexpected data. Changing keyspaces in production requires a planned data migration, indexes, permissions, TTL, and read/write verification.

### About the `_default` Scope and Collection

Couchbase includes a default scope/collection named `_default`. Some legacy apps target the bucket directly as keyspace, whereas newer apps use custom scopes/collections:

```text
catalog._default._default
catalog.commerce.products
```

These two addresses **are not the same `products` collection**. If an entity omits `@Scope`/`@Collection`, default behavior must be verified against your configuration and Spring Data version; never assume it will use `commerce.products` just because the bucket is named `catalog`.

When migrating an app from the default collection to `commerce.products`, update mapping, Repository methods, hand-written SQL++, indexes, permissions, and migration scripts in sync. SpEL variables reduce hardcoding, yet they do not replace data migration.

## 8. Differences Between Keyspace SpEL and SQL++ Parameters

The three variables `#n1ql.bucket`, `#n1ql.scope`, and `#n1ql.collection` are **Spring expressions** for building queries. Conversely, `$1` or `$category` are **SQL++ value placeholders**. They are not interchangeable.

### Right: Binding a Business Value

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category AND price <= $maxPrice")
List<Product> findInBudget(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

If a caller invokes `findInBudget("keyboard", 1600000L)`, the result on sample data is KB-101. `$category` is the value `"keyboard"`; `$maxPrice` is the number `1600000`. The query still targets **the entity's collection**, not a collection named `keyboard`.

### Wrong: Using a Value Parameter Instead of a Collection Name

```sql
-- Not a way to choose collections dynamically.
SELECT p.sku
FROM $collection AS p
WHERE p.category = $category;
```

`$collection` is not a macro expanding into the identifier `catalog.commerce.products`. It is a value placeholder and will not modify `FROM` structure as intended.

This is also why you must never build queries by concatenating user-supplied collection names:

```java
// UNSAFE: collection name is unvalidated.
String sql = "SELECT p.sku FROM " + requestCollection
           + " AS p WHERE p.category = $category";
```

Safely binding `p.category = $category` does not fix the injection risk introduced by concatenating untrusted text into `FROM`.

### Dynamic Keyspaces Require a Trusted Choice Set

In some systems, a single application reads from multiple collections depending on business context. If you must select collections dynamically, restrict choices via an enum or application-owned mapping table:

```java
public enum CatalogView {
    ACTIVE_PRODUCTS,
    PROMOTIONS
}

public final class AllowedKeyspaces {
    private AllowedKeyspaces() {}

    public static String fullKeyspace(CatalogView view) {
        return switch (view) {
            case ACTIVE_PRODUCTS -> "`catalog`.`commerce`.`products`";
            case PROMOTIONS -> "`catalog`.`commerce`.`promotions`";
        };
    }
}
```

This is a Java 17+ example using a switch expression. Both keyspace strings are **hardcoded as application-controlled constants**, never constructed from arbitrary requests. Business values such as `category` and `maxPrice` must still be passed via parameter binding.

When an application has dedicated Repositories per entity type, dynamic keyspace construction is usually **unnecessary**: `ProductRepository` and `PromotionRepository` with separate mapping metadata are simpler and easier to test.

### Why Not Put User Input Into `#{...}`?

SpEL can insert **text into the query string** before SQL++ executes. It is not a safe value-binding mechanism if used to interpolate bucket/collection names coming from requests. Keyspace `#n1ql...` variables are safe precisely because they come from **application-controlled mapping metadata**, not arbitrary user strings.

**Security boundary:** allowlists for identifiers/syntax; `$name`/`$1` binding for values. When scopes/collections map to tenants, enforce both tenant authorization and Couchbase keyspace permissions; an allowlist alone is not a complete authorization system.

## 9. Multi-Collection Query Scenarios

A report might need products from `commerce.products` and stock events from `inventory.stock_events`. In pure SQL++, both keyspaces are specified explicitly:

```sql
SELECT p.sku,
       p.name,
       e.delta AS stockChange
FROM `catalog`.`commerce`.`products` AS p
JOIN `catalog`.`inventory`.`stock_events` AS e
  ON e.sku = p.sku
WHERE p.active = true;
```

This example assumes `stock_events` contains `sku` and `delta` fields. If one SKU has multiple stock events, the JOIN can return **multiple rows for the same product**; never assume a JOIN row equals a single `Product` entity.

### Important Limitation of `#n1ql.collection`

`#n1ql.collection` inside `ProductRepository` represents the collection mapped for **Product**; it does not emit a second collection name like `stock_events`. Multi-collection queries must specify additional sources using supported SQL++ syntax and verify permissions/indexes on **both collections**.

If the output is a `sku + stockChange` report, map it into a supported **reporting DTO/projection**, or execute the query via the SDK and build DTOs manually. Never force `#{#n1ql.selectEntity}` onto a multi-row JOIN assuming every returned row is a unique `Product` with valid CAS/ID.

### Indexes for Multi-Collection Queries

Couchbase maintains secondary indexes per keyspace. An index on `commerce.products` does not cover JOIN lookups on `inventory.stock_events` when the events side needs to scan by `sku`. Inspect `EXPLAIN` on the actual query and tune for filter/join predicates, data sizes, and output cardinality.

### Should You Use Cross-Scope Queries for Every Need?

No. For reading one product by ID, the KV path fits better. For an aggregate inventory dashboard, a SQL++ JOIN can fit the problem, provided you evaluate event volume, index latency, and freshness. For multi-document updates requiring atomicity, review transaction support and data modeling before choosing read/write strategies.

## 10. Indexes Are Tied to Keyspaces: Identical Collection Names Do Not Share Indexes

A SQL++ query typically requires a **secondary index** on the exact collection it accesses. For querying active products by category and price ceiling:

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.active = true
  AND p.price <= 1600000;
```

You can evaluate an index:

```sql
CREATE INDEX idx_products_category_active_price
ON `catalog`.`commerce`.`products`(
    category, active, price
);
```

This is a **candidate index** to benchmark against real data, not an optimal default for every workload. Field order and index needs depend on selectivity, range predicates, sorting, and actual projections.

If `catalog.archive.products` also exists, an index on `catalog.commerce.products` **does not serve `catalog.archive.products`**. Thus, querying the wrong scope can return empty, error out with "no index available", or yield unexpected numbers.

### Inspecting With `EXPLAIN`

```sql
EXPLAIN
SELECT p.sku, p.name, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = "keyboard"
  AND p.active = true
  AND p.price <= 1600000;
```

In the plan, inspect which index the Query Service chooses, estimated row counts, whether a body `Fetch` is needed, and whether extra sorting occurs.

When running `@Query` from a Repository, the final SQL++ may:

- add a type discriminator predicate via `#{#n1ql.filter}`;
- project full entities with ID/CAS via `#{#n1ql.selectEntity}`;
- include `ORDER BY`/`LIMIT` clauses and caller-supplied parameters;
- resolve keyspaces via Spring Data's scope/collection config.

Therefore, a plain `EXPLAIN SELECT p.sku` **does not always accurately represent** the cost of a Repository's full-entity mapping. Always compare against the actual query or a full equivalent SQL++ statement.

### Do Not Use Primary Indexes as a Substitute for Design

A primary index helps test simple queries in development, yet it is not the default answer for production workloads. Relying on a primary index just to "make queries run" can scan far too many documents. Designing workload-specific secondary indexes per collection keeps resource costs under control.

### Confusing Query Context Issues With Index Errors

If logs report "index not found" or queries crawl, do not immediately create extra indexes on a guessed bucket. First verify:

1. Does SQL++ actually query `catalog.commerce.products` or another keyspace?
2. Does query context in Workbench/SDK match the Spring Data environment?
3. Was the index created **on the exact target collection** and is it online?
4. Do filter predicates match index keys, including type discriminators or `ANY` expressions?
5. Does the user/service account have Query permissions and access to the index/keyspace?

## 11. Scan Consistency, TTL, CAS, and Transactions When Changing Collections

Querying the right collection is necessary, yet **does not guarantee results contain the latest writes**. Couchbase updates Query Service indexes asynchronously relative to Key/Value operations.

Example after saving a `Product`:

```java
Product saved = productRepository.save(product);

// Reading by ID via Repository API typically goes through Key/Value.
Product reread = productRepository.findById(saved.getId())
    .orElseThrow();

// Searching by category via SQL++ can depend on index freshness.
List<Product> matches =
    productRepository.findActiveInCategory("keyboard");
```

These snippets assume the entity has a `getId()` getter and the service prepared a valid `product`. Under `NOT_BOUNDED` scan consistency, the category query might miss the just-written document. `REQUEST_PLUS` instructs the Query Service to wait for indexes to process prior changes, though it may raise latency.

| Concern | Mechanism | Solved by `#n1ql.collection`? |
| --- | --- | --- |
| Choosing the right storage target | Bucket/scope/collection mapping | **Directly related** |
| Seeing new writes in searches | Query scan consistency | **No** |
| Detecting concurrent-update overwrites | CAS/`@Version` | **No** |
| Controlling when documents expire | TTL/expiry | **No** |
| Atomic multi-document updates | Couchbase transactions | **No** |
| Reducing attribute search cost | Secondary indexes | **Does not auto-create indexes** |

### TTL by Document Lifecycle

A document whose TTL expires will not live forever just because an entity remains mapped to that collection. If products live long-term while inventory events expire after 30 days, separating them into distinct collections supports independent operational policies. Still, you must explicitly configure expiry and retention; splitting collections **does not configure TTL automatically**.

### CAS When Saving Entities

`@Version` on `Product` uses CAS to detect conflicts when two actors edit the same document. Changing `@Scope`/`@Collection` targets a **different keyspace**; a document's CAS in the old collection does not automatically govern a document with the "same ID" in the new collection.

Consequently, migrating between collections requires a plan for concurrent updates rather than merely editing annotations and re-saving entities from old data.

### Do Transactions Create Keyspaces Automatically?

No. Transactions can span multiple documents/collections within Couchbase's supported scope, yet **they do not create buckets/scopes/collections**, fix an incorrect `FROM` path, or automatically migrate data after mapping changes. Design operation ordering, retries, and error-case tests explicitly.

## 12. Reactive Repositories and `CouchbaseTemplate` Use the Same Metadata

Reactive repositories use the exact same entity type with scope/collection mapping:

```java
import reactor.core.publisher.Flux;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import org.springframework.data.repository.query.Param;

public interface ReactiveProductRepository
        extends ReactiveCouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $category AND active = true")
    Flux<Product> findActiveByCategory(
        @Param("category") String category
    );
}
```

`Flux<Product>` changes the result consumption model, yet **does not change collection names or query context semantics**. The same `Product` metadata still maps to `commerce.products`, with the same type discriminator and index requirements.

### With `CouchbaseTemplate`

`CouchbaseTemplate` enables entity-mapped operations and flexible predicate construction. When using mapping-driven APIs, verify they target the entity's exact collection. When writing raw SQL++, the author remains responsible for keyspace, parameters, and projection shapes as supported by the API.

Do not assume every Template method injects the same `#n1ql.filter` or evaluates SpEL macros like Repository `@Query`. Raw SQL++ strings sent straight to the Query Service do not run `@Query`'s SpEL processor.

### With Couchbase Java SDK

An SDK example searching by category without SpEL:

```java
import java.util.List;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

public class ProductSearchService {
    private final Cluster cluster;

    public ProductSearchService(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<JsonObject> findSkus(String category) {
        String sql = """
            SELECT p.sku, p.name
            FROM `catalog`.`commerce`.`products` AS p
            WHERE p.category = $category AND p.active = true
            ORDER BY p.sku
            """;
        QueryResult result = cluster.query(
            sql,
            queryOptions().parameters(
                JsonObject.create().put("category", category)
            )
        );
        return result.rowsAsObject();
    }
}
```

This example uses Java 17+ for text blocks; `Cluster` must be configured and reused across the app's lifecycle. The SQL++ string **explicitly specifies bucket/scope/collection**, while `$category` is a value placeholder. The SDK does not substitute `#{#n1ql.collection}` because it is not a Spring Data Repository.

If you need full `Product` entities instead of `JsonObject` rows with two fields, use the proper mapping/entity mechanism or fetch full metadata with a verified strategy; never assume a DTO with `sku` and `name` is a full entity carrying ID/CAS.

## 13. Common Errors When Choosing Bucket, Scope, and Collection

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Workbench returns expected data, Repository returns empty | Different query context, mapped collection, or discriminator | Check actual SQL++, `@Scope`/`@Collection`, and type key |
| SQL++ rejects `#{#n1ql.collection}` | Raw SpEL sent straight to Query Workbench/SDK | Use SpEL only inside Spring Data `@Query`; use pure SQL++ paths in Workbench |
| `FROM products` fails to resolve keyspace | Missing query context or wrong bucket/scope | Use full three-level keyspace or set query context properly |
| Index exists yet query reports missing index | Index resides on a different collection/scope than `FROM` | Verify index path and actual target keyspace |
| Changing `@Collection("products")` to `@Collection("archived_products")` loses data | Changing mapping does not move documents | Run data migration and create indexes on the new collection |
| `#n1ql.bucket` points to right bucket yet query still fails | Bucket alone is not a collection in a custom scope | Check `#n1ql.scope`, `#n1ql.collection`, and query context |
| Query returns a `Promotion` document instead of `Product` | Raw SQL++ uses shared collection/fields without type filter | Use proper entity Repository, `#n1ql.filter`, or trusted type check |
| `SELECT *` returns JSON but entity lacks ID/CAS | Projection violates full-entity contract | Use `#n1ql.selectEntity` or a library-supported entity projection |
| `@Query` has two `FROM` clauses | Added `FROM` after `#n1ql.selectEntity` | Start with the macro or write `SELECT #{#n1ql.fields} FROM ...` |
| Using `FROM $collection` fails to work as expected | SQL++ placeholders are values, not identifiers | Derive keyspace from metadata or allowlist to build controlled syntax |
| Tenant A query reads tenant B data | Correct collection specified without tenant predicate | Enforce access control on both KV and SQL++, not just keyspace |
| JOIN query multiplies rows for one SKU | Events collection has multiple records per SKU | Use a DTO/report or aggregate per business logic; don't treat rows as entities |
| SDK API does not understand `#n1ql.filter` | SDK lacks Spring Data's SpEL context | Write pure SQL++ matching actual schema/type mapping |
| Read by ID finds document, `@Query` misses it | Index updates asynchronously per consistency | Use KV when ID is known or configure suitable scan consistency |
| Querying identically named collections in two scopes gives different results | Shortened `FROM` depends on query context | Specify full three-level keyspace and verify environments |
| Changing scope hierarchy breaks old tests | Test environment lacks matching scope/collection/indexes | Synchronize keyspaces, migrations, permissions, and indexes across environments |

### Ordered Troubleshooting Workflow

1. **Identify the source document:** Which ID, JSON body, and collection does the document actually live in?
2. **Identify mapping:** Which entity does the Repository manage, are `@Scope`/`@Collection` right, and what bucket is configured?
3. **Identify SpEL:** Were `selectEntity`, `fields`, `bucket`, `scope`, `collection`, and `filter` resolved accurately by Spring Data?
4. **Identify final SQL++:** Where does `FROM` point, and are aliases, type discriminator, tenant filter, and parameters right?
5. **Identify query context:** Is a shortened collection name used? Do Workbench, Spring Data, and SDK share the same context?
6. **Identify operations:** Permissions, indexes, `EXPLAIN`, TTL, scan consistency, and recent writes.

When logging queries, mask sensitive user/tenant info and parameter values per security policy. SQL++ statements can help verify data sources, yet document bodies or access keys should never be logged indiscriminately.

## 14. Practice Exercises With Answers

The following exercises use the sample data from Section 2. When testing Repositories, save documents via your project's Spring Data converter for compatible discriminators and create required indexes. Calculations/outcomes below are derived from the sample data, not executed against a live cluster in this article.

### Exercise 1 — Write a Full Keyspace Path

**Requirement:** Find SKU and price of active products in bucket `catalog`, scope `commerce`, collection `products`.

```sql
SELECT p.sku, p.price
FROM `catalog`.`commerce`.`products` AS p
WHERE p.active = true
ORDER BY p.sku;
```

**Answer:** Two rows: KB-101 (1,450,000) and KB-202 (1,950,000). MS-301 is excluded due to `active = false`. `KBDISCOUNT` does not appear because it sits in the `promotions` collection.

### Exercise 2 — Write `@Query` Without Hardcoding `FROM`

**Requirement:** Repository returns full `Product` entities for a caller-supplied category using a mapping-compatible projection.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category")
List<Product> findByCategoryMapped(
    @Param("category") String category
);
```

**Answer:** Calling `findByCategoryMapped("keyboard")` finds KB-101 and KB-202. `selectEntity` generates entity `SELECT/FROM`; `filter` filters type; `$category` binds the value. You do not need to write bucket/scope/collection names manually in this method.

### Exercise 3 — Distinguish `selectEntity` and `fields`

**Requirement:** Which of the following forms is valid for `List<Product>`?

```java
// A
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true")
List<Product> queryA();

// B
@Query("SELECT #{#n1ql.fields} "
     + "FROM #{#n1ql.collection} "
     + "WHERE #{#n1ql.filter} AND active = true")
List<Product> queryB();

// C
@Query("SELECT #{#n1ql.selectEntity} "
     + "FROM #{#n1ql.collection} "
     + "WHERE active = true")
List<Product> queryC();
```

**Answer:** A is the simple pattern suited for full entities. B illustrates supplying `SELECT/FROM` manually, though you must verify query context and version. C is wrong because `selectEntity` already emits `SELECT/FROM` and cannot be nested inside `SELECT`.

### Exercise 4 — How Does Query Context Change the Data Source?

**Scenario:** Two collections exist: `catalog.commerce.products` and `catalog.archive.products`. A query reads:

```sql
SELECT p.sku
FROM `products` AS p;
```

**Answer:** You cannot conclude it reads `commerce.products` from this SQL++ alone. Output depends on query context; without a suitable context it can error, and with a different context it reads different data. Use the three-level keyspace for certainty, or set query context explicitly and test.

### Exercise 5 — Select a Collection Dynamically Safely

**Scenario:** A user sends `collection=promotions` over HTTP. Should you interpolate this string into `FROM` via `String.concat` or SpEL?

**Answer:** No. User-supplied input must never become a SQL++ identifier without strict validation. When business rules allow two choices, map a fixed enum/allowlist to the two application-approved keyspaces while enforcing authorization. Search values like `category` or `maxPrice` must still use `$name` binding.

### Exercise 6 — Fix a Query Misusing a Placeholder

**Prompt:**

```sql
SELECT p.sku
FROM $collection AS p
WHERE p.category = $category;
```

**Fixed Answer:** Pick `FROM` with a fixed keyspace:

```sql
SELECT p.sku
FROM `catalog`.`commerce`.`products` AS p
WHERE p.category = $category;
```

Then let SDK/Repository bind `$category` as a **value**. Never bind `$collection` to substitute a collection name.

### Exercise 7 — Index on Which Collection?

**Requirement:** Two collections named `products` exist in scopes `commerce` and `archive`. App queries always search active products in `commerce.products` by `category` and `price`. Propose an index to evaluate.

```sql
CREATE INDEX idx_commerce_products_filter
ON `catalog`.`commerce`.`products`(
    category, active, price
);
```

**Analysis Answer:** The index lives on `commerce.products`, not `archive.products`. Run `EXPLAIN` on the exact query, also factoring in type filters and entity projections. Do not declare this index optimal before testing on real metrics.

### Exercise 8 — Distinguish ID Readback From Category Query

**Scenario:** You just saved KB-404 into `catalog.commerce.products`. `findById("product::KB-404")` reads the document, yet `@Query` searching by category misses it.

**Answer:** First confirm mapping and collection path. If both are right, the likely cause is **index lag** under `NOT_BOUNDED` scan consistency. Consider `REQUEST_PLUS` when fresh results are required, or use KV when ID is known. Changing `#n1ql.collection` to another string does not solve index freshness.

### Exercise 9 — When Is a Projection Needed Instead of Full Entities?

**Requirement:** Join `commerce.products` with `inventory.stock_events` to return SKUs and stock changes, potentially with multiple events per SKU. Should you return `List<Product>` using `selectEntity`?

**Answer:** Typically no. JOIN results are **summary rows**, potentially yielding multiple rows per product. Use a matching DTO/projection or JSON row mapping for `sku` and `stockChange`, without assuming every row carries the document ID/CAS of a unique entity.

### Exercise 10 — Pre-Migration Checklist Across Scopes

**Requirement:** Move `Product` from `catalog._default._default` to `catalog.commerce.products`. Draft a minimal checklist before editing annotations.

**Reference Answer:** Identify source/target documents and IDs; create target scope/collection; migrate data preserving type mapping and CAS/TTL per policy; create target indexes and permissions; update Repository/Template/SDK queries; test ID reads and `@Query`; verify scan consistency; prepare rollback and handle concurrent writes. Editing `@Collection` alone does not perform migration.

## 15. Self-Check Questions

1. **Which level does `#n1ql.bucket` represent?** The mapped bucket per metadata, not the full three-level path.
2. **What is `#n1ql.scope` used for?** Identifying the entity's scope per Spring Data.
3. **Is `#n1ql.collection` a SQL++ alias like `p`?** No, it represents the entity's collection name.
4. **What is the full product keyspace in this lesson?** `catalog.commerce.products`.
5. **How does `selectEntity` differ from the three keyspace variables?** It generates `SELECT/FROM` and projections needed for full entities; keyspace variables only represent source name components.
6. **Does `fields` add `FROM` automatically?** No; you must write `SELECT/FROM` and verify context if used standalone.
7. **Can `$category` replace `#n1ql.collection`?** No; one is a bound value, while the other is an identifier resolved by Spring Data.
8. **Why might `FROM products` fail to target the right collection?** It omits bucket/scope and depends on query context.
9. **Why might a query report missing index even though an index exists?** The query may target a different keyspace from where the index was built.
10. **Does changing `@Collection` move existing data automatically?** No.
11. **Does `#n1ql.filter` replace tenant and authorization predicates?** No; it primarily filters entity type.
12. **Does SDK `Cluster.query` resolve `#{#n1ql.bucket}`?** No; that is a Spring Data expression.
13. **Do reactive repositories alter collection names automatically?** No; mapping still determines the keyspace.
14. **Are CAS and TTL configured through `#n1ql.scope`?** No; those are document versioning and expiration mechanisms.
15. **When you have a document ID and need fast reads, must you use SQL++?** No; Key/Value is typically more suitable.

## Official References

- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, `#n1ql` SpEL, entity projections, and parameters.
- [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): mapping bucket, scope, and collection in domain objects and Repositories.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Id`, `@Version`, and document metadata.
- [Couchbase Server — Buckets, Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html): multi-level data organization model.
- [Couchbase Server — SQL++ SELECT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/selectintro.html): keyspace in `FROM` and query structure.
- [Couchbase Server — Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing.html): keyspace-scoped indexes and plan analysis.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): parameterization, query context, and SDK querying.

**Remember:** **`#{#n1ql.bucket}`, `#{#n1ql.scope}`, and `#{#n1ql.collection}` are SpEL expressions representing keyspace levels from Spring Data Couchbase metadata**; they are neither SQL++ value parameters nor a way to inject arbitrary sources from HTTP requests. For full-entity `@Query` methods, prefer **`#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND ...`** to preserve projections and document types. When writing `FROM` manually, verify query context, exact bucket/scope/collection, permissions, and target indexes before tuning performance, scan consistency, TTL/CAS, and transactions.
