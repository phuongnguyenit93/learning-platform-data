# Enabling Second-Level Cache by Namespace

MyBatis's second-level cache allows multiple `SqlSession` instances to share query results belonging to the same cache region. The typical way to enable it is by declaring `<cache/>` in the Mapper XML of the namespace to be cached.

This is a data-access-layer decision: the application still actively writes SQL, while MyBatis can serve query results from the cache instead of executing the SQL again. To use it properly, you must identify not only where the cache is declared, but also which data write paths are responsible for clearing that cache.

## 1. What Does “By Namespace” Mean?

In Mapper XML, a namespace identifies a group of mapped statements:

```xml
<mapper namespace="example.catalog.ProductMapper">
    <!-- Statements of ProductMapper. -->
</mapper>
```

When `<cache/>` is present, this namespace has a second-level cache region bound to its statements. When using a Mapper interface, the namespace is typically the fully qualified name of the corresponding interface.

```text
Application SqlSessionFactory
    |
    +-- namespace example.catalog.ProductMapper --> product cache
    |       ^                              ^
    |       |                              |
    |   SqlSession A                   SqlSession B
    |
    +-- namespace example.account.UserMapper --> separate user cache
```

The cache is not a shared map keyed by table name. Two namespaces querying the same `product` table do not automatically share a cache or notify each other of invalidations.

With the default cache implementation, the cache region belongs to the active MyBatis configuration in the process. Two application processes or two independent factories do not inherently share a single cache memory merely because their namespaces have the same name.

## 2. Three Basic Conditions for a SELECT to Use Second-Level Cache

For a regular read query, the following must all be present simultaneously:

1. The MyBatis configuration's caching mechanism is enabled, typically the default `cacheEnabled=true`.
2. The statement is bound to a cache, typically via the namespace's `<cache/>` or an explicitly configured cache reference.
3. The statement is allowed to use the second-level cache, typically the default `useCache=true` on `SELECT`.

Global configuration example:

```xml
<settings>
    <setting name="cacheEnabled" value="true"/>
</settings>
```

Declaring this setting alone does not create a cache for every Mapper. Conversely, having `<cache/>` while the actual factory has `cacheEnabled` disabled means you cannot expect the second-level execution path to operate.

Special query forms, such as queries using a custom `ResultHandler`, should not be assumed to behave like ordinary list-returning queries. This lesson uses Mappers returning entities or lists to clarify the basic mechanism.

## 3. Example of Enabling Cache in a Mapper XML

### 3.1. Serializable Model

The default cache uses read/write mode, which copies results via Java serialization. Objects in the result graph must satisfy serialization requirements.

```java
package example.catalog;

import java.io.Serializable;
import java.math.BigDecimal;

public class Product implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String name;
    private BigDecimal price;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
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

If `Product` also contains a `Category`, a list of attributes, or other child objects, merely adding `implements Serializable` to the outermost class is not enough. All objects serialized as part of that graph must also be serializable.

### 3.2. Mapper Interface

```java
package example.catalog;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

### 3.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
        PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.catalog.ProductMapper">

    <cache/>

    <select id="findById" resultType="example.catalog.Product">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>

    <update id="updatePrice">
        UPDATE product
        SET price = #{price}
        WHERE id = #{id}
    </update>

</mapper>
```

Assuming the Mapper is registered and the XML resource is loaded by the factory, `findById` can use the second-level cache. `updatePrice` defaults to clearing the namespace's cache along transaction boundaries.

You do not need to write `useCache="true"` on every `SELECT` when accepting the default. However, writing it explicitly can be helpful if the team wants to make the policy clear on sensitive statements.

## 4. Verifying with Two Different SqlSessions

Reading the same ID twice in a single session is insufficient to prove the second-level cache works, because the first-level cache can also serve the second read.

A clearer test is warming the cache in the first session, completing the read transaction, and then opening a new session:

```java
try (SqlSession firstSession = sqlSessionFactory.openSession()) {
    ProductMapper firstMapper = firstSession.getMapper(ProductMapper.class);
    Product product = firstMapper.findById(10L);

    // Publishes pending entries of the read transaction in this example.
    firstSession.commit();
}

try (SqlSession secondSession = sqlSessionFactory.openSession()) {
    ProductMapper secondMapper = secondSession.getMapper(ProductMapper.class);
    Product product = secondMapper.findById(10L);

    // Can receive from second-level cache, even though this is a new SqlSession.
    secondSession.commit();
}
```

Assuming the cache initially lacked this entry, the data did not change, the same factory is used, and the entry was not evicted in between:

- The first session executes `SELECT` to load the data.
- After the entry is published, the second session can receive the result without executing `SELECT` again.

Observing SQL logs or counting JDBC calls helps confirm the path taken. Comparing `productA == productB` is unsuitable for proving a second-level cache hit, because the default read/write mode can return object copies.

## 5. Why Care About Commit and Rollback?

MyBatis manages the second-level cache through a cache layer with transactional behavior. A newly read result can be held in a staging area before being published to the shared cache.

```text
Session A reads data
    |
    +-- cache miss --> run SELECT
    |
    +-- hold result pending cache update
    |
    +-- completes successfully --> publish entry
    |
Session B reads same key --> can use published entry
```

A rollback correspondingly discards those pending cache updates, rather than treating every result read during that transaction as successfully published data.

Do not assume “immediately after every SELECT, all other sessions can use the result.” Nor should you assume only an explicit `commit()` call can publish entries: closing a read-only session or how MyBatis-Spring completes a transaction also participates in this process. Calling `commit()` in the example above is meant to create a clear boundary for observation.

With Spring, let the infrastructure manage commit, rollback, and session closing according to transactions. Do not manually call commit on a session managed by `SqlSessionTemplate` to force the cache to work.

## 6. Default Values of `<cache/>`

The shorthand `<cache/>` declaration uses the built-in cache's default policies:

| Attribute | Typical Default | Meaning |
|---|---|---|
| `eviction` | `LRU` | Evicts the least recently used entry when reclaiming up to the limit |
| `size` | `1024` | Limit by number of entries, not bytes or rows in results |
| `flushInterval` | Unset | No timed flush interval unless declared |
| `readOnly` | `false` | Uses read/write mode with copying via serialization |
| `blocking` | `false` | Does not enable blocking to coordinate loading the same missing key |

An explicit configuration for a small catalog dataset:

```xml
<cache eviction="LRU"
       size="256"
       flushInterval="60000"
       readOnly="false"/>
```

`flushInterval` is in milliseconds. Understand this as a timed flush mechanism of the built-in cache, checked when the cache is accessed; do not treat it as a background job refreshing data down to the second.

A single entry can hold an entire large list. Therefore, `size="256"` does not cap the total number of entities in memory at 256. Inspect actual result sizes and parameter diversity.

`flushInterval` also does not proactively re-run SQL to load data. After being flushed, a new matching request will execute the query and can repopulate the cache.

## 7. Read/Write vs. Read-Only: Do Not Switch Just to Avoid Serialization Errors

### 7.1. `readOnly="false"`

This is the default choice. The cache uses an object-copying mechanism so different readers do not easily share the exact same mutable Java instance.

The advantage is reducing the risk that one reader mutates an object and alters the data another reader receives from cache. The cost is serialization and requiring a serializable object graph.

If serialization errors occur when completing a transaction or when the cache is used, inspect the entire result graph, not only the outermost entity class.

### 7.2. `readOnly="true"`

```xml
<cache readOnly="true"/>
```

This mode can return the same object reference from the cache to different readers. It is suitable when the application guarantees data is treated as immutable and does not modify objects retrieved from cache.

The name `readOnly` does not forbid SQL `UPDATE` on the table and does not automatically make JavaBeans immutable. If code calls `setName`, adds elements to a list, or mutates child objects, the shared cached data can be affected.

Do not switch to `readOnly="true"` just to bypass the `Serializable` requirement without controlling how results are used.

## 8. SELECT Participates in Cache and DML Clears Cache

Key statement-level defaults:

| Statement Type | `useCache` Typical Behavior | Default `flushCache` |
|---|---|---|
| `SELECT` | Allows using second-level cache when a cache is bound to the statement | `false` |
| `INSERT`, `UPDATE`, `DELETE` | Not read statements that use cached results | `true` |

### 8.1. Skipping Second-Level Cache for One Query

```xml
<select id="findLivePrice"
        resultType="java.math.BigDecimal"
        useCache="false">
    SELECT price
    FROM product
    WHERE id = #{id}
</select>
```

This query does not use the second-level cache per `useCache`. However, it is still subject to the first-level cache within the same session. When investigating a read that does not run SQL, distinguish these two layers.

### 8.2. DML Defaults to Requesting Related Cache Region Flush

Within the same namespace, the example's `updatePrice` statement requests clearing the cache. When the write transaction commits successfully, stale entries in that cache region are invalidated under the transactional cache mechanism.

```text
ProductMapper cache holds old price
    |
    +-- write transaction runs updatePrice
    |
    +-- commit --> flush related cache region
    |
    +-- new read with new session --> reload if no matching entry exists
```

If the write rolls back, understand both the database transaction and how pending cache changes are handled on the rollback path. Do not disable `flushCache` on write statements just to keep cache hits, as that easily leaves stale results behind.

Clearing does not happen per updated primary key. With the regular built-in cache, one write statement can clear the entire related namespace cache region, including queries with other parameters.

## 9. Biggest Risk: Writing in Another Namespace

Suppose `ProductQueryMapper` has `<cache/>` and contains:

```sql
SELECT id, name, price
FROM product
WHERE id = ?
```

Yet updates reside in `ProductCommandMapper`, a different namespace:

```sql
UPDATE product
SET price = ?
WHERE id = ?
```

MyBatis does not parse SQL to realize both statements use the `product` table. Committing in `ProductCommandMapper` does not automatically clear `ProductQueryMapper`'s cache.

The same issue appears when a query caches a multi-table `JOIN` result while writes to related tables occur in other namespaces. For example, a product result containing a category name may stay stale after `CategoryMapper` renames the category.

Design options to consider:

- Place read and write statements for the same data domain in a cache region with a consistent policy.
- Use cache referencing when multiple namespaces truly need to share one region and invalidate it together.
- Do not enable second-level caching for queries whose input-data modification paths are not under control.
- If data is modified by another application, JDBC outside MyBatis, or background jobs, put an appropriate supplementary invalidation strategy in place.

A timed flush interval can bound how long stale data stays around in some flows, but it does not replace correctness guarantees when the business requires immediate updates.

## 10. Declaring via Annotation When Using Annotation Mappers

For a Mapper defining SQL with annotations, you can declare a cache with `@CacheNamespace`:

```java
package example.catalog;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.CacheNamespace;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

@CacheNamespace(size = 256, readWrite = true)
public interface ProductMapper {
    @Select("SELECT id, name, price FROM product WHERE id = #{id}")
    Product findById(@Param("id") long id);

    @Update("UPDATE product SET price = #{price} WHERE id = #{id}")
    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

In the annotation, the attribute name is `readWrite`; `readWrite=true` corresponds to intending read/write mode, whereas XML uses `readOnly=false`. Avoid reading these two names as if their boolean polarity pointed in the same direction.

This is an alternative to the XML example, not a requirement to add both declarations to the same namespace. In projects mixing XML and annotations, establish one consistent cache configuration, avoid duplicate declarations, and verify that statements actually bind to the intended cache.

## 11. Spring Boot Integration

When using the MyBatis Spring Boot starter with its corresponding configuration mechanism, you can state the global setting explicitly:

```yaml
mybatis:
  configuration:
    cache-enabled: true
```

This is still only a global switch; `<cache/>` or the matching annotation must still be declared for namespaces you want to cache. Ensure the XML is loaded by the factory actually serving the Mapper.

A write service typically lets Spring manage transactions:

```java
@Transactional
public void changePrice(long productId, BigDecimal newPrice) {
    productMapper.updatePrice(productId, newPrice);
}
```

Transaction completion is the milestone to observe when verifying cache invalidation. If the method throws an exception and rolls back, do not evaluate it as a committed write.

Also use a new session or a new read transaction when verifying results after an update. An existing read session holding its own local cache is not automatically cleared merely because another session just committed and cleared the second-level cache.

## 12. A Complete Verification Scenario

Prepare a product record, enable SQL logging, and use the same factory throughout the scenario:

| Step | Action | What to Observe |
|---|---|---|
| 1 | Session A reads `findById(10)` when cache is empty, then completes successfully | SQL runs and there is an opportunity to publish the second-level entry |
| 2 | New session B reads the same statement and parameters | Potentially no SQL thanks to the second-level cache |
| 3 | Session C updates the price in the same namespace and commits | Write succeeds, related cache region is cleared |
| 4 | New session D reads the product again | SQL runs if entry has not been reloaded; receives updated price per transaction |
| 5 | New session E reads the same key after D publishes the entry | Can use the repopulated second-level cache |

For a meaningful test, do not just rename variables inside the same `SqlSession`. Genuinely create independent sessions or equivalent transaction boundaries in Spring.

When results do not match, check in order: whether the factory enables caching, whether the namespace declares a cache, whether the XML is loaded, whether the statement has `useCache=false`, whether the loading session completed, and whether any write cleared the cache in between.

If the bug is stale data after a write, also check the write statement's namespace, tables the query depends on, the reading session's local cache, and other processes that could modify the data.

## 13. When Should You Enable It?

Namespace-based second-level caching is generally easier to control for data that is read often, changed rarely, has reasonable result sizes, and has clearly organized write paths. Small catalog datasets may fit better than queries with countless filter combinations, huge results, or immediate cross-system update reflection requirements.

Before enabling it for a namespace, understand what data produces the result, who can modify that data, and how edits clear the cache region. Then measure reduced SQL count, memory footprint, and object-copying overhead to know the real benefit.

Declaring `<cache/>` is a short configuration step, yet namespace and transaction boundaries are what determine whether the cache serves accurate data to your application.