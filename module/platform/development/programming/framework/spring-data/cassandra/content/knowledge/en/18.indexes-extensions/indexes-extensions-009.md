# Scope of Spring Data Annotations and Advanced Search APIs

In **Spring Data Cassandra**, annotations such as `@Table`, `@PrimaryKey`, `@Column`, and `@Indexed` describe how Java objects map to CQL tables and columns. Repositories, `@Query`, `CassandraTemplate`, `CqlTemplate`, and the Java Driver send queries. However, **having an API to express a search condition does not mean Apache Cassandra can execute that condition efficiently**.

This lesson belongs to the **Indexes and Extensions** chapter of the **SPRING_DATA_CASSANDRA** module. The focus is the **scope of annotations and advanced search APIs in Spring Data Cassandra**, without equating them to features of Spring Data Elasticsearch, MongoDB, or SQL databases. We will cross-check Java metadata against the physical schema, distinguish indexes from query-driven read tables, apply repositories/templates to valid CQL statements, and recognize when dedicated search capabilities are needed.

By the end of this lesson, you will be able to:

1. Explain what metadata `@Indexed` describes and what it **does not** automatically guarantee in the cluster.
2. Distinguish **partition keys**, **clustering columns**, **secondary indexes**, **Storage-Attached Indexes (SAI)**, and **SASI** according to your specific Cassandra version's capabilities.
3. Choose among `CassandraRepository`, `@Query`, `CassandraTemplate`, `CqlTemplate`, and `CqlSession` for a query needing control.
4. Recognize regular-column filters, collection queries, text searches, and conditions unsuited to key-based modeling.
5. Verify physical schemas/indexes, actual CQL, and execution costs through integration tests with representative data.

> **Principle:** Spring Data is the **data access layer**, whereas Cassandra decides which access paths are supported. Annotations and method names do not alter partition-key data distribution algorithms.

## 1. Distinguishing Five Layers of Responsibility

~~~text
Product requirement
    |
    v
Access pattern: read by ID, category, status, name, tag?
    |
    v
CQL design: partition key, clustering key, index, read model
    |
    v
Spring Data: @Table/@Column/@Indexed, repository, @Query, template
    |
    v
Java Driver: CqlSession, bind markers, consistency, paging
    |
    v
Apache Cassandra: physical schema, replicas, indexes, CQL limits
~~~

| Layer | What It Controls | What It Cannot Do |
|---|---|---|
| Access pattern | What the API searches for, data bounds, sorting/paging | Does not automatically generate CQL queries |
| CQL table and primary key | Which partition data lives in and how it is ordered | Does not allow free-form searches on any column |
| Cassandra index/extension | Adds filtering capabilities per actual index support | Does not guarantee every query is fast or paging is cheap |
| Annotations & Spring Data APIs | Maps entities, builds/binds CQL, converts results to Java | Does not auto-fix production indexes or bypass Cassandra rules |
| Driver/operations | Timeouts, retries, consistency, paging, connections | Does not repair a flawed data model |

A good engineering question is: **"Which partitions will the final generated CQL read, via which key or index, and at what resource cost?"** Asking "which annotation lets me search by this field?" is secondary.

## 2. Business Example: Looking Up Products by ID, Category, and Text

Suppose an e-commerce application needs:

~~~text
GET /tenants/{tenantId}/products/{productId}
GET /tenants/{tenantId}/categories/{category}/products?limit=20
GET /tenants/{tenantId}/products?status=ACTIVE
GET /tenants/{tenantId}/products/search?q=wireless+mouse
~~~

These are **four distinct access patterns**. Distinguish them:

- Looking up a product by ID is typically a **point read** with the full partition key.
- Listing products in a category can use a **dedicated read table** keyed by `(tenant_id, category)`, supporting clustering order and paging.
- Filtering products by status is a query that can be served by a read model or an index **if** an appropriate index exists, supports the condition, and has acceptable cost.
- Free-text name search, typo correction, relevance ranking, or fuzzy matching typically requires **dedicated search capabilities**, which cannot be inferred solely from `@Indexed`.

### 2.1. Base Table for Reading by ID

~~~sql
CREATE TABLE catalog_products_by_id (
    tenant_id uuid,
    product_id uuid,
    sku text,
    product_name text,
    category text,
    status text,
    tags set<text>,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, product_id))
);
~~~

In this table:

| Column | Kind | Meaning |
|---|---|---|
| `tenant_id` | Partition key, position 0 | Identifies the tenant |
| `product_id` | Partition key, position 1 | Identifies the product within the tenant |
| `category` | Regular column | Display data, **not a read key** |
| `status` | Regular column | Business status |
| `product_name` | Regular column | Name that may require dedicated search capabilities |
| `tags` | `set<text>` | Small set of labels, without insertion order |
| `created_at` | Regular column | Cannot be arbitrarily used in `ORDER BY` under this schema |

Valid point read:

~~~sql
SELECT sku, product_name, category, status, tags, created_at
FROM catalog_products_by_id
WHERE tenant_id = ? AND product_id = ?;
~~~

Cassandra uses **both partition key components**. With only `tenant_id`, the query does not identify a single partition; with only `category`, the table also lacks a category read path. That is why you must design an index or another read table **before** writing `findByCategory`.

## 3. Scope of Common Spring Data Cassandra Annotations

| Annotation | Placed On | Primary Purpose | Does It Auto-Create Full-Text / Secondary Indexes? |
|---|---|---|---|
| `@Table` | Entity class | Maps a CQL table | No |
| `@PrimaryKey` | ID field | Declares a single key or key class object | No; key must match schema |
| `@PrimaryKeyClass` | Composite key class | Describes a primary key object | No |
| `@PrimaryKeyColumn` | Key class field | `PARTITIONED`/`CLUSTERED`, key ordinal | No |
| `@Column` | Regular field | Maps a CQL column name | No |
| `@Indexed` | Mapped field | Declares **index metadata** for supported schema generation paths | **Does not guarantee** the index exists or is chosen at runtime |
| `@CassandraType` | Field needing explicit CQL type | Specifies concrete CQL type | No |
| `@Frozen` | Appropriate collection/UDT field | Represents a frozen type per schema | No |
| `@Query` | Repository method | Specifies an explicit **CQL** query | No |

Some Spring Data Cassandra versions offer annotations/metadata for declaring **SASI** or advanced mapping features. Those are **version- and Cassandra-flavor-specific features**, and should not be assumed to work on every cluster. **SAI, SASI, and legacy secondary indexes are not three synonyms**; which one to choose depends on your deployed server, driver, and Spring Data versions.

In particular, `@Indexed` is not JPA's `@Index`, nor is it Spring Data MongoDB's `@TextIndexed` or an annotation for Elasticsearch. Spring Data modules share certain repository concepts, but **do not share the same query APIs and index backends**.

### 3.1. Metadata Annotations and Physical Schemas Are Two Different Things

Suppose Java has:

~~~java
@Indexed
@Column("category")
private String category;
~~~

This expresses **the intent to declare an index in mapping metadata**. Depending on the version and schema management mode, the framework may use this metadata to generate DDL; however, it **does not automatically guarantee**:

- Production Cassandra already has the corresponding index.
- The new index is **SAI** rather than a classic secondary index.
- An index on `category` makes `WHERE tenant_id = ? AND category = ?` efficient.
- The index supports prefix, substring, typo-tolerant, or relevance-ranked searches.
- Existing tables will be **automatically migrated** when adding the annotation.

If the table already exists and `spring.cassandra.schema-action: NONE`, adding `@Indexed` in code **is not a migration**. To create or modify indexes in production, apply approved DDL matching your engine/version, then inspect `system_schema.indexes` and verify queries.

## 4. Java Mapping with @Indexed: Using It Correctly Without Abuse

Composite key class for `catalog_products_by_id`:

~~~java
package example.catalog;

import java.io.Serializable;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;

@PrimaryKeyClass
public class ProductIdKey implements Serializable {

    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "product_id", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private UUID productId;

    public ProductIdKey() {}

    public ProductIdKey(UUID tenantId, UUID productId) {
        this.tenantId = tenantId;
        this.productId = productId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public UUID getProductId() { return productId; }
    public void setProductId(UUID value) { productId = value; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ProductIdKey)) return false;
        ProductIdKey that = (ProductIdKey) other;
        return Objects.equals(tenantId, that.tenantId)
                && Objects.equals(productId, that.productId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, productId);
    }
}
~~~

Annotated entity:

~~~java
package example.catalog;

import java.time.Instant;
import java.util.Set;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Indexed;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("catalog_products_by_id")
public class CatalogProduct {

    @PrimaryKey
    private ProductIdKey id;

    @Column("sku")
    private String sku;

    @Column("product_name")
    private String productName;

    @Indexed
    @Column("category")
    private String category;

    @Column("status")
    private String status;

    @Column("tags")
    private Set<String> tags;

    @Column("created_at")
    private Instant createdAt;

    public CatalogProduct() {}

    public ProductIdKey getId() { return id; }
    public void setId(ProductIdKey value) { id = value; }
    public String getSku() { return sku; }
    public void setSku(String value) { sku = value; }
    public String getProductName() { return productName; }
    public void setProductName(String value) { productName = value; }
    public String getCategory() { return category; }
    public void setCategory(String value) { category = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
    public Set<String> getTags() { return tags; }
    public void setTags(Set<String> value) { tags = value; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
}
~~~

Putting `@Indexed` on `category` **does not alter** `ProductIdKey`. Repository `findById(new ProductIdKey(tenantId, productId))` remains the direct key-based access path. A repository method `findByCategory(...)` can be parsed by Spring Data, yet whether Cassandra executes it and satisfies tenant/paging requirements must be verified separately.

Note that `Instant` maps to CQL `timestamp` with millisecond precision; `Set<String>` maps to `set<text>` and does not preserve insertion order. Index annotations do not change those data-conversion rules.

## 5. Indexes in Cassandra: 2i, SAI, SASI, and Limits

**Indexes are supplementary access structures managed by Cassandra**, distinct from the primary key. Index families differ in capabilities and history. Seeing `CREATE INDEX`, `CREATE CUSTOM INDEX`, or `USING 'sai'` in documentation **does not mean every syntax runs on every server**.

### 5.1. Legacy Secondary Index (2i)

Traditional secondary indexes can support queries on a non-primary-key column under certain conditions. Illustrative DDL:

~~~sql
-- DDL illustrating a traditional secondary index.
-- Verify valid syntax and index type on your server version.
CREATE INDEX catalog_products_category_idx
ON catalog_products_by_id (category);
~~~

If the environment creates an index supporting equality on `category`, the server may accept:

~~~sql
SELECT product_id, product_name, category
FROM catalog_products_by_id
WHERE category = 'peripherals';
~~~

**However**, `category` may have low selectivity ("peripherals" appearing across millions of products); the query may have to span many nodes and partitions. Especially if the real API needs **tenant filtering, newest-first sorting, and pagination**, having only an index on `category` does not ensure the full contract is supported or efficient.

Therefore, never judge an index solely by "does the CQL run?" Measure bytes read, value distribution, fan-out, latency, and index write costs.

### 5.2. Storage-Attached Index (SAI)

**SAI** is an indexing mechanism supported in certain modern Cassandra versions/platforms. SAI differs in design and filtering power from legacy 2i; some environments allow more flexible queries over indexed fields.

Still, before adopting it:

1. Confirm your actual Apache Cassandra version and distribution/managed service **support SAI**.
2. Confirm DDL syntax for **your exact environment** (some examples use `USING 'sai'`, while others have different syntax/limits).
3. Check support for column types, operators `=`/`IN`/`CONTAINS`/`LIKE`, combined index counts, and version limits.
4. Measure index build cost, write amplification, compaction, selectivity, and performance on large result sets.
5. Use migrations and real tests; never assume SAI will be created correctly just because a Java field has `@Indexed`.

**SAI is not a general-purpose search engine.** If business rules demand relevance ranking, autocomplete, typo tolerance, complex stemming, or multi-language analysis, evaluate your distribution's actual capabilities or a dedicated search engine.

### 5.3. SASI and Version-Specific Extensions

**SASI (SSTable-Attached Secondary Index)** is an indexing mechanism found in specific Cassandra ecosystems/versions. Some Spring Data Cassandra versions include metadata/annotations related to SASI; however, **never treat SASI as a default choice for new designs** or assume it is available on every cluster.

If you encounter docs/blogs using SASI annotations or CQL `CREATE CUSTOM INDEX`:

- Verify the Cassandra version, support status, and current operational viability.
- Check `LIKE` syntax, tokenization, and index modes actually supported by the backend.
- Read warnings on feature status (experimental/deprecated where applicable to the environment).
- Favor officially supported provider indexes or **query-driven read tables** when they serve better.

Never convert code with `@SASI` to `@Indexed` and assert that search results remain equivalent.

### 5.4. Comparison Table by Need

| Need | Primary Key / Read Model | Traditional 2i | SAI / Extension | Search Engine |
|---|---|---|---|---|
| Fetch an exact product by tenant + ID | **Best fit** | Not needed | Not needed | Not needed |
| List products in a category with stable sort & paging | **Strong fit** | Needs benchmarking; usually cannot replace clustering sort | Check capability and load | Possible, depending on SLA |
| Selective filter on non-key column | Needs extra table if query is critical | Possible within limits | Possible per specific capabilities | Possible |
| Search values inside `set/map` | Inverted table if queried frequently | Depends on collection index | Depends on index/operator type | Possible |
| Full-text, fuzzy, relevance, autocomplete | Not a native strength | No | Backend dependent; not full-featured by default | **Usually better fit** |
| Large analytical queries across tenants | Design ETL/read models | Do not expect to replace data warehouses | Only if proven | Appropriate analytics/search system |

The table above is a **decision framework**, not a guarantee of operator support. The final decision depends on schema, version, data volume, and benchmarks.

## 6. Valid WHERE Clauses Are Not Decided by Repository Names

Using `catalog_products_by_id`, let us classify queries:

| CQL to Execute | Access Path | Assessment |
|---|---|---|
| `WHERE tenant_id=? AND product_id=?` | Full partition key | Ideal for point reads |
| `WHERE product_id=?` | Missing tenant part of partition key | Not a standard point read |
| `WHERE category=?` | Regular column | Only when a suitable index/access path exists |
| `WHERE tenant_id=? AND category=?` | Partial partition key plus regular-column filter | Do not assume valid/fast from a single-column index alone |
| `WHERE status=?` | Regular column | Needs a purposefully designed access path |
| `ORDER BY created_at DESC` | `created_at` is not a clustering column | Invalid CQL sort for this table |
| `WHERE tags CONTAINS ?` | Collection filter | Requires an index supporting the operator or an inverted table |
| Fuzzy name search, ranking | Outside standard primary-key semantics | Choose a backend with suitable search features |

**Do not use `ALLOW FILTERING` as a default fix.** It may let Cassandra execute certain queries by filtering more data, yet it creates no sound access path, can touch many nodes/partitions, and produces unpredictable latency.

### 6.1. Even with an Index, Understand Its Limits

Suppose an index supports `WHERE category = 'peripherals'`. If the application needs:

~~~text
GET /tenants/{tenantId}/categories/peripherals/products
   ?sort=createdAt,desc&pageSize=20
~~~

then tenant scoping, timestamp sorting, and paging each carry business semantics. **You cannot assume** a single index on `category` satisfies the entire contract. Consider a **read table keyed by tenant/category**, holding display columns and a clustering key serving the desired order.

## 7. Repositories and Derived Queries: APIs Do Not Create Indexes

Repository for the ID-based table:

~~~java
package example.catalog;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CatalogProductRepository
        extends CassandraRepository<CatalogProduct, ProductIdKey> {
}
~~~

Appropriate CRUD path:

~~~java
ProductIdKey key = new ProductIdKey(tenantId, productId);
Optional<CatalogProduct> product = repository.findById(key);
~~~

`findById` uses `@PrimaryKeyClass` metadata and supplies both key components. This is the default choice for looking up a single product.

If you add:

~~~java
// Just a method name that the parser can recognize.
// NOT sufficient proof that Cassandra will execute it efficiently.
List<CatalogProduct> findByCategory(String category);
~~~

Spring Data can parse the `category` property and generate the corresponding CQL, yet:

- The table must have an index/access path for `category`; `@Indexed` does not prove the index was deployed.
- The method **omits `tenantId`**, risking authorization mismatches or returning cross-tenant data.
- If the result set is huge, `List` can materialize unbounded data; use query-aligned pagination.
- If sorting by `created_at` is needed, the actual schema/index must support it—you cannot pass `Sort` arbitrarily.

When a method cannot parse a property, you may hit `PropertyReferenceException` when creating the repository. When the method parses but CQL lacks a valid key path, you may hit `InvalidQueryException` from the driver/server at execution time. Those are **two distinct error layers**.

## 8. @Query: Explicit CQL Without Bypassing Schema Limits

`@Query` in **Spring Data Cassandra** lets you specify explicit **CQL**:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.Query;

public interface CatalogProductRepository
        extends CassandraRepository<CatalogProduct, ProductIdKey> {

    @Query("SELECT * FROM catalog_products_by_id " +
           "WHERE tenant_id = ?0 AND product_id = ?1")
    CatalogProduct findExact(UUID tenantId, UUID productId);
}
~~~

This snippet illustrates binding two values; you can return `Optional<CatalogProduct>` where absence is valid and verify return-type support in your Spring Data version. The CQL is valid because it supplies the full partition key.

Conversely:

~~~java
// This query can ONLY run when Cassandra already has
// a suitable index/access path for category in the real schema.
@Query("SELECT * FROM catalog_products_by_id WHERE category = ?0")
List<CatalogProduct> findByCategoryWithIndex(String category);
~~~

`@Query` **does not create indexes**, guarantee efficient replica selection, bypass tenant access checks, or automatically bound a huge result set. Before using such code in production, evaluate multi-tenancy, indexes, and result sizes first.

### 8.1. When Is @Query Worth Using?

`@Query` fits well when you:

- Want explicit control over **selected columns**, bind markers, and result limits.
- Want to avoid ambiguity in derived method names with composite keys/nested properties.
- Want stable CQL already verified against indexes/read tables.
- Need `CONTAINS`, `IN`, or special predicates that derived-method parsers cannot express clearly (after **verifying backend support**).

It **does not** turn `LIKE '%mouse%'` into a ranked full-text query. A CQL operator existing in one version does not make it equivalent to a search engine API.

## 9. CassandraTemplate and Query/Criteria: Controlled Dynamic Conditions

`CassandraTemplate` (via `CassandraOperations`) builds CQL from `Query` and `Criteria`, suitable when filter branches are **whitelisted** around designed access patterns.

Valid point-read example:

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;

public CatalogProduct findProduct(
        CassandraOperations operations,
        UUID tenantId, UUID productId) {

    Query query = Query.query(
            Criteria.where("tenant_id").is(tenantId))
            .and(Criteria.where("product_id").is(productId));

    return operations.selectOne(query, CatalogProduct.class);
}
~~~

In Spring Data Cassandra, `Query/Criteria` is a **DSL expressing CQL**, not a client-side query engine. If you append:

~~~java
// Do not automatically append filters lacking an access path.
query.and(Criteria.where("category").is(requestedCategory));
~~~

then Cassandra must support that CQL against the real schema. Variables `query` and `requestedCategory` belong to the service; verify exact API capabilities for your library version. **Never accept arbitrary client-supplied fields/filters and blindly add them into `Criteria`.**

### 9.1. Querying a Dedicated Read Table

Suppose the application creates `products_by_tenant_category` (Section 11) to read by category; `Query/Criteria` can then express the full new partition key:

~~~java
Query query = Query.query(
        Criteria.where("tenant_id").is(tenantId))
        .and(Criteria.where("category").is(category))
        .limit(20);

List<ProductByCategory> products =
        operations.select(query, ProductByCategory.class);
~~~

`ProductByCategory` is a **separate** entity mapped to the category read table; never reuse `CatalogProduct.class` to query the wrong table. For multi-page reads, use `operations.slice(query.pageRequest(pageable), ProductByCategory.class)` instead of loading all rows into a `List`.

### 9.2. No Arbitrary "OR" Like a General SQL Search Engine

Cassandra CQL only supports operator combinations permitted by your version, indexes, and keys. The fact that `Criteria` can express a condition in Java **does not guarantee** the server supports that combination.

For example, if users ask for `category = A OR status = ACTIVE`, sorted by `created_at` across a tenant: that is not solved out of the box by `Query` or a single-column secondary index. Analyze selectivity, design read models, evaluate combined indexes (if supported), or use a search service.

## 10. CqlTemplate and CqlSession for Custom CQL/Driver Control

`CqlTemplate` operates at a lower CQL layer than `CassandraTemplate`, fitting when you want to write statements, bind parameters, and map `Row`s directly.

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlOperations;

public String findProductName(
        CqlOperations cql, UUID tenantId, UUID productId) {

    return cql.queryForObject(
            "SELECT product_name FROM catalog_products_by_id " +
            "WHERE tenant_id = ? AND product_id = ?",
            String.class,
            tenantId, productId);
}
~~~

This snippet illustrates a DAO/service method and must handle missing rows per contract; some `queryForObject` overloads throw an exception if not exactly one row returns. To avoid assuming row count, use `query(String, RowMapper<T>, Object...)` and convert results into `Optional` explicitly.

Java Driver `CqlSession` example:

~~~java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public Row findRaw(CqlSession session,
        UUID tenantId, UUID productId) {

    PreparedStatement ps = session.prepare(
            "SELECT product_name, category, status " +
            "FROM catalog_products_by_id " +
            "WHERE tenant_id = ? AND product_id = ?");

    return session.execute(ps.bind(tenantId, productId)).one();
}
~~~

For frequently executed queries, retain the `PreparedStatement` across the DAO/session lifecycle instead of preparing on every request. `Row` is not auto-mapped to an entity as in `CassandraTemplate`; code must read columns and convert types explicitly.

**General limit:** `CqlSession` offers finer-grained APIs for timeouts, consistency, and paging state, yet it still cannot bypass rules on indexes, partition keys, and CQL operators.

## 11. Category Read Table: Replacing Indexes for a Critical API

If the product API needs "the 20 newest products in a category for a tenant" with creation-time paging, design the table:

~~~sql
CREATE TABLE products_by_tenant_category (
    tenant_id uuid,
    category text,
    created_at timestamp,
    product_id uuid,
    product_name text,
    status text,
    PRIMARY KEY (
        (tenant_id, category),
        created_at, product_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, product_id ASC);
~~~

Here, the **partition key** is `(tenant_id, category)`; `created_at` and `product_id` are **clustering columns**. Query:

~~~sql
SELECT tenant_id, category, created_at,
       product_id, product_name, status
FROM products_by_tenant_category
WHERE tenant_id = ? AND category = ?;
~~~

Advantages:

- Cassandra routes directly to **one partition** by tenant/category.
- `created_at DESC` naturally orders newest items first.
- `product_id` breaks ties when products share the same timestamp.
- Driver and Spring Data can paginate **rows** via paging state.
- No regular-column index is needed for this exact query contract.

Trade-offs:

- Creating a product must write both `catalog_products_by_id` and the category read table.
- Changing a product's category must delete the row from the old category and write to the new one.
- Data across the two tables **does not automatically** share cross-table ACID transactions.
- If one category in a tenant grows too large or hot, partitions may need time buckets/shards based on real distributions, trading off multi-partition reads.

### 11.1. Dedicated Entity and Repository for the Read Model

`products_by_tenant_category` has its own composite key; you cannot just swap `@Table` and reuse `ProductIdKey` because key components differ. A fitting entity:

~~~java
package example.catalog;

import java.io.Serializable;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Table;

@PrimaryKeyClass
public class ProductByCategoryKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(name = "tenant_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(name = "category", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String category;

    @PrimaryKeyColumn(name = "created_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "product_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED,
            ordering = Ordering.ASCENDING)
    private UUID productId;

    public ProductByCategoryKey() {}
    public ProductByCategoryKey(UUID tenantId, String category,
            Instant createdAt, UUID productId) {
        this.tenantId = tenantId;
        this.category = category;
        this.createdAt = createdAt;
        this.productId = productId;
    }

    public UUID getTenantId() { return tenantId; }
    public void setTenantId(UUID value) { tenantId = value; }
    public String getCategory() { return category; }
    public void setCategory(String value) { category = value; }
    public Instant getCreatedAt() { return createdAt; }
    public void setCreatedAt(Instant value) { createdAt = value; }
    public UUID getProductId() { return productId; }
    public void setProductId(UUID value) { productId = value; }

    @Override
    public boolean equals(Object value) {
        if (this == value) return true;
        if (!(value instanceof ProductByCategoryKey)) return false;
        ProductByCategoryKey other = (ProductByCategoryKey) value;
        return Objects.equals(tenantId, other.tenantId)
                && Objects.equals(category, other.category)
                && Objects.equals(createdAt, other.createdAt)
                && Objects.equals(productId, other.productId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, category, createdAt, productId);
    }
}

@Table("products_by_tenant_category")
public class ProductByCategory {
    @PrimaryKey
    private ProductByCategoryKey id;

    @Column("product_name")
    private String productName;

    @Column("status")
    private String status;

    public ProductByCategory() {}
    public ProductByCategory(ProductByCategoryKey id,
            String productName, String status) {
        this.id = id;
        this.productName = productName;
        this.status = status;
    }

    public ProductByCategoryKey getId() { return id; }
    public void setId(ProductByCategoryKey value) { id = value; }
    public String getProductName() { return productName; }
    public void setProductName(String value) { productName = value; }
    public String getStatus() { return status; }
    public void setStatus(String value) { status = value; }
}
~~~

Both public classes above must be **split into two separate Java files** in real code. `ordinal` runs from 0 to 3 across the entire key. For CQL `timestamp`, keep `created_at` immutable and normalize to millisecond precision when constructing the key; never mutate primary key components after writing.

Repository reading from the new partition:

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface ProductByCategoryRepository
        extends CassandraRepository<
                ProductByCategory, ProductByCategoryKey> {

    @Query("SELECT * FROM products_by_tenant_category " +
           "WHERE tenant_id = ?0 AND category = ?1")
    Slice<ProductByCategory> findByTenantAndCategory(
            UUID tenantId, String category, Pageable pageable);
}
~~~

Fetch the first page and continue via cursor:

~~~java
import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Slice;

Slice<ProductByCategory> first =
        repository.findByTenantAndCategory(
                tenantId, "peripherals",
                CassandraPageRequest.first(20));

if (first.hasNext()) {
    Slice<ProductByCategory> second =
            repository.findByTenantAndCategory(
                    tenantId, "peripherals",
                    first.nextPageable());
}
~~~

This paginates within **a single tenant/category partition**; do not reuse paging state from `peripherals` for `electronics`. If you also need to filter by `status` and return exactly 20 filtered rows, design a corresponding query path or use a verified index; **filtering after fetching 20 rows in the JVM** can violate the API contract.

## 12. Advanced Search: What Spring Data Cassandra Does Not Provide Automatically

The phrase "advanced search" causes confusion because Spring Data modules share similar repository names. In Cassandra, distinguish **structured filtering** from **content-based search**.

### 12.1. Structured Filtering

Examples:

~~~sql
-- By key:
SELECT * FROM products_by_tenant_category
WHERE tenant_id = ? AND category = ?;

-- Condition on first clustering column within a partition:
SELECT * FROM products_by_tenant_category
WHERE tenant_id = ? AND category = ?
  AND created_at >= ? AND created_at < ?;
~~~

Both queries follow designed primary-key paths. Filtering on regular columns or collections requires a supported index or separate read path and per-operator verification.

### 12.2. Collection Search

With `tags set<text>`, a requirement:

~~~sql
-- Applicable only if backend/index supports CONTAINS
-- on the tags column in the actual schema.
SELECT * FROM catalog_products_by_id
WHERE tags CONTAINS 'sale';
~~~

`CONTAINS` is a CQL predicate, not a "free tag scan" added by Spring Data. If the product needs "list all products tagged `sale` in tenant A, newest first", designing an inverted table like `products_by_tenant_tag` with `(tenant_id, tag)` as partition key and time/ID clustering may fit better.

### 12.3. Text Search, Ranking, and Autocomplete

A requirement such as:

~~~text
q="wireles moues"
-> suggest "wireless mouse"
-> rank by relevance
-> highlight matching terms
-> filter tenant/category/availability
~~~

cannot be generally derived from `@Indexed`, `findByProductNameContaining(...)`, or `@Query`. Certain Cassandra versions/index extensions may support `LIKE`/prefix or specific text features, yet **linguistic analysis, fuzzy matching, and ranking depend on the backend**.

If rich text search is required, evaluate a search engine like Elasticsearch/OpenSearch or a provider-supported solution, along with data sync strategies, tenant authorization, index lag, and operational cost. Never write a repository method with "Spring Data Elasticsearch-like" syntax expecting Cassandra to run the same algorithm automatically.

### 12.4. Vector, Geospatial, or Analytical Search

Modern Cassandra platforms may extend into vector types or specialized query features, yet **do not assume identical APIs and operators exist across every version**. Nearest-neighbor, geospatial, or OLAP workloads require checking **server, driver, Spring Data versions, and index semantics**. If a requirement exceeds the backend's scope, use a dedicated service or analytical pipeline.

**Practical rule:** start from the **query contract**; only then choose primary keys, indexes/extensions, or another engine, and finally pick which Spring Data API sends the query.

## 13. Inspecting Physical Indexes and Actual CQL

In production, changing an annotation or repository method **does not prove an index exists**. Inspect the keyspace/schema via CQL with appropriate privileges.

~~~sql
SELECT column_name, kind, position, type
FROM system_schema.columns
WHERE keyspace_name = 'app_data'
  AND table_name = 'catalog_products_by_id';

SELECT index_name, kind, options
FROM system_schema.indexes
WHERE keyspace_name = 'app_data'
  AND table_name = 'catalog_products_by_id';
~~~

Replace `app_data` with your active keyspace. The index's `kind` and `options` identify **the physical structure** created; never look only at the name `catalog_products_category_idx` and conclude it is SAI.

In `cqlsh`, you can run:

~~~text
-- cqlsh command, not prepared CQL sent from the Java Driver.
DESCRIBE TABLE catalog_products_by_id;
~~~

When the application issues queries, observe via **Java Driver request tracking/logging** in controlled test/staging environments, without logging sensitive bind values in production. Record:

- Actual CQL, table, `WHERE` columns, operators, `LIMIT`, `ORDER BY`.
- Order and types of bind markers; avoid logging tenant/customer values unless needed.
- Created indexes, index types, and operational status per environment capabilities.
- Consistency/timeouts, paging state/page size, row counts, and latency.
- `InvalidQueryException` or other server causes, rather than stopping at Spring's wrapper exception.

**Never test full-table filter queries on a large cluster** just to see "if it returns results." Use test datasets, bounded benchmarks, and proper load-testing plans.

## 14. Testing: Proving Annotations, Indexes, and APIs Work Correctly

Unit-testing a mocked repository method verifies that the service invokes the right method, not that an index exists or Cassandra accepts the CQL.

An **integration test** suite should have a Cassandra test instance, keyspace, and schema migrations:

1. Create `catalog_products_by_id` and `products_by_tenant_category` in the test.
2. If testing an index, create **the exact index type** of your target system and verify it in `system_schema.indexes`.
3. Seed data across at least two tenants, multiple categories, multiple statuses, duplicate names, and tags.
4. Verify `repository.findById(new ProductIdKey(...))` returns only the exact product.
5. Verify the repository/template reading `products_by_tenant_category` returns the right order and paging state.
6. For indexes, execute the exact CQL the product intends to run; also test cases lacking an access path.
7. Measure behavior under large row counts, popular categories, concurrent queries, and live updates.
8. Verify authorization: never accept arbitrary client-supplied tenant IDs without authentication.

### 14.1. Example Schema Verification with Java Driver

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import org.junit.jupiter.api.Test;

// Example test method inside an integration test holding CqlSession session.
@Test
void categoryIndexExistsInTestSchema() {
    PreparedStatement ps = session.prepare(
            "SELECT index_name, kind, options " +
            "FROM system_schema.indexes " +
            "WHERE keyspace_name = ? AND table_name = ?");

    boolean found = false;
    for (Row row : session.execute(
            ps.bind("app_data", "catalog_products_by_id"))) {
        if ("catalog_products_category_idx".equals(
                row.getString("index_name"))) {
            found = true;
        }
    }

    assertTrue(found, "Expected index is missing from test schema");
}
~~~

**This example still needs test fixtures and a `CqlSession` bean**, not a standalone runnable test as written. It also only checks **index name presence**; add checks for `kind/options` matching the expected index type and run actual queries to confirm capability.

### 14.2. Negative Tests and Performance Tests Are Not the Same

A test on a schema **without an index** can confirm `WHERE status = ?` is unsupported; however, across different server/index versions, the exact error may vary. Verify executability against a **defined schema and version**, rather than asserting solely on a hardcoded error message string.

Conversely, a query can succeed on 10 rows and time out on 10 million rows. That is a **performance/access-path issue**, not a Java parser bug. To evaluate an index or read model, benchmark with realistic distributions: many tenants, common/rare categories, null values, updates, tombstones, and concurrency.

## 15. Consistency, Paging, and Index Maintenance Costs

### 15.1. Consistency Does Not Make an Index Smarter

`LOCAL_ONE`, `LOCAL_QUORUM`, and other consistency levels depend on replication/keyspace settings. They govern replica acknowledgment requirements for an operation—they **do not** fix a `WHERE` clause missing keys or lacking a suitable index. Raising consistency can impact latency and availability, without turning an `ORDER BY` on a regular column into a valid sort.

With denormalized data across two tables, independent CQL writes **do not automatically form a cross-table ACID transaction**. Design retries with idempotency keys, monitor projection lag, and run reconciliation when needed.

### 15.2. Index Query Paging Does Not Equal Single-Partition Paging

When querying `products_by_tenant_category`, Cassandra reads one partition in clustering order and advances forward with paging state. With a secondary index query, how the server locates and gathers rows differs; **do not assume** an index enables SQL-style global sorting or stability equivalent to a key-aligned partition.

`Slice<T>`, `CassandraPageRequest.first(size)`, and `nextPageable()` are simply supported continuation mechanisms. Page size does not cap total results and **does not eliminate** the fan-out nature of index searches. Paging state is not an immutable snapshot across HTTP requests.

### 15.3. Indexes Carry Write Costs

When adding or modifying indexes, the system must maintain auxiliary structures. Depending on index/server type:

- Every mutation can increase I/O, CPU, and write latency.
- Backfilling/building indexes over existing data consumes resources.
- Compaction, TTLs, deletes, and tombstones affect read/write costs.
- Low-selectivity queries can return huge result sets and pressure nodes/coordinators.
- Too many indexes complicate schemas, upgrades, monitoring, and recovery plans.

There is no universal "best limit" for every dataset; measure p50/p95/p99 latency, timeouts, throughput, partition/index sizes, disk, CPU, GC, and retries under representative load.

## 16. Workflow for Choosing APIs and Indexes for a New Requirement

~~~mermaid
flowchart TD
    A[Receive search requirement] --> B{Has full partition key?}
    B -->|Yes| C{Sort/range valid by clustering?}
    C -->|Yes| D[Repository or CassandraTemplate]
    C -->|No| E[Evaluate dedicated read table]
    B -->|No| F{Selective filter on indexed column?}
    F -->|Yes| G[Check capability & benchmark index]
    F -->|No| H{Full-text/fuzzy/ranking?}
    H -->|Yes| I[Dedicated search backend/service]
    H -->|No| E
    G --> J{Meets SLA, sort, and auth?}
    J -->|Yes| K[@Query/CqlTemplate with verified CQL]
    J -->|No| E
    D --> L[Integration tests and observability]
    E --> L
    I --> L
    K --> L
~~~

Practical workflow:

1. **Document the query contract**: mandatory filters, sort order, result count, pagination, and tenant scope.
2. **Inspect the real schema**: partition/clustering columns, existing indexes, index types, Cassandra version.
3. **Favor primary-key paths** if a critical query can be modeled into a well-bounded partition.
4. **Evaluate indexes** for queries on other columns when backend-supported, especially with good selectivity.
5. **Choose the Spring Data API**: repositories for CRUD, `@Query` for fixed CQL, templates for validated dynamic criteria, driver for deep control.
6. **Verify execution**: actual CQL, bind types, authorization, and index usage with appropriate tools.
7. **Test correctness and performance**: multiple tenants, large results, latency, paging, concurrent updates.
8. **Operate safely**: index/table migrations, backfills, retries, consistency, metrics, and rollback plans.

## 17. Practice Exercises

A booking platform has the table:

~~~sql
CREATE TABLE bookings_by_id (
    tenant_id uuid,
    booking_id uuid,
    customer_id uuid,
    status text,
    service_type text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, booking_id))
);
~~~

APIs needed:

~~~text
GET /tenants/{tenantId}/bookings/{bookingId}
GET /tenants/{tenantId}/bookings?status=CONFIRMED&day=2026-11-25
GET /tenants/{tenantId}/bookings?serviceType=HAIRCUT
GET /tenants/{tenantId}/bookings/search?q=hair
~~~

**Exercise A — Choosing the Read Path.**

| Requirement | Evaluation Hint |
|---|---|
| Lookup by tenant + bookingId | Use `bookings_by_id` via primary key |
| List CONFIRMED bookings for a day | Consider `bookings_by_tenant_status_day` with time bucket and clustering by `created_at` |
| Filter by serviceType | Index if version/load fits, or `bookings_by_tenant_service_type` |
| Fuzzy/full-text search for "hair" | Clarify exact semantics; likely needs a search backend |

**Exercise B — Designing a Read Model.**

~~~sql
CREATE TABLE bookings_by_tenant_status_day (
    tenant_id uuid,
    status text,
    booking_day date,
    created_at timestamp,
    booking_id uuid,
    customer_id uuid,
    service_type text,
    PRIMARY KEY (
        (tenant_id, status, booking_day),
        created_at, booking_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, booking_id ASC);
~~~

Write a `@Query` fetching a slice within `(tenant_id, status, booking_day)` using `CassandraPageRequest.first(20)` and then `slice.nextPageable()`. Explain why changing `status` between two pages must not reuse the paging state.

**Exercise C — Distinguishing Annotations and Migrations.**

A developer adds `@Indexed` to `serviceType`, then deploys the app with `schema-action: NONE`. Answer:

1. Does the physical index definitely exist?
2. How do you check `system_schema.indexes`?
3. If the cluster supports SAI, can you assume `@Indexed` creates SAI?
4. If the API needs newest-first sorting scoped to one tenant, is a single-column index enough?
5. What should the migration, index build, benchmark, and rollback plan include?

**Exercise D — Deciding the Java API.**

Pick one of the options and justify:

- `findById` using the full key.
- `@Query` for explicit CQL by `tenant_id/status/booking_day`.
- `CassandraTemplate` when an optional time range is needed on an existing clustering column.
- `CqlSession` when specialized statement options or query logic are required.
- Another search backend for ranking/fuzzy requirements.

### Self-Check Questions

1. Does `@Indexed` guarantee an index was created and will be chosen at execution time?
2. Does `@Query` make `WHERE status=?` valid without schema/index support?
3. Why can `findByCategory` parse cleanly yet remain unsuitable for Cassandra?
4. How does `WHERE tenant_id=? AND product_id=?` differ from `WHERE category=?` in access path?
5. Can SAI, SASI, and 2i be treated as synonyms?
6. Does an index on category automatically support `ORDER BY created_at DESC`?
7. Why can an index on a common value incur high cost?
8. Does `CassandraTemplate` automatically build indexes when running `Query/Criteria`?
9. When should you choose `products_by_tenant_category`?
10. Why verify physical schemas/indexes with CQL instead of looking only at annotations?

**Suggested answers:** (1) no; (2) no; (3) parser does not replace backend query capabilities; (4) one supplies the full partition key, the other filters a regular column; (5) no; (6) not automatically; (7) many rows/partitions must be scanned, fan-out, and index overhead; (8) no; (9) when it is a critical access pattern needing stable sorting and paging; (10) annotations are not migrated physical database state.

## 18. Pre-Release Checklist

- [ ] Defined the **query contract** before looking for annotations or writing repository methods.
- [ ] Entity `@Table`, `@PrimaryKeyClass`, `@PrimaryKeyColumn`, and `@Column` match physical tables.
- [ ] Understood `@Indexed` as metadata for schema-generation capabilities, **not proof of a production index**.
- [ ] Confirmed exact Cassandra version/type and support for 2i, SAI, SASI, and related operators.
- [ ] Index DDL is managed via controlled migrations with build/backfill/rollback plans.
- [ ] Actual CQL statements verified against partition keys, clustering order, and real indexes.
- [ ] Derived methods are not mistaken for a full-text search API.
- [ ] `@Query` and `Query/Criteria` only express queries Cassandra can execute.
- [ ] Never used `ALLOW FILTERING` as a default fix for poorly modeled queries.
- [ ] For critical access patterns requiring sorting/paging, evaluated a dedicated read table.
- [ ] For full-text/fuzzy/relevance needs, evaluated a backend offering matching capabilities.
- [ ] `Slice`, `LIMIT`, and paging state used properly; no arbitrary OFFSET or cursor reuse across filters.
- [ ] API authenticates tenant and access rights on every request, never relying on an index for data isolation.
- [ ] Added integration tests covering multi-tenant/category data, schemas/indexes, and query outputs.
- [ ] Measured p95/p99, timeouts, index selectivity, hot partitions, tombstones, and write amplification.
- [ ] For multiple projection tables, ensured idempotency, reconciliation, and an appropriate consistency policy.

## References

- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/cassandra/object-mapping.html).
- [Spring Data Cassandra — Repository Query Methods](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/query-methods.html).
- [Spring Data Cassandra — CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html).
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html).
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html).
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html).
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html).
