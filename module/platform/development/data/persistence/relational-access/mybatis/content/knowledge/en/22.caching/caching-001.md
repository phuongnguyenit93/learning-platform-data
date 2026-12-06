# Distinguishing Local Cache from Second-Level Cache

In MyBatis, invoking the same `SELECT` statement multiple times does not necessarily result in multiple database queries. Results may be served from the local cache of `SqlSession` or from the second-level cache of the mapper namespace. These two layers differ in their lifetime, sharing scope, and invalidation rules.

Properly distinguishing these two cache layers helps explain three common phenomena: calling a mapper without seeing SQL in the logs; two reads returning the exact same Java object; or data in one mapper remaining stale after another mapper has updated the table. This also forms the basis for choosing how to configure, test, and optimize queries while maintaining control over consistency.

## 1. What Does the Cache Store?

MyBatis's query cache stores results associated with a cache key. This key includes components such as:

- The mapped statement ID, including the namespace and statement name.
- The actual SQL after processing dynamic SQL.
- The parameter values passed into the SQL.
- Pagination via `RowBounds` and environment information when configured.

Therefore, two statements with the same SQL string but different IDs do not automatically share a cache entry. Two invocations of the same statement with different `id` values also produce two different keys.

The cache is not a mechanism for tracking every object by primary key like an ORM persistence context. Nor does MyBatis automatically detect that a Java property has been modified to issue an `UPDATE` statement. To change data in the database, the application must still invoke the corresponding mapped statement.

Beyond these two layers, the database, driver, or application tier may have their own caches. A fast SQL query alone is not sufficient proof that MyBatis retrieved the result from its cache.

## 2. Comparison Table

| Criterion | Local Cache (commonly called First-Level Cache) | Second-Level Cache |
|---|---|---|
| Typical scope | A single `SqlSession` | Mapper namespace with cache configured |
| Shared between two independent sessions? | No | Yes, if accessing the same published cache |
| Default state | Active; `localCacheScope` defaults to `SESSION` | Infrastructure enabled via `cacheEnabled=true`, but each namespace must declare a cache |
| Main configuration | `localCacheScope=SESSION` or `STATEMENT` | `<cache/>`, `<cache-ref/>`, `@CacheNamespace`, and related attributes |
| When results can be reused | Within the current local cache scope | After pending cache data is published according to the transaction/session lifecycle |
| Effect of `useCache=false` on `select` | Does not disable local cache | Skips reading/writing second-level cache for that statement |
| When mapper runs a write statement | Local cache is cleared when executing the write | Namespace cache is marked for flushing per `flushCache`; publishing is tied to the transaction |
| On session `commit` or `rollback` | Local cache is cleared | Commits or discards pending cache changes according to transaction handling |
| On session `close` | Local cache ends with the session | Published cache is not cleared merely because one session closes |
| Impact of SQL run outside MyBatis | Not automatically aware | Not automatically aware |

“Shared second-level cache” must be understood within the scope of the specific cache implementation. With the default `<cache/>`, it is an in-memory cache of the active MyBatis configuration; it does not automatically become a distributed cache across multiple JVMs or independent `SqlSessionFactory` instances.

## 3. Local Cache: Reuse Within a Single SqlSession

### 3.1. Default SESSION Scope

With `localCacheScope=SESSION`, query results are kept in the local cache of the executor bound to the session. Two executions of the same statement, SQL, parameters, and other key components within one session can reuse the result.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findByIdWithoutL2(10L);
    Product second = mapper.findByIdWithoutL2(10L);

    System.out.println(first == second); // Typically true in this example.
}
```

Here, `findByIdWithoutL2` is declared with `useCache=false` to exclude the second-level cache from observation. If there is no cache-clearing event in between, the second call does not need to execute SQL and can return the exact same object from the first call.

A notable consequence:

```java
Product first = mapper.findByIdWithoutL2(10L);
first.setName("Name modified only in memory");

Product second = mapper.findByIdWithoutL2(10L);
System.out.println(second.getName());
```

The second read may see the modified name, even though the application never called `UPDATE`. That is a modification on the same reused Java object, not proof that the data was persisted to the database. Avoid arbitrarily mutating queried objects while they may still be reused in the same session; convert to a separate DTO when transforming data for presentation.

### 3.2. Events That Clear Local Cache

Common operations include:

- Executing a write mapped statement through the executor, such as `insert`, `update`, or `delete`.
- Calling `commit()` or `rollback()` on the session.
- Calling `session.clearCache()`.
- Closing the session.
- Running a statement configured with `flushCache=true`.

`session.clearCache()` only clears the local cache. It is not a command to clear the second-level cache of all mappers.

If another system updates data directly in the database, the current session is not automatically notified. A subsequent read may still use the local cache, even if the database transaction would allow seeing the new data.

### 3.3. STATEMENT Scope

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

This configuration limits local cache sharing to the execution of a single statement; subsequent independent mapper calls do not reuse the previous call's local result. MyBatis still needs the local cache mechanism during query processing, including nested mappings and nested queries.

`STATEMENT` does not disable the second-level cache. If the namespace has a cache and the statement has `useCache=true`, the next call can still receive results from the second-level cache. Therefore, changing only `localCacheScope` and concluding that “every call executes SQL” is insufficient.

## 4. Second-Level Cache: Shared by Namespace

### 4.1. Global Enablement and Mapper-Level Activation

The following configuration allows mappers to use the second-level cache:

```xml
<settings>
    <setting name="cacheEnabled" value="true"/>
    <setting name="localCacheScope" value="SESSION"/>
</settings>
```

`cacheEnabled` defaults to `true`, but that does not create a cache for every mapper. In XML, the namespace needs the declaration:

```xml
<mapper namespace="example.product.ProductMapper">
    <cache/>
    <!-- resultMaps and statements -->
</mapper>
```

When `cacheEnabled=false`, MyBatis's second-level cache is not used; the local cache still retains its own role. For annotation-based mappers, `@CacheNamespace` is a corresponding way to declare a cache. Check the actual configuration if the application mixes XML and annotations.

### 4.2. Namespace Is the Invalidation Boundary

The second-level cache is bound to the namespace and does not automatically analyze table dependencies across SQL statements.

Suppose:

- `ProductMapper.findById` reads from the `product` table and uses `ProductMapper`'s cache.
- `InventoryMapper.updateProductPrice` also updates the `product` table, but belongs to a different namespace.

A write statement in `InventoryMapper` does not automatically find and flush `ProductMapper`'s cache just because both touch the `product` table. The next read through `ProductMapper` may receive stale results.

One design option is to group related queries into the same namespace. If multiple mappers truly need to share one cache, a mapper can reference the owning namespace's cache:

```xml
<mapper namespace="example.inventory.InventoryMapper">
    <cache-ref namespace="example.product.ProductMapper"/>

    <update id="updateProductPrice">
        UPDATE product
        SET price = #{price}
        WHERE id = #{id}
    </update>
</mapper>
```

Both namespaces then share the cache and the same invalidation scope. This approach also widens the flush scope, so write frequency, the number of affected queries, and dependency structure must be evaluated. Avoid tying all mappers to one cache just to skip data dependency analysis.

### 4.3. Cache Publishing Is Tied to Transactions

The second-level cache is not simply updated at the moment each `SELECT` returns. MyBatis manages pending cache entries and cache flushes through a transactional cache mechanism.

An easily observed read flow is:

1. Session A runs a query and retrieves data from the database when no matching entry exists in the cache.
2. The result is held so it can be placed into the second-level cache.
3. A completes cache publishing, for example via `commit()`.
4. Session B reads the same key and can retrieve the data from the second-level cache.

Closing a read-only session along a normal completion path can also publish pending cache entries. However, do not replace application transaction management rules with the assumption that “calling `close` guarantees data is committed.” A session with unfinished changes must be handled properly by transaction semantics, and a rollback path can discard pending cache entries.

In the test examples below, we call `commit()` explicitly on the source session to avoid depending on session-closing path details. With Spring, let the transaction manager handle commit and rollback.

For write statements, the namespace cache is typically marked to be flushed; clearing the shared cache is handled when the cache transaction completes. Do not interpret this as “the moment `UPDATE` is called, every other session immediately loses its cache.”

### 4.4. Default Configuration of `<cache/>`

With the default XML cache, key characteristics include:

- LRU eviction policy.
- Default size of 1,024 cache entries, not 1,024 bytes or 1,024 rows.
- No timed flush interval unless `flushInterval` is declared.
- Default read/write mode uses serialization to return object copies, so result objects and serialized related objects must support `Serializable`.

A cache entry for a list query can contain many rows, so looking at `size` alone is not enough to estimate memory usage.

Customization example:

```xml
<cache eviction="LRU"
       size="512"
       flushInterval="60000"
       readOnly="false"/>
```

`flushInterval` is specified in milliseconds. It is a timed flush mechanism of the cache implementation, not a guarantee that data is always fresh within 60 seconds under all transactional and concurrent conditions.

If `readOnly=true` is used, the cache can share the same result objects directly without creating copies by default. Only choose this when the objects are truly used as immutable data and callers do not modify them. Setting `readOnly=true` does not automatically make a JavaBean immutable.

## 5. Lookup Order: Second-Level First, Local Second

In an executor configuration with second-level caching, an eligible query typically follows this flow:

```text
Invoke SELECT mapped statement
           |
           v
Second-level cache exists and statement allows it?
           |
           +-- Yes, cache hit --> Return result from second-level cache
           |
           v
Executor checks local cache
           |
           +-- Cache hit -------> Return local result
           |
           v
Execute SQL via JDBC
           |
           v
Store in local cache; record pending second-level cache entry if applicable
```

Cache eligibility also depends on the statement type and invocation method; for example, a query with a custom `ResultHandler` does not go through the regular second-level cache mechanism like a list-returning query.

The key point to remember is that the second-level cache is checked in a wrapper around the executor. Do not use the mental model “always check first-level then check second-level” to reason about actual behavior.

## 6. `useCache` and `flushCache` Control Two Different Things

| Attribute | Primary Meaning | Typical Default |
|---|---|---|
| `useCache` on `select` | Allows the statement to read from and write to the second-level cache | `true` |
| `flushCache` on `select` | Requests flushing related caches when executing the statement | `false` |
| `flushCache` on `insert`, `update`, `delete` | Requests invalidating the related namespace cache | `true` |

Example bypassing the second-level cache:

```xml
<select id="findByIdWithoutL2"
        resultMap="productResult"
        useCache="false">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

This statement can still hit the local cache when called repeatedly within the same session under `localCacheScope=SESSION`.

If a special statement needs to bypass the second-level cache and flush related caches when called, it can be declared as:

```xml
<select id="findByIdAndFlush"
        resultMap="productResult"
        useCache="false"
        flushCache="true">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

This has a broad impact on the namespace cache and should not be applied indiscriminately to every query. When the goal is only to avoid local reuse across calls, evaluate `localCacheScope=STATEMENT`; when the goal is to skip the second-level cache for a query, evaluate `useCache=false`.

Do not set `flushCache=false` on a write statement just to increase the cache hit rate. If the write modifies data that a query has cached, keeping the cache can cause the application to read stale data. Furthermore, a write through the executor still clears the local cache; this attribute does not turn a write operation into one that leaves the first-level cache untouched.

## 7. Complete Example to Observe Both Cache Layers

### 7.1. Sample Data

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    price DECIMAL(12, 2) NOT NULL
);

INSERT INTO product(id, name, price)
VALUES (10, 'Ban phim', 350000.00);
```

Result bean:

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

Mapper interface:

```java
package example.product;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);

    Product findByIdWithoutL2(@Param("id") long id);

    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

Mapper XML, registered in the MyBatis configuration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductMapper">
    <cache/>

    <resultMap id="productResult" type="example.product.Product">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findById" resultMap="productResult">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>

    <select id="findByIdWithoutL2"
            resultMap="productResult"
            useCache="false">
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

The following Java snippets assume `sqlSessionFactory` has been properly created with the datasource and mapper above. When testing, use `localCacheScope=SESSION`, enable the second-level cache, ensure no other process modifies the data, and start the second-level cache test with an empty cache. You can recreate a separate `SqlSessionFactory` for each test so runs do not affect one another.

### 7.2. Observing the Local Cache

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findByIdWithoutL2(10L);  // 1st SELECT.
    Product second = mapper.findByIdWithoutL2(10L); // Uses local cache.

    System.out.println(first == second); // true in this setup.

    session.clearCache();

    Product third = mapper.findByIdWithoutL2(10L);  // 2nd SELECT.
    System.out.println(first == third); // false with this bean mapping.
}
```

The expected observation is two `SELECT` executions, even though the mapper was called three times. Because the statement does not use the second-level cache, the reduction in SQL executions here comes from the local cache.

### 7.3. Observing Second-Level Cache Across Two Sessions

```java
Product first;

try (SqlSession sessionA = sqlSessionFactory.openSession()) {
    ProductMapper mapperA = sessionA.getMapper(ProductMapper.class);
    first = mapperA.findById(10L); // SELECT if second-level cache is empty.
    sessionA.commit();            // Publishes pending cache entry.
}

try (SqlSession sessionB = sqlSessionFactory.openSession()) {
    ProductMapper mapperB = sessionB.getMapper(ProductMapper.class);
    Product second = mapperB.findById(10L); // Can hit second-level cache.

    System.out.println(first.getPrice().equals(second.getPrice()));
}
```

Session B cannot use A's ended local cache. If B does not issue SQL in this setup, the source of reuse is the second-level cache.

Do not use `first == second` to conclude whether the second-level cache is active. With the default `<cache/>`, serialization may return a copy with a different reference but identical data.

### 7.4. Observing Invalidation After a Write

Starting with the cache entry for `findById(10L)` published from the previous test:

```java
try (SqlSession writer = sqlSessionFactory.openSession()) {
    ProductMapper mapper = writer.getMapper(ProductMapper.class);

    mapper.updatePrice(10L, new BigDecimal("390000.00"));
    writer.commit();
}

try (SqlSession reader = sqlSessionFactory.openSession()) {
    ProductMapper mapper = reader.getMapper(ProductMapper.class);
    Product product = mapper.findById(10L);

    System.out.println(product.getPrice()); // 390000.00
}
```

Because the write and read statements belong to the same namespace, `updatePrice` has `flushCache=true` by default. After the write transaction completes, the old cache entry is invalidated; the query in the new reader session must reload the data if no other matching entry has been published.

If another session had already read the old data into its local cache before the writer committed, that session could continue reusing its local result. Clearing the second-level cache is not a broadcast mechanism to clear the local cache of all open sessions. When multiple concurrent transactions exist, both operation order and database isolation level must be evaluated.

## 8. When Integrating with Spring Boot

With MyBatis-Spring, mappers are typically invoked through `SqlSessionTemplate`. The actual session is managed according to Spring transactions and integration configuration, so local cache scope cannot be inferred from the mapper bean's lifetime.

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional(readOnly = true)
    public BigDecimal readPriceTwice(long id) {
        Product first = productMapper.findByIdWithoutL2(id);
        Product second = productMapper.findByIdWithoutL2(id);
        return second.getPrice();
    }
}
```

Within a properly configured Spring transaction that MyBatis participates in, the two calls typically share the same session and can reuse the local cache. If the mapper is called outside a transaction, individual calls generally do not share a single session to reuse the first-level cache.

Example configuration via the starter:

```yaml
mybatis:
  configuration:
    cache-enabled: true
    local-cache-scope: SESSION
```

This configuration does not replace `<cache/>` or the corresponding cache declaration on the mapper. Likewise, `@Transactional(readOnly=true)` expresses a transaction attribute; it does not enable the second-level cache or guarantee that all result objects are immutable.

In Spring-managed code, do not manually call `commit()`, `rollback()`, or `close()` on `SqlSessionTemplate`. Those operations are the responsibility of the transaction manager and integration infrastructure.

## 9. Testing Properly

Observe the actual number of JDBC executions instead of merely measuring timing or counting mapper calls. You can use SQL logging during development or a counter wrapping the datasource in integration tests.

A useful test matrix:

| Scenario | Setup | Expectation to Verify |
|---|---|---|
| Calling the same query twice in one session | `SESSION`, `useCache=false` | One SQL execution when no cache clear happens in between |
| Calling again after `clearCache()` | `SESSION`, `useCache=false` | An additional SQL execution occurs |
| Two independent calls in the same session | `STATEMENT`, `useCache=false` | Two SQL executions |
| Two sessions reading the same key, A published cache | `<cache/>` present, `useCache=true` | B needs no SQL if the cache entry is still valid |
| Two sessions without namespace cache declared | Remaining default settings | Each session must query on its own |
| Write statement in same namespace then commit | `flushCache=true` | A new reader session does not use the old cache entry |
| Write statement rolled back | Explicitly controlled transaction | Uncommitted data is not published into cache |
| Write through another namespace not sharing cache | Affects the same cached data | Stale result can be reproduced |
| Write SQL run outside MyBatis | Cache not expired or cleared | No automatic invalidation |

For meaningful results, isolate the data, cache, and transactions of each test. In particular, second-level cache tests need two genuinely different sessions and must complete the cache-publishing step of the first session. A Spring test that always rolls back the entire transaction at the end may never cross the commit boundary you need to observe.

Do not conclude that rollback “does not work” solely from the SQL execution count. Check both the data state in the database and the data re-read through a new session.

## 10. Choosing a Strategy Based on Data Characteristics

The local cache is well suited to avoiding repeated queries within a short unit of work. Keeping a session open too long both increases memory usage and extends the window during which stale data may be read. `SqlSession` is also not an object meant to be shared arbitrarily across threads.

The second-level cache can be useful for data that is read frequently, updated infrequently, and has well-controlled write paths. Before enabling it, answer:

1. Which mappers read and write the same dataset?
2. Do background jobs, other applications, or operators modify the database directly?
3. How many instances does the application run, and is the cache synchronized across instances?
4. How many objects do results contain, how much memory do they consume, and what is the serialization cost?
5. If stale data appears, can the business tolerate it?

For frequently changing data, queries spanning many tables, or multiple independent write sources, you may choose not to enable the second-level cache for that mapper. An application-level cache is also an option when clearer business keys and invalidation policies are needed, though consistency must still be designed accordingly.

MyBatis caching does not replace indexes, efficient SQL, row limits, or execution plan analysis. A slow query still needs optimization because every cache miss must execute that query.

## 11. Misconceptions to Avoid

| Claim | Accurate Understanding |
|---|---|
| “MyBatis enables second-level cache for all mappers by default.” | `cacheEnabled=true` enables the infrastructure; each namespace still needs a cache declaration. |
| “`useCache=false` guarantees SQL will run.” | This attribute skips the second-level cache; the local cache can still return results. |
| “`clearCache()` clears all cached data.” | It clears the local cache of the session on which it is called. |
| “Using the same table invalidates all related mappers together.” | MyBatis does not infer table dependencies; the cache boundary is the namespace/referenced cache. |
| “Two different sessions will definitely query twice.” | The later session may hit the second-level cache. |
| “Same values but different references means a cache miss.” | The default second-level cache may return a copy via serialization. |
| “Setting `STATEMENT` disables all caching.” | This setting limits the local cache; the second-level cache can still operate. |
| “Having a cache gives transactions strong consistency automatically.” | Cache does not create business locks or isolation levels; database transactions and all write sources must be considered. |

When diagnosing an unexpected read result, identify the statement, namespace, actual session, and transaction boundaries first. Only then inspect cache keys, `useCache`, `flushCache`, and data update paths. This approach helps separate mapping bugs, transaction management issues, and cache behavior without blindly disabling every mechanism.