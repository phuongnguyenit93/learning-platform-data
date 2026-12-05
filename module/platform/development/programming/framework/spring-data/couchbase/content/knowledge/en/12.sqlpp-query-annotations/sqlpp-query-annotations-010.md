# #n1ql.filter and Filtering the Right Entity Type in Spring Data Couchbase

> **Goal:** Understand how `#{#n1ql.filter}` helps Spring Data Couchbase restrict documents by **entity type**; distinguish discriminators from Couchbase metadata, business predicates, and authorization predicates; write proper `@Query` statements when multiple document types share a collection; handle documents lacking a type field; and verify results with Repositories, indexes, or reactive APIs.

In the **SPRING_DATA_COUCHBASE** module, Spring Data maps Java objects to JSON documents in a Couchbase **bucket/scope/collection**. Repositories and `CouchbaseTemplate` provide mapped document access; SQL++ queries allow searching by attributes, nested JSON, and arrays. When the document ID is already known, the Key/Value path is usually appropriate; when searching by conditions, the Query Service executes SQL++ using indexes.

Because Couchbase stores semi-structured JSON, a single collection can contain multiple **data types**. For instance, a `documents` collection might hold both `Product` and `Promotion`. Both documents may have a `category` field, yet one is a product for sale while the other is a promotional campaign. A Repository returning `Product` should not accidentally read `Promotion` documents just because both match `category = "keyboard"`.

Spring Data Couchbase provides the **Spring Expression Language (SpEL)** expression `#{#n1ql.filter}` to generate a filter condition based on the entity type metadata managed by mapping. The `n1ql` name is kept from the legacy **N1QL** name; the Couchbase query language is now called **SQL++**.

**Distinguish three questions:**

| Question | Mechanism to Consider | Example |
| --- | --- | --- |
| Is this a `Product` entity document? | **Type discriminator**, assisted by `#{#n1ql.filter}` | Excludes `Promotion` when querying `ProductRepository` |
| Is this an active keyboard product? | **SQL++ business predicate** | `category = $category AND active = true` |
| Is the caller allowed to view this document? | Application **authorization/tenant filter** | `tenantId = $trustedTenantId`, role-based access rules |

**`#n1ql.filter` only answers the entity-type question** per mapping rules. It does not check active flags, user permissions, tenant boundaries, or business identifiers.

## 1. Sample Dataset: Multiple Document Types in One Collection

Suppose an application uses bucket `catalog`, scope `commerce`, and collection `documents`. Two entity types, `Product` and `Promotion`, are stored together here to illustrate the problem. This is an **illustrative design**, not a recommendation that every system mix all entities into a single collection.

**Document ID: `product::KB-100` — product**

```json
{
  "_class": "catalog-product",
  "sku": "KB-100",
  "category": "keyboard",
  "name": "TKL Mechanical Keyboard",
  "price": 1500000,
  "active": true,
  "tenantId": "shop-a"
}
```

**Document ID: `product::KB-200` — product**

```json
{
  "_class": "catalog-product",
  "sku": "KB-200",
  "category": "keyboard",
  "name": "Wireless Keyboard",
  "price": 1900000,
  "active": false,
  "tenantId": "shop-a"
}
```

**Document ID: `product::KB-300` — product belonging to another tenant**

```json
{
  "_class": "catalog-product",
  "sku": "KB-300",
  "category": "keyboard",
  "name": "Compact Keyboard",
  "price": 950000,
  "active": true,
  "tenantId": "shop-b"
}
```

**Document ID: `promotion::BLACKFRIDAY` — promotional campaign**

```json
{
  "_class": "catalog-promotion",
  "code": "BLACKFRIDAY",
  "category": "keyboard",
  "name": "Keyboard Promotion",
  "active": true,
  "discountRate": 0.15,
  "tenantId": "shop-a"
}
```

**Document ID: `legacy::KB-OLD` — manually imported data, missing type**

```json
{
  "sku": "KB-OLD",
  "category": "keyboard",
  "name": "Legacy Model Keyboard",
  "price": 400000,
  "active": true,
  "tenantId": "shop-a"
}
```

The values `"_class": "catalog-product"` and `"_class": "catalog-promotion"` above **illustrate** a configuration using type aliases in Spring Data. **Do not assume every real application uses these exact strings**: discriminator values may be full class names, aliases, or another field name depending on mapping configuration. When manually inserting JSON outside Spring Data, ensure type information is compatible with the converter.

If you run a SQL++ query without type filtering:

```sql
SELECT META(d).id AS documentId,
       d.category,
       d.name
FROM `catalog`.`commerce`.`documents` AS d
WHERE d.category = "keyboard"
ORDER BY documentId;
```

then **all five** documents can be selected: three `Product` documents, one `Promotion`, and one legacy document without a discriminator. Yet `ProductRepository` must return only the entity type it manages and cannot treat the `category` field as proof that a document is a `Product`.

### Why Can Two Data Types Share the Same Field Names?

Documents are JSON: field names like `name`, `category`, and `active` are not reserved for one Java class. Any document can contain those fields. If a filter only checks:

```sql
WHERE d.category = "keyboard" AND d.active = true
```

then `Promotion` can still match. For a repository expected to return `Product`, an **entity type** predicate must be applied independently of business predicates.

## 2. What Is a Type Discriminator? Is It Couchbase Metadata?

A **discriminator** is document-type metadata used by Spring Data during object mapping. Under common default settings, Spring Data writes a JSON property such as `_class` when saving an entity.

Do not confuse this field with Couchbase's **built-in metadata**:

| Characteristic | `_class` Discriminator (Common) | `META(d)` Metadata |
| --- | --- | --- |
| Where is it located? | Typically a JSON body field | Metadata managed by Couchbase outside the body |
| Purpose | Helps identify/reconstruct the Java type | ID, CAS, expiration, and document metadata |
| How can it be read? | `d._class` if stored under that field | `META(d).id`, `META(d).cas` |
| Depends on Spring Data converters? | Yes | Independent of Java class names |
| `#n1ql.filter` typically relies on | Mapping **type discriminator** | Not a CAS/ID comparison |

Observation query example:

```sql
SELECT META(d).id AS documentId,
       META(d).cas AS documentCas,
       d._class AS storedType,
       d.category
FROM `catalog`.`commerce`.`documents` AS d
WHERE d.category = "keyboard";
```

In the sample documents, `storedType` can be `"catalog-product"`, `"catalog-promotion"`, or **MISSING** (legacy document). `META(d).id` still holds an ID for every document. `META(d).cas` holds the current Couchbase-managed value; it is not a field denoting entity type.

**Two things to remember:**

- The type field written by Spring Data **can change depending on converter configuration**, whereas `META(d).id` is the actual document key.
- `_class` can be a valid JSON field, yet **you should not hardcode assumptions about it** when the Repository mapping expression `#{#n1ql.filter}` is available.

## 3. Defining Two Entities Sharing a Collection

The illustrative Java example uses `@TypeAlias` to assign short type names. In Spring Data, aliases avoid tying stored data to fully qualified Java class names, though mapping and converter configuration must still stay consistent.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@TypeAlias("catalog-product")
@Scope("commerce")
@Collection("documents")
public class Product {
    @Id
    private String id;
    private String sku;
    private String category;
    private String name;
    private Long price;
    private Boolean active;
    private String tenantId;

    public Product() {}
    // Add getters/setters or constructors per project convention.
}
```

Promotion entity sharing the same scope/collection:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@TypeAlias("catalog-promotion")
@Scope("commerce")
@Collection("documents")
public class Promotion {
    @Id
    private String id;
    private String code;
    private String category;
    private String name;
    private Boolean active;
    private Double discountRate;
    private String tenantId;

    public Promotion() {}
    // Add getters/setters or constructors per project convention.
}
```

Bucket `catalog` is selected from Spring Data connection configuration. `@Scope` and `@Collection` route both entities to the same `documents` collection. When saved properly via converters, Spring Data writes the discriminator matching each entity's alias.

**Technical note:** `@TypeAlias` works properly only when Spring Data is aware of the entity and the mapping context/converter is configured properly. Verify the actual type field after saving a sample document; never assume every version or custom converter writes `_class` with the exact same value.

## 4. Where Does `#{#n1ql.filter}` Appear in `@Query`?

In a Repository method returning **full entities**, Spring Data Couchbase provides the standard pattern:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends CouchbaseRepository<Product, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $category")
    List<Product> findByCategoryWithTypeFilter(
        @Param("category") String category
    );
}
```

Call:

```java
List<Product> keyboards =
    repository.findByCategoryWithTypeFilter("keyboard");
```

With sample data saved consistently via Spring Data mapping and type aliases, the business list contains the three products **KB-100**, **KB-200**, and **KB-300**. The `Promotion` document with `category = "keyboard"` is not of type `Product`. The legacy `KB-OLD` document lacking a matching discriminator may also be excluded depending on how Spring Data builds the type filter.

### Reading the Three Layers of the Query Properly

```text
#{#n1ql.selectEntity}  WHERE  #{#n1ql.filter}   AND  category = $category
└───── Spring Data ───┘         └─────┬──────┘       └────────┬────────┘
  Generate SELECT/FROM          Type condition        Business condition
                                (Spring Data)         (bound value)
```

- `#{#n1ql.selectEntity}` generates the `SELECT/FROM` portion suited for entity mapping, including info needed for ID and CAS.
- `WHERE` is the SQL++ keyword placed **once** by the author.
- `#{#n1ql.filter}` is SpEL generating **the entity-type condition** managed by Spring Data.
- `AND category = $category` is the business condition, with `$category` bound from `@Param("category")`.

**Do not add another `WHERE` keyword right before `AND category ...`** when `WHERE #{#n1ql.filter}` is already present. A SQL++ statement has only one `WHERE` clause, inside which multiple predicates combine with `AND`/`OR`.

### Illustrating SQL++ Meaning After Spring Data Resolves SpEL

There is no reason to hardcode the string generated by `#n1ql.filter`, yet under the illustrative `_class` model, its business-level logical equivalent looks like:

```sql
-- Illustrative meaning only; NOT a guarantee of the exact SQL++ generated by Spring Data.
SELECT META(d).id AS documentId, d.sku, d.category
FROM `catalog`.`commerce`.`documents` AS d
WHERE d._class = "catalog-product"
  AND d.category = "keyboard";
```

**Do not copy this illustrative query as a fixed definition of `#n1ql.filter`.** Spring Data may use a different discriminator property name, different type expression, or handle entity hierarchies differently depending on metadata and version. What matters is that the Repository adds a **type filter** that a plain `WHERE category = ...` does not express.

### Writing It for Another Repository

When a Repository manages `Promotion`, the same pattern uses `Promotion`'s mapping:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.Query;
import org.springframework.data.repository.query.Param;

public interface PromotionRepository
        extends CouchbaseRepository<Promotion, String> {

    @Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
         + "AND category = $category")
    List<Promotion> findByCategory(
        @Param("category") String category
    );
}
```

Calling `promotionRepository.findByCategory("keyboard")` should return only documents of type `Promotion`, which in the sample data is `BLACKFRIDAY`. **Identical business predicates do not yield identical result sets**, because each Repository carries its own entity metadata.

## 5. Combining Type Filters With Business Predicates

`#n1ql.filter` does not check `active` on its own. To fetch active keyboard products:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "AND active = true")
List<Product> findActiveByCategory(
    @Param("category") String category
);
```

In the sample data, **KB-100** and **KB-300** are active `Product` documents in `keyboard`; KB-200 is excluded because `active = false`. `Promotion BLACKFRIDAY` has `active = true` and `category = "keyboard"` yet is still not a `Product`.

### Differences Between Type Filter, `WHERE`, and Projection

| Component | Effect | What It Does Not Do Automatically |
| --- | --- | --- |
| `#{#n1ql.filter}` | Identifies which entity type a document belongs to | Does not check active status, price, or access permissions |
| `AND active = true` | Filters business status | Does not distinguish `Product` from `Promotion` |
| `AND category = $category` | Filters category by caller input | Does not enforce type discrimination |
| `#{#n1ql.selectEntity}` | Projects fields/metadata needed to hydrate the entity | Does not replace `WHERE` predicates |

A query with only `WHERE #{#n1ql.filter}` can return **every document of that entity type**, including disabled ones or ones belonging to other tenants. Never confuse "right entity type" with "authorized for the current operation".

### Parenthesizing `OR` Conditions Properly

Suppose you need active `Product` records that are either in the keyboard category **or** priced at most 1 million. The following can violate intent:

```java
// NOT as intended: an OR branch can bypass the type filter.
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true AND category = $category "
     + "OR price <= $maxPrice")
List<Product> incorrectOr(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

SQL++ evaluates `AND` before `OR`. Therefore, the `price <= $maxPrice` branch can evaluate independently of the discriminator. If a document of another type happens to have a `price` field matching the threshold, it can slip into the result set before the mapper attempts to instantiate `Product`.

The right way is to **keep all business `OR` conditions parenthesized after the type filter**:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND active = true "
     + "AND (category = $category OR price <= $maxPrice)")
List<Product> findActiveMatchingCategoryOrPrice(
    @Param("category") String category,
    @Param("maxPrice") long maxPrice
);
```

With the sample data and call `("keyboard", 1000000L)`, the active `Product` results are KB-100 and KB-300. KB-200 is inactive. The `Promotion` document is excluded by the discriminator.

**Maintenance rule:** whenever adding `OR`, `ANY`, or complex conditions, place parentheses so that **every valid branch must pass through the entity type filter** and security constraints.

## 6. Type Filters Are Not Tenant Filters or Authorization

In the sample data, `KB-100` and `KB-200` belong to `tenantId = "shop-a"`, while `KB-300` belongs to `tenantId = "shop-b"`. All three carry type `Product`.

If a request from `shop-a` calls:

```java
repository.findByCategoryWithTypeFilter("keyboard");
```

then **`#n1ql.filter` does not filter out `shop-b`'s products**. The type discriminator only identifies entity type; it does not prove the caller is allowed to see the document.

In a multi-tenant model, the tenant requirement must be bound from an **authenticated security context**, never blindly trusted from a client-supplied parameter:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND tenantId = $tenantId "
     + "AND category = $category "
     + "AND active = true")
List<Product> findVisibleActiveProducts(
    @Param("tenantId") String trustedTenantId,
    @Param("category") String category
);
```

Illustrative service:

```java
public List<Product> listVisibleKeyboards() {
    String tenantId = currentTenantProvider.requireAuthorizedTenant();
    return productRepository.findVisibleActiveProducts(
        tenantId, "keyboard"
    );
}
```

`currentTenantProvider` is merely an illustrative dependency name; real applications must obtain the tenant from authentication/authorization context and enforce tenant checks on writes, ID reads, and other queries as well. There is no built-in default method named `requireAuthorizedTenant()` in Spring Data.

For a caller authorized for `shop-a`, the result leaves only **KB-100**. KB-200 is excluded as inactive; KB-300 is excluded for belonging to another tenant; `Promotion` is excluded by `#n1ql.filter`.

### A Tenant Filter Still Is Not Complete Authorization

If the system has multiple permission tiers—for example, draft products visible only to admins—additional role predicates or access policies are needed. Filtering solely by `tenantId` is insufficient when a caller is not permitted to view every document inside a tenant.

KV `findById` operations do not automatically inherit `WHERE` clauses from `@Query`. Therefore, both **ID-based access paths** and **attribute-based search paths** must be secured. `#n1ql.filter` is not a security isolation mechanism replacing access-control design.

## 7. When Documents Lack a Discriminator or Have a Mismatched Discriminator

Couchbase documents can originate from multiple sources: Spring Data apps, Couchbase SDKs, Query Workbench, CSV/JSON import jobs, or legacy software versions. Different writers **do not necessarily share the same converter and type key**.

In the sample dataset, `legacy::KB-OLD` lacks `_class`. Pure SQL++:

```sql
SELECT META(d).id AS id,
       d.sku,
       d.category,
       d._class AS storedType
FROM `catalog`.`commerce`.`documents` AS d
WHERE d.category = "keyboard";
```

returns the legacy document even without `storedType` in the JSON output, because `d._class` evaluates to **MISSING**. However, a Spring Data query with a type filter may skip this document.

### Diagnostic Table by Data State

| Document | Classification Field | `category = "keyboard"` | `Product` Repository With Type Filter |
| --- | --- | --- | --- |
| KB-100 | Alias `catalog-product` | TRUE | Matches |
| KB-200 | Alias `catalog-product` | TRUE | Matches |
| KB-300 | Alias `catalog-product` | TRUE | Matches, though still requires tenant filter |
| BLACKFRIDAY | Alias `catalog-promotion` | TRUE | Excluded by type |
| KB-OLD | `MISSING` | TRUE | May be excluded for lacking type key |

These outcomes reflect **the type mapping model in this lesson**, not a guarantee for every custom converter. When Repository and Workbench return different counts, do not rush to delete `#n1ql.filter`: investigate the root cause of inconsistent data.

### Verification Steps

1. Save **one** `Product` using `ProductRepository.save(...)` itself in a test environment.
2. Read the JSON body in Query Workbench and inspect the actual type field stored on that newly saved document.
3. Compare it against documents imported via SDK, scripts, or older versions.
4. Confirm the Repository targets the exact bucket/scope/collection.
5. Run the `@Query` with `#n1ql.filter` alongside an equivalent pure SQL++ statement for business predicates to compare.
6. If discrepancies appear, inspect aliases, type-key config, and how converters handle classes/hierarchies before modifying data.

### Strategies for Handling Legacy Data

When older data lacks a type discriminator, evaluate three approaches:

- **Normalize the data:** migrate documents into the format expected by the Spring Data converter via a tested migration workflow.
- **Separate collections:** place each document type into its own collection to reduce schema ambiguity, while keeping appropriate mapping metadata and query predicates.
- **Dedicated legacy access path:** use controlled SDK/SQL++ queries to read and transform legacy records rather than forcing untyped records through a full-entity Repository with a different contract.

Never bulk-patch `_class` to a fixed string just to make a query return rows: you could turn documents of another type into fake `Product` records or break older applications still relying on the old discriminator.

If migration updates documents individually, account for **CAS**, audit logs, idempotency, and concurrent traffic. Before changing type keys, back up data per your system's operational procedures and test in an isolated environment.

## 8. `@TypeAlias`, Class Renames, and Entity Inheritance

Without an alias, Spring Data typically stores the Java class name in the type field; for instance, a value might resemble `com.example.catalog.Product`. If you rename the package or class after deployment, older documents can hold a name that no longer matches the new mapping.

`@TypeAlias("catalog-product")` lets you store a more stable type name, yet **it does not automatically migrate old documents** from full class names to the alias. After introducing an alias, verify that converters recognize both old and new formats or perform a compatible migration.

### Renaming an Entity Without Renaming the Business Type

Suppose class `Product` is later renamed to `CatalogItem`:

```java
@Document
@TypeAlias("catalog-product")
@Scope("commerce")
@Collection("documents")
public class CatalogItem {
    @Id
    private String id;
    private String category;

    public CatalogItem() {}
    // getters/setters...
}
```

If the system already used the alias consistently and converters recognize the new class, renaming the Java class **can cause less type-key churn** than storing FQCNs. Still, test both reading old documents and `#n1ql.filter` in the new Repository; do not treat `@TypeAlias` as an automatic class-migration guarantee.

### Class Hierarchies and Interfaces

Suppose `DigitalProduct extends Product` or a Repository manages a parent type. Some mappers can use type information to instantiate subtypes, whereas a Repository's `#n1ql.filter` condition may be generated from metadata of the managed entity type.

Do not assume `ProductRepository` always finds **every subtype** merely because Java inheritance exists. Test each scenario explicitly:

- Documents carrying only `Product`'s type alias.
- Documents carrying `DigitalProduct`'s type alias.
- Whether the Repository returns `Product` or a subclass.
- Collection containing documents with matching field names outside the hierarchy.

When business logic needs to query across all subtypes, pick a mapping strategy or dedicated query aligned with your **Spring Data version**, instead of relying on a hand-written alias equality check that ignores the type hierarchy.

### Customizing the Type Key

Some projects rename the type discriminator field or configure a custom converter. If `_class` is replaced with another key, hand-written SQL++ like `WHERE d._class = "..."` will become semantically wrong or return empty.

At the Repository layer, `#{#n1ql.filter}` helps because it binds to Spring Data's mapping metadata, avoiding hardcoded keys and values. However, if you write `SELECT/FROM` manually, ensure both keyspace and filter still resolve accurately under custom configurations.

## 9. `#n1ql.selectEntity`, `#n1ql.fields`, and Result Shape

In an entity-returning `@Query`, the type filter only decides **which documents** are selected. Mapping the output still needs an appropriate projection. Full pattern:

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1")
List<Product> findProducts(String category);
```

`#{#n1ql.selectEntity}` generates the **`SELECT/FROM`** portion from mapping; it is not merely a collection name. It includes the expressions required to hydrate the entity, including ID/CAS per Spring Data's mechanism.

If you need to write `SELECT/FROM` manually using syntax supported by your version's docs, you can use `#{#n1ql.fields}` to generate **the field list**, not the entire query:

```java
@Query("SELECT #{#n1ql.fields} "
     + "FROM #{#n1ql.collection} "
     + "WHERE #{#n1ql.filter} AND category = $1")
List<Product> findProductsWithExplicitSelect(String category);
```

This illustrates documented Spring Data syntax; when configuring scope/collection or query context, verify that `#n1ql.collection` points to the right keyspace. For typical entity queries, `#n1ql.selectEntity` is shorter and less error-prone.

### Combinations to Avoid

| Declaration | Issue |
| --- | --- |
| `SELECT #{#n1ql.selectEntity} FROM ...` | Layers `SELECT/FROM` keywords onto a macro that already produces them |
| `#{#n1ql.fields} WHERE ...` | Missing `SELECT` and `FROM` |
| `SELECT * FROM ... WHERE ...` returning `List<Product>` | Row shape and metadata may violate the full-entity mapping contract |
| `#{#n1ql.selectEntity} WHERE category = $1` without type filter | SQL++ may be valid, yet loses document-type enforcement |
| `#{#n1ql.selectEntity} WHERE #{#n1ql.filter} AND ...` | Consistent pattern for full entities with business predicates |

`SELECT *` and `SELECT d.*` are valid SQL++ projections in appropriate contexts, yet **they do not automatically provide the ID/CAS aliases and metadata Spring Data needs to reconstruct full entities**.

### When the Query Does Not Return Full Entities

If you only need a report:

```sql
SELECT d.category AS category, COUNT(*) AS total
FROM `catalog`.`commerce`.`documents` AS d
WHERE d._class = "catalog-product"
GROUP BY d.category;
```

each row is a group summary, **not a `Product` document** with its own ID/CAS. Do not use `#n1ql.selectEntity` to force `GROUP BY COUNT(*)` results into `List<Product>`.

You can design a DTO/projection:

```java
public record CategoryCount(String category, long total) {}
```

Map results using the verified API mechanism of your Spring Data version or the Couchbase Java SDK. When writing scalar/aggregate SQL++ manually, decide whether to include the discriminator based on **report scope**: counting `Product` documents alone differs from counting all documents in the collection.

## 10. Indexes for Discriminator and Business Predicates

`#n1ql.filter` ensures queries select the right document type, yet **it does not create secondary indexes automatically**. When querying products by type, tenant, category, and status via SQL++, the Query Service needs an access path matching the workload.

Example illustrative index with type key `_class`:

```sql
CREATE INDEX idx_documents_type_tenant_category_active
ON `catalog`.`commerce`.`documents`(
    _class,
    tenantId,
    category,
    active
);
```

This index only makes sense when data actually uses `_class` as the type key and queries regularly filter those properties. With a custom type discriminator field, the index expression must match it. Key ordering also depends on selectivity, equality vs. range filters, sorting, and other queries, so **do not treat this as a universally mandatory optimal index**.

To examine the plan, use `EXPLAIN`:

```sql
EXPLAIN
SELECT d.sku, d.category, d.price
FROM `catalog`.`commerce`.`documents` AS d
WHERE d._class = "catalog-product"
  AND d.tenantId = "shop-a"
  AND d.category = "keyboard"
  AND d.active = true;
```

This `EXPLAIN` example uses the discriminator matching the simulated dataset; to evaluate a real Repository, inspect **the final SQL++** generated by Spring Data, including the `#n1ql.filter` expression and entity `SELECT` projection. The query optimizer may choose a different index if data statistics, query context, or projections differ.

### Standard Indexes and Documents Missing the Type Key

A secondary index whose leading key is `_class` may not index documents where the leading key is **MISSING**. That is not necessarily a bug if the index's goal is accelerating Spring Data queries that **only fetch typed documents**.

However, when hunting for legacy documents missing a type key via:

```sql
SELECT META(d).id
FROM `catalog`.`commerce`.`documents` AS d
WHERE d._class IS MISSING;
```

an index on `_class` may **not support that condition efficiently**. Migration or data-quality audits have different indexing needs from routine Repository queries. Never conclude no legacy documents exist simply because a particular index or plan is ill-suited.

### When Should You Split Collections?

If `Product` and `Promotion` have very different indexing needs, largely disjoint schemas, or distinct TTL lifecycles, separating them into **two dedicated collections** can make design, access control, and operations much clearer. Still, splitting collections does not replace `#n1ql.filter` in existing `@Query` definitions; Repositories still require matching mapping and syntax.

When deciding to split collections, consider:

- Bucket/scope/collection naming conventions per domain.
- Index creation and maintenance overhead per collection.
- Access permissions and multi-tenant isolation.
- TTL policies per document type.
- Data pipelines and migration from the old collection.
- Transactions spanning multiple documents or collections.

## 11. Scan Consistency: Type Filter Is Right, Yet New Documents Are Not Visible

When saving a new `Product` via Repository, the Key/Value API may acknowledge the write before the SQL++ index catches up. Consequently, `@Query` search results can briefly differ from ID lookups, **even when the discriminator was written properly**.

```java
Product saved = productRepository.save(newProduct);

// When ID is known, direct Key/Value reading is usually appropriate.
productRepository.findById(saved.getId());

// Attribute queries may need to rely on indexes.
productRepository.findByCategoryWithTypeFilter("keyboard");
```

This snippet assumes the entity has `getId()` and was properly populated before `save`.

| Scan Consistency | Expectation | Tradeoff |
| --- | --- | --- |
| `NOT_BOUNDED` | Does not wait for the index to incorporate the latest writes | Usually lower latency, though just-written documents may not appear yet |
| `REQUEST_PLUS` | Query Service waits for the index to catch up to changes prior to the query | Can increase latency |

For "create and immediately read back **that exact document ID**" flows, prefer Key/Value. For search pages or dashboards, choose scan consistency based on freshness requirements and system load.

**Important:** `#n1ql.filter` does not control scan consistency. A query with an accurate type filter can still temporarily miss a document; conversely, `REQUEST_PLUS` does not turn a document with the wrong discriminator into the right entity type.

### Combining With CAS, TTL, and Transactions

- **CAS:** identifies document version to detect conflicting updates; not responsible for distinguishing `Product` from `Promotion`.
- **TTL:** determines when a document expires; type filters do not keep documents alive longer.
- **Transactions:** support atomic, consistent multi-operation groups; a `@Query` with a type filter does not create a transaction automatically.
- **Query index:** determines how fast and how fresh attribute searches are; the type discriminator is just one predicate in the query.

When changing an active document's type key, assess impacts on other repositories, write consistency, and concurrent queries. Never run bulk `UPDATE` statements altering document types without a tested migration plan.

## 12. Reactive Repositories and `CouchbaseTemplate`

### With Reactive Repositories

Reactive repositories also use `#n1ql` SpEL in the corresponding manner:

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

`Flux<Product>` reflects non-blocking result consumption, yet **it does not alter SQL++ or type discriminator semantics**. Whether synchronous or reactive, if documents lack a compatible discriminator, type filtering remains a mapping/data migration issue.

### With `CouchbaseTemplate`

`CouchbaseTemplate` is well-suited for entity-based document access and building flexible predicates through Spring Data APIs. However, **do not assume every Template operation automatically injects the exact same type filter in every mode**; mapper-driven operations and raw SQL++ queries can behave differently.

When writing SQL++ directly through the SDK's `Cluster.query`, there is no `#{#n1ql.filter}`: **the SDK has no Spring Data SpEL context**. To filter by type in pure SQL++, write the condition explicitly based on your actual type-key rules:

```sql
-- Illustrative condition for the JSON alias in this lesson.
SELECT d.sku, d.name
FROM `catalog`.`commerce`.`documents` AS d
WHERE d._class = "catalog-product"
  AND d.active = true;
```

Do not blindly copy `"_class"` and `"catalog-product"` from this example into every project: inspect the converter and aliases your application actually writes first.

### Do Derived Queries Need `#n1ql.filter` in Code?

Derived methods like `findByCategory(String category)` have their queries generated by Spring Data from repository metadata; you do not put `#{#n1ql.filter}` inside method names.

When converting a derived method into a **hand-written `@Query`**, verify which entity-type conditions must be preserved; `WHERE #{#n1ql.filter} AND ...` makes this explicit. Compare actual behavior between both forms and inspect the SQL++ emitted by your project's Spring Data version rather than assuming all query builders share identical internal paths.

## 13. Common Errors When Filtering Entity Types

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Workbench finds 5 keyboard documents, `ProductRepository` finds only 3 | Workbench filtered only `category`; Repository also filtered entity type | Check discriminators and distinguish valid matches from requirements |
| Workbench finds legacy document, Repository does not | JSON lacks type key or has an incompatible alias | Check converters, plan migration, or add a dedicated legacy path |
| `List<Product>` tries to map a `Promotion` | Hand-written `@Query` lacks type filter or has an `OR` bypassing filter | Add `#{#n1ql.filter}` properly and parenthesize `OR` branches |
| All documents are filtered out after adding `filter` | Repository mapping and stored JSON discriminator mismatch | Check `@TypeAlias`, converter config, and data origin |
| Java package was renamed, older documents are no longer matched | Discriminator stored the old class name | Use compatible alias strategy or tested migration |
| Product Repository returns another tenant's documents | Type filter is not a tenant filter | Add trusted tenant binding and enforce authorization |
| `WHERE #{#n1ql.filter} WHERE category = ...` throws SQL++ error | Wrote two `WHERE` clauses | Write only one `WHERE`; join predicates with `AND` |
| `SELECT #{#n1ql.selectEntity} FROM ...` throws error | `selectEntity` already includes `SELECT/FROM` | Start the query with the macro followed by `WHERE` |
| Hand-written `SELECT *` leaves entities with wrong metadata | Projection violates full-entity mapping contract | Use `#{#n1ql.selectEntity}` for full entities |
| Created index on `category` yet query stays slow | Type/tenant/active predicates and Fetch weren't accounted for | Run `EXPLAIN` on the final SQL++ over real workloads |
| `findById` sees new document, `@Query` does not | Asynchronous index updates under non-blocking consistency | Review `NOT_BOUNDED`/`REQUEST_PLUS`; use KV for known IDs |
| Testing `_class = "catalog-product"` always returns empty | Type key or alias in project differs from the example | Inspect a document saved via Spring Data to find actual field |
| Native SDK query containing `#{#n1ql.filter}` fails to run | SDK Query Service does not resolve Spring Data SpEL | Write pure SQL++ matching actual type mapping |
| Child entity missing from parent entity Repository | Type filter/hierarchy generation excludes that subtype | Verify inheritance/alias rules of your active version |
| Data has the right type, yet caller lacks permission | Type discriminator does not enforce authorization | Enforce access policies on all read/write paths |

### Three-Layer Debugging Workflow

For a query returning empty or wrong documents, inspect each layer in order:

1. **Data layer:** Does the JSON body have a discriminator? What are the actual type key and alias values? Was the document created by a Repository or imported? Is it in the right bucket/scope/collection?
2. **Query layer:** What projection does `#n1ql.selectEntity` emit? Is `#n1ql.filter` inside `WHERE`? Do `AND/OR` branches preserve the filter? Are `$category` and `$tenantId` bound properly?
3. **Operations layer:** Does an index cover the actual predicates? What plan does `EXPLAIN` pick? Does scan consistency fit recent writes? Is the user authorized to access the document?

A test might appear to find documents from stale records already sitting in the collection even after mapping breaks; always create **fresh records through the current converter** and compare them with externally imported records. When logging SQL++ or parameters, avoid leaking secrets or sensitive tenant info.

## 14. Practice Exercises With Answers

The following exercises use the **five documents** from Section 1. Repository results assume documents carry discriminators matching `@TypeAlias` and are reflected in SQL++ indexes.

### Exercise 1 — Count Different Document Subsets

**Requirement:** Predict how many documents match each condition.

| Condition | Expected Count | Documents |
| --- | ---: | --- |
| `category = "keyboard"` (no type filter) | 5 | KB-100, KB-200, KB-300, BLACKFRIDAY, KB-OLD |
| Type `catalog-product` and `category = "keyboard"` | 3 | KB-100, KB-200, KB-300 |
| Type `catalog-product`, `active = true`, category keyboard | 2 | KB-100, KB-300 |
| Type `catalog-product`, tenant `shop-a`, active, keyboard | 1 | KB-100 |

**Explanation:** Type, active status, and tenant are **three distinct filters**. Correctness is not about getting more or fewer rows, but getting the exact set required.

### Exercise 2 — Write a Repository Finding Active Products by Category

**Requirement:** Return full `Product` entities, bind category, and retain the entity type filter.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $category "
     + "AND active = true")
List<Product> findEnabledInCategory(
    @Param("category") String category
);
```

**Answer when calling `findEnabledInCategory("keyboard")`:** KB-100 and KB-300. The type predicate protects against `Promotion`; `active` excludes KB-200; without a tenant filter, both tenants remain eligible.

### Exercise 3 — Fix a Query Where `OR` Bypasses the Filter

**Prompt:**

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND category = $1 OR active = true")
List<Product> unsafeGrouping(String category);
```

**Issue:** The `active = true` branch can escape the entity type filter. A `Promotion` with `active = true` can slip into the query results.

**Answer:**

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND (category = $1 OR active = true)")
List<Product> safeGrouping(String category);
```

The type filter remains outside both business branches, ensuring selected documents still belong to `Product`. However, if the requirement meant "active AND matching category", use `AND active = true AND category = $1` instead of `OR`; parentheses alone do not replace sound business logic.

### Exercise 4 — Protect Tenants Inside a Repository

**Requirement:** Tenant `shop-a` is verified from security context. Return only active products belonging to that tenant and the supplied category.

```java
@Query("#{#n1ql.selectEntity} WHERE #{#n1ql.filter} "
     + "AND tenantId = $tenantId "
     + "AND category = $category "
     + "AND active = true")
List<Product> findAuthorizedProducts(
    @Param("tenantId") String trustedTenantId,
    @Param("category") String category
);
```

**Answer:** When called with verified tenant `shop-a` and category keyboard, only KB-100 matches. Never accept `trustedTenantId` blindly from an HTTP parameter without authorization checks. Also secure the `findById` ID-lookup path.

### Exercise 5 — Explain Why a Legacy Document Does Not Appear

A staff member inserted JSON `legacy::KB-OLD` via Workbench without `_class`. Pure SQL++ filtering by `category` finds it, whereas a `@Query` method with `#{#n1ql.filter}` does not.

**Answer:** The legacy document lacks a discriminator matching `Product` type metadata. This is not necessarily a parameter or index bug. Verify by saving a `Product` through Spring Data and comparing JSON; then choose a tested migration or a dedicated legacy read path. Do not strip the type filter off the Repository just to pull in every JSON document sharing the `category` field.

### Exercise 6 — Find the Right Index for a Frequent Query

**Requirement:** The app frequently filters `Product` by tenant, category, and active status. Propose a candidate index to **evaluate** along with an `EXPLAIN` query.

```sql
CREATE INDEX idx_documents_report_candidate
ON `catalog`.`commerce`.`documents`(
    _class, tenantId, category, active
);
```

```sql
EXPLAIN
SELECT d.sku, d.category
FROM `catalog`.`commerce`.`documents` AS d
WHERE d._class = "catalog-product"
  AND d.tenantId = "shop-a"
  AND d.category = "keyboard"
  AND d.active = true;
```

**Analysis Answer:** This is a candidate index using the example's type key. Whether it is chosen, whether it covers the query, and how it performs in practice must be verified with `EXPLAIN` and production-like data. Never draw conclusions from four comparisons over a five-document dataset.

### Exercise 7 — Rename Java Class While Keeping Old Documents

`Product` is renamed to `CatalogItem`; older data stored the full Java class name in `_class`. Should you just add `@TypeAlias("catalog-product")` to the new class and consider it done?

**Answer:** No. A new alias does not update previously stored discriminators. Plan a compatibility/migration path or a converter capable of recognizing the legacy type info, then test `#n1ql.filter` queries, entity reads, and `@Version`/CAS writes if applicable.

### Exercise 8 — Integration Testing on a Minimal Dataset

Set up a test environment with Couchbase Server/Capella, Spring Data, and appropriate indexes, then:

1. Save two `Product` documents and one `Promotion` via their Repositories/converters.
2. Inspect the actual type key stored in JSON (without assuming `_class`).
3. Run pure SQL++ filtering by `category`, then run `ProductRepository` with `#n1ql.filter`; compare ID sets.
4. Add a legacy document missing a discriminator; observe the Workbench vs. Repository difference.
5. Add `active` and tenant filters; verify documents from other tenants are excluded.
6. Test an `OR` query before and after adding parentheses; confirm type checks cannot be bypassed.
7. Run `EXPLAIN` with your actual type key/index and test reads right after writes under your chosen scan consistency.
8. Verify reactive repositories if using WebFlux; confirm identical type-filtering rules.

This is a **recommended practice workflow**, not tests executed inside this document. When comparing result sets, compare **document IDs** rather than relying on row order without `ORDER BY`.

## 15. Knowledge Self-Check

1. **What does `#n1ql.filter` filter on?** Document/entity type per Spring Data mapping metadata.
2. **Does it automatically enforce `active = true`?** No; a separate business predicate is required.
3. **Is the `_class` discriminator the same as `META().id`?** No; one is typically a JSON field, while the other is document metadata.
4. **Should you hardcode `_class = "catalog-product"` in every `@Query`?** No; when `#n1ql.filter` is available, rely on mapping metadata instead of assuming aliases.
5. **Why doesn't sharing a `category` field prove two documents share the same entity type?** JSON is semi-structured, so multiple document types can reuse identical field names.
6. **Why does Workbench see legacy documents while a Repository does not?** The discriminator may be missing or mismatched.
7. **Does `#n1ql.filter` replace a tenant filter?** No; permissions and tenant isolation must be enforced separately.
8. **What bug can an `OR` condition introduce?** A branch can bypass type/tenant filters if parenthesized incorrectly.
9. **How does `#n1ql.selectEntity` differ from `#n1ql.filter`?** The first generates `SELECT/FROM` for entities; the second generates the type filter predicate.
10. **Are indexes created automatically by `#n1ql.filter`?** No; suitable indexes must be designed and managed explicitly.
11. **Does `@TypeAlias` migrate existing documents automatically?** No; a compatibility or migration plan is required.
12. **Do reactive Repositories skip type filters?** No; SpEL and SQL++ semantics remain unchanged.
13. **Does `REQUEST_PLUS` fix mismatched type keys?** No; it only governs query index freshness.
14. **Can type filters be omitted in reporting queries?** Yes, if intentionally reporting across the entire collection with an appropriate return type; clearly define the data scope.

## Official References

- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `@Query`, SpEL `#n1ql.selectEntity`, `#n1ql.filter`, parameters, and Repository mapping.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): document entities, metadata, `@Id`, `@Version`, and data mapping.
- [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): bucket/scope/collection mapping.
- [Spring Data Commons — Object Mapping](https://docs.spring.io/spring-data/commons/reference/object-mapping.html): entity type metadata and `@TypeAlias` in Spring Data.
- [Couchbase Server — SQL++ SELECT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/selectintro.html): querying JSON fields and `WHERE` semantics.
- [Couchbase Server — Indexing](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/indexing.html): secondary indexes, query design, and `EXPLAIN`.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): querying via SDK and value parameterization.

**Remember:** `#{#n1ql.filter}` is Spring Data Couchbase's mechanism for **filtering the right entity type** in SQL++ `@Query` methods. Place it inside `WHERE` alongside business predicates, and never use it as a substitute for tenant filters, authorization checks, or indexes. When documents come from multiple writers, verify actual type discriminators, aliases, and converters before concluding a Repository is wrong. Combine it with `#{#n1ql.selectEntity}` for full-entity mapping, parameter binding for inputs, and `EXPLAIN`/scan consistency to manage performance and data freshness.
