# Sharing a Cache Region with cache-ref

In MyBatis, second-level caches are typically declared per mapper namespace. This organization is straightforward when one mapper handles both reads and writes. However, an application might split read queries into `ProductReadMapper` and update operations into `ProductWriteMapper`. If the two mappers have two independent caches, updates through the write mapper do not automatically invalidate results stored in the read mapper.

`<cache-ref>` allows one namespace to reference a cache region already declared in another namespace. Related mappers share the storage region and the same invalidation scope. This is a tool for organizing the second-level cache around data relationships while preserving a mapper split suited to the Java application.

## 1. The Problem: Splitting Mappers Does Not Mean Splitting Data

Suppose the system has two namespaces:

```text
example.product.ProductReadMapper
    findById(id)
    findByCategory(categoryId)

example.product.ProductWriteMapper
    updatePrice(id, price)
    deleteById(id)
```

Both operate on the `product` table. If only the read mapper has `<cache/>`, the following sequence can return stale data:

1. Session A calls `ProductReadMapper.findById(10)` and publishes the result to the second-level cache.
2. Session B updates the price via `ProductWriteMapper.updatePrice(10, ...)`, then commits.
3. Session C calls `ProductReadMapper.findById(10)` again.
4. The read namespace's cache still holds the old entry, because a write in another namespace does not automatically know to clear that region.

MyBatis does not parse SQL to build a dependency graph between tables and caches. Reading or writing the same table does not automatically make two mappers share invalidation.

One solution is having the write mapper reference the read mapper's cache.

## 2. Syntax and Meaning

The owning namespace declares `<cache/>`:

```xml
<mapper namespace="example.product.ProductReadMapper">
    <cache/>

    <!-- Statements reading product data. -->
</mapper>
```

The referencing namespace declares `<cache-ref>`:

```xml
<mapper namespace="example.product.ProductWriteMapper">
    <cache-ref namespace="example.product.ProductReadMapper"/>

    <!-- Statements writing product data. -->
</mapper>
```

The `namespace` value in `cache-ref` is the full namespace of the mapper that owns the cache, not an XML file path, table name, or method name.

```text
ProductReadMapper  ---- declares ----> Cache region R
                                           ^
                                           |
ProductWriteMapper ---- cache-ref ---------+
```

Statements in the referencing mapper are linked to the same configured cache object. This is not an operation that copies contents from one cache to another.

Consequences:

- Cache-enabled queries across linked namespaces store results into region R.
- Write statements requesting `flushCache` in linked namespaces affect region R.
- Size, eviction, flush interval, and read/write policies are configured on the owning namespace.
- Namespaces still keep their own statement IDs and are still invoked independently through their mapper interfaces.

## 3. Sharing a Cache Region Does Not Mean Sharing Every Query Key

MyBatis cache keys include the full mapped statement ID, actual SQL, parameters, and related details like `RowBounds`.

For example, these two statements have the same SQL and parameters:

```text
example.product.ProductReadMapper.findById
example.product.ProductReportMapper.findById
```

Even when both namespaces share region R, they still have different keys due to different statement IDs. Running the query in the first mapper does not guarantee the second mapper will immediately pull that query's result from cache.

The key benefit of `cache-ref` is sharing the storage region and invalidation scope. It does not normalize identical SQL statements into the same key.

```text
Cache region R
  |
  +-- key: ProductReadMapper.findById + id=10
  |       -> read query result
  |
  +-- key: ProductReportMapper.findById + id=10
          -> report query result
```

When region R is cleared, both entries are affected, even though they came from two different statements.

## 4. Complete Example: Splitting Read and Write Mappers

### 4.1. Data and Result Object

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    price DECIMAL(12, 2) NOT NULL
);

INSERT INTO product(id, name, price)
VALUES (10, 'Ban phim', 350000.00);

INSERT INTO product(id, name, price)
VALUES (20, 'Chuot', 150000.00);
```

The default XML cache uses read/write mode with serialization. The bean in the example implements `Serializable`:

```java
package example.product;

import java.io.Serializable;
import java.math.BigDecimal;

public class Product implements Serializable {
    private static final long serialVersionUID = 1L;

    private long id;
    private String name;
    private BigDecimal price;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

If the result object has child beans or collections containing other objects, evaluate the entire serialized graph, not just the root class.

### 4.2. Mapper Interfaces

```java
package example.product;

import org.apache.ibatis.annotations.Param;

public interface ProductReadMapper {
    Product findById(@Param("id") long id);
}
```

```java
package example.product;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface ProductWriteMapper {
    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

### 4.3. XML Owning the Cache

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductReadMapper">
    <cache eviction="LRU"
           size="512"
           readOnly="false"/>

    <resultMap id="productResult" type="example.product.Product">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findById"
            resultMap="productResult"
            useCache="true">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

`size="512"` limits the number of entries in the shared cache region, not 512 separate entries per referencing namespace and not 512 rows of data.

### 4.4. XML Referencing the Cache

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductWriteMapper">
    <cache-ref namespace="example.product.ProductReadMapper"/>

    <update id="updatePrice" flushCache="true">
        UPDATE product
        SET price = #{price}
        WHERE id = #{id}
    </update>
</mapper>
```

`flushCache=true` is the default for `update`, yet it is written explicitly in the example to show intent. A mapper with only write statements can still need `cache-ref`, because the write statement must know which cache region to invalidate.

Do not declare another separate cache on the write mapper if the goal is to share the read mapper's cache. Cache policy is decided in the owning namespace, while the write mapper only references it.

### 4.5. Registering Both Mappers

Example MyBatis configuration snippet:

```xml
<configuration>
    <settings>
        <setting name="cacheEnabled" value="true"/>
    </settings>

    <!-- Application environments or datasource are configured here. -->

    <mappers>
        <mapper resource="example/product/ProductReadMapper.xml"/>
        <mapper resource="example/product/ProductWriteMapper.xml"/>
    </mappers>
</configuration>
```

This configuration snippet illustrates mapper registration; add your datasource or environment according to the actual application. MyBatis has a mechanism to resolve incomplete configuration references during construction, but the owning mapper must ultimately be loaded and have a valid cache. Do not rely on a file merely existing on disk without being registered.

If the application sets `cacheEnabled=false`, declaring `cache-ref` does not re-enable the second-level cache. The session's local cache remains a separate mechanism.

## 5. Tracing the Lifecycle with Independent Sessions

The code below assumes the factory is configured with the two mappers above. For clear observation, start with an empty cache, no other process modifying the table, and use new sessions at each stage.

### 5.1. Loading and Publishing the Read Result

```java
try (SqlSession sessionA = sqlSessionFactory.openSession()) {
    ProductReadMapper mapper = sessionA.getMapper(ProductReadMapper.class);
    Product product = mapper.findById(10L); // SELECT from database.

    System.out.println(product.getPrice()); // 350000.00
    sessionA.commit(); // Publish pending cache result.
}
```

The result is placed into the second-level cache under the transactional cache mechanism. In the example, `commit()` is called explicitly to create an easily verifiable publishing boundary.

### 5.2. Reading Again from Another Session

```java
try (SqlSession sessionB = sqlSessionFactory.openSession()) {
    ProductReadMapper mapper = sessionB.getMapper(ProductReadMapper.class);
    Product product = mapper.findById(10L);

    System.out.println(product.getPrice()); // 350000.00
}
```

If the entry is still in cache, B may not issue SQL. Because A and B are two different sessions, B does not use A's local cache.

### 5.3. Writing Through the Referencing Mapper

```java
try (SqlSession sessionC = sqlSessionFactory.openSession()) {
    ProductWriteMapper mapper = sessionC.getMapper(ProductWriteMapper.class);

    int affectedRows = mapper.updatePrice(
            10L,
            new BigDecimal("390000.00"));

    if (affectedRows != 1) {
        throw new IllegalStateException("Did not update exactly one product");
    }

    sessionC.commit();
}
```

C runs a write requesting a cache clear, and that statement is linked to region R via `cache-ref`. When the cache transaction completes, the shared region is invalidated.

Clearing in the shared region should not be understood as happening instantaneously system-wide the moment Java calls `updatePrice`. MyBatis manages cache operations alongside transaction lifecycle; commit and rollback paths must be handled properly.

### 5.4. Reading After the Write Has Committed

```java
try (SqlSession sessionD = sqlSessionFactory.openSession()) {
    ProductReadMapper mapper = sessionD.getMapper(ProductReadMapper.class);
    Product product = mapper.findById(10L);

    System.out.println(product.getPrice()); // 390000.00
}
```

If no other query has repopulated that entry, D must execute SQL to fetch the new result. The key point is that a write statement in a different namespace still invalidated the read mapper's cache because both reference region R.

In Spring integration, commit and rollback boundaries are managed by the transaction manager. Do not carry manual `commit()` calls from plain `SqlSession` examples over to Spring-managed `SqlSessionTemplate`.

## 6. Invalidation by Region, Not Per Row

Suppose region R currently holds:

```text
findById(10)
findById(20)
findByCategory(5)
countAvailableProducts()
```

When `updatePrice(10, ...)` with `flushCache=true` completes its transaction, MyBatis does not calculate that only the `findById(10)` entry is affected. The related cache region is cleared by the general mechanism; entries for product 20 or statistics may also need to be reloaded.

The advantage is a simpler mechanism that is easier to guarantee when multiple queries depend on the same dataset. The cost is that queries not directly related to the modified row also lose their cached results.

Therefore, grouping namespaces into the same region must be based on data relationships and write frequency:

| Organization Approach | Benefit | Cost to Evaluate |
|---|---|---|
| One read/write mapper and one cache | Few references, clear scope | Mapper can grow large |
| Multiple mappers sharing one region | Preserves split responsibilities, writes invalidate together | One write clears cache for multiple query groups |
| Multiple independent regions | Reduces interference between independent data | Error-prone if regions actually depend on the same data |
| No second-level cache for the query group | Avoids a source of stale data in this cache | Increases database query demand |

Do not lump every mapper in the application into one region just to avoid dependency analysis. A frequently written table can wipe out most of the cache benefit for rarely changing datasets.

## 7. `cache-ref` Does Not Replace Statement Attributes

| Configuration | Effect When Mappers Share a Region |
|---|---|
| `useCache=true` on `select` | Allows the query to use the shared second-level cache |
| `useCache=false` on `select` | Skips second-level read/write for that query; local cache can still work |
| `flushCache=true` on `select` | Query requests clearing related cache before its processing path |
| `flushCache=true` on write statement | Requests invalidating the shared region per transaction lifecycle |
| `flushCache=false` on write statement | Drops the statement's second-level flush request, potentially leaving stale results |

A write statement does not need to “use cached results” to affect the cache. `cache-ref` binds the statement to the managed region; `flushCache` determines the related flush request.

Do not disable `flushCache` on write statements just to keep a high cache hit rate. If that statement modifies data stored by queries in the region, stale results may continue to be served.

## 8. Scopes That cache-ref Does Not Automatically Handle

### 8.1. Another Session's Local Cache

Suppose session A has read a product and holds the result in its local cache. Session B updates through a mapper with `cache-ref` and commits.

Clearing the second-level region does not broadcast a notification to clear the local cache of every open session. A may still reuse its local result depending on the call flow and configuration. Meanwhile, a query that actually reaches the database is also governed by the transaction isolation level.

To test second-level invalidation, use a new read session after commit. For concurrent business logic, consider session lifecycle, isolation level, locking, or version checks as needed.

### 8.2. SQL Run Outside Linked Mappers

The following sources are not automatically connected to region R merely by having `cache-ref`:

- Direct JDBC not going through a linked mapped statement.
- Another application writing to the same table.
- ETL jobs, admin tools, or operational scripts.
- A third mapper not participating in the shared region that still modifies related data.

If those write paths exist, you need an appropriate consistency strategy: controlling write paths, emitting invalidation events, using a cache implementation with suitable mechanisms, or disabling second-level caching for those queries.

Declaring `flushInterval` can bound cache retention per the cache's mechanism, yet it does not provide immediate invalidation after every data change.

### 8.3. Multiple SqlSessionFactories or Multiple Instances

With the default in-memory cache, cache references are resolved within the corresponding MyBatis configuration. Two independent `SqlSessionFactory` instances or two JVMs do not automatically share the same region just because their XML files share a namespace.

When deploying multiple application instances, evaluate where the cache actually lives and how invalidation is synchronized. `cache-ref` only resolves relationships between mappers within a configuration; it does not implement a distributed mechanism on its own.

### 8.4. ResultMaps and SQL Fragments

`cache-ref` does not import all definitions from another mapper into the current namespace. To reuse a `resultMap` or SQL fragment, reference its identifier explicitly via its own mechanism, such as `resultMap="example.product.ProductReadMapper.productResult"` when configuration permits and the definition has been loaded.

Sharing a cache also does not give `ProductWriteMapper` the `findById` method of `ProductReadMapper`. Mapper interfaces and mapped statements must still match by namespace, ID, and corresponding signature.

## 9. Corresponding Annotation Configuration

When using annotation-based mappers, you can use `@CacheNamespace` on the owning mapper and `@CacheNamespaceRef` on the referencing mapper:

```java
@CacheNamespace
public interface ProductReadMapper {
    @Select("SELECT id, name, price FROM product WHERE id = #{id}")
    Product findById(@Param("id") long id);
}
```

```java
@CacheNamespaceRef(ProductReadMapper.class)
public interface ProductWriteMapper {
    @Update("UPDATE product SET price = #{price} WHERE id = #{id}")
    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

The annotations reside in `org.apache.ibatis.annotations`. For beans whose property names match column names as in the example, simple mapping can work by auto-mapping rules; complex mappings should still be declared explicitly.

This is an alternative configuration style to the XML example, not a requirement to declare both sets of identical definitions simultaneously. If an application mixes annotations and XML, clearly identify where the cache is owned and inspect the actual configuration to avoid competing definitions or broken namespace references.

## 10. Testing Cache-Sharing Behavior

Do not merely verify that the application starts up successfully. A syntactically valid `cache-ref` configuration may still fail to cover all actual write paths.

### 10.1. Core Test

Use fixed initial data and a clean factory/cache:

1. Session A calls `ProductReadMapper.findById(10)` and commits to publish the cache.
2. Session B calls the same statement again; verify no additional `SELECT` runs over JDBC if the entry is still valid.
3. Session C calls `ProductWriteMapper.updatePrice(10, ...)` and commits.
4. New session D calls `ProductReadMapper.findById(10)`.
5. Verify a reload query runs and the new price matches the committed data.

Use SQL logging during development or a counter around the datasource in integration tests. Counting mapper method calls does not reflect actual query executions.

### 10.2. Additional Scenarios

| Scenario | Outcome to Observe |
|---|---|
| Remove `cache-ref` from write mapper | Stale data can be reproduced on the read mapper after a write |
| Cache has both `id=10` and `id=20`, write to 10 | Region is cleared; entry for 20 may also need reloading |
| Same SQL but different namespace/statement ID | Do not share a single result key by default |
| Write statement rolls back | Uncommitted data is not published as a valid result |
| Another write mapper not participating in the region | Update path can exist without invalidating the cache |
| Read session already existed before writer's commit | Isolate local cache effect from second-level cache |
| Running with two independent factories | Do not assume their default caches are synchronized |
| A child object does not support serialization | Errors can occur when publishing or retrieving from default cache |

Rollback tests should check both database contents and values re-read through a new session. Do not infer correctness solely from whether extra SQL ran.

## 11. Diagnosing Configuration Errors

| Symptom | Where to Check |
|---|---|
| Unresolved cache reference error | Is the namespace exact; has the owning mapper been loaded and declared a cache |
| Runs without error, yet reads stay stale after writes | Is the write statement in the same region; was `flushCache` disabled; did the transaction commit |
| Write finishes, new reads are fresh, yet an old session still sees stale data | Check local cache and transaction isolation level |
| Second-level cache does not appear active | `cacheEnabled`, cache declaration, `useCache`, publishing boundary, and eviction conditions |
| Cache is cleared too frequently | Does the shared region include a frequently written data group |
| One namespace seems to consume all capacity | `size` applies to the entire region; inspect key counts and result sizes per statement |
| Multiple instances return different results | Identify cache implementation and synchronization across processes |

Reference the clearly owning cache namespace directly. Avoid creating hard-to-follow reference chains or reference cycles where no namespace actually declares a cache. Such setups complicate reference resolution and maintenance without adding consistency benefits.

## 12. How to Choose a Shared Region

A well-chosen cache region needs to cover the write paths affecting results in that region while keeping invalidation overhead acceptable. For products, you might consider updates to price, name, status, and category; for joined queries, consider the related tables as well.

If a query combines data from multiple groups with very different change frequencies, tying everything to the same region can make the cache ineffective. In that case, consider splitting the query, not caching that aggregate query, or using an application-level cache with clearer key and invalidation policies.

`cache-ref` shines when an application wants to split mappers while still managing a shared data region. To use it properly, track three things together: which namespace owns the cache, which write statements can make results stale, and which transaction is responsible for publishing the invalidation.