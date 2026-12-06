# Roles of useCache and flushCache on Statements

`useCache` and `flushCache` are two attributes that control different aspects of caching in MyBatis. `useCache` determines whether a query participates in the second-level cache. `flushCache` requests invalidating caches related to the statement; for regular top-level queries, it also causes the session's local cache to be cleared before processing the query.

These two attributes do not form an opposing pair. Setting `useCache="false"` does not mean clearing the cache, and setting `flushCache="true"` does not mean disabling caching for the newly read result. Neither attribute automatically commits a transaction.

This lesson presents how to use them on mapped statements in XML and annotations, how they coordinate with both cache layers, and the limitations to understand to avoid reading stale data.

## 1. Reviewing the Two Cache Layers to Distinguish

| Cache Layer | Typical Scope | Usage Conditions |
|---|---|---|
| Local cache, commonly called first-level | A single `SqlSession` | Built into the executor; retention duration depends on `localCacheScope` |
| Second-level cache | Sessions sharing a mapper namespace's cache configuration within a factory | Appropriate cache setting must be enabled and the namespace must declare or reference a cache |

For a regular SELECT returning results through MyBatis, the read path can be pictured as follows:

```mermaid
flowchart TD
    A[Invoke SELECT mapped statement] --> B{flushCache requested?}
    B -->|Yes| C[Mark related second-level cache for flush if present]
    B -->|No| D{Statement allowed to use second-level cache?}
    C --> D
    D -->|Yes and cache has valid result| E[Return result from second-level cache]
    D -->|No or cache miss| F[Proceed to session executor]
    F --> G[Handle local cache clear request at top-level query boundary]
    G --> H{Local cache has result?}
    H -->|Yes| I[Return local result]
    H -->|No| J[Query database]
    J --> K[Store local result per configured scope]
    K --> L[Record result for second-level cache if allowed]
```

The diagram illustrates the main roles, not every branch such as queries using `ResultHandler`, cursors, or custom plugins. The key takeaway is that **bypassing the second-level cache can still hit the local cache underneath**.

The examples assume regular SELECT statements without interceptors altering SQL or cache behavior.

## 2. `useCache`: Allowing a Query to Participate in Second-Level Cache

Example:

```xml
<select id="findById"
        resultType="com.example.domain.Product"
        useCache="true">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

When the namespace has an active second-level cache, `useCache="true"` allows an eligible query to:

- Look up results in the second-level cache.
- Record read results to be placed into the second-level cache per the session/transaction lifecycle.

This attribute does not create a cache for the namespace by itself. If the mapper does not yet have `<cache/>` or `<cache-ref/>`, writing `useCache="true"` alone does not bring a second-level cache into existence.

Minimal illustrative configuration:

```xml
<mapper namespace="com.example.persistence.ProductMapper">
    <cache/>

    <select id="findById"
            resultType="com.example.domain.Product"
            useCache="true">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

With the default cache using serialization-based copying, result objects must satisfy the appropriate serialization requirements. Object details and cache implementation must be verified when actually enabling the second-level cache.

### 2.1. `useCache="false"` Does Not Delete Existing Results

```xml
<select id="findLiveById"
        resultType="com.example.domain.Product"
        useCache="false">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

This statement does not use the second-level cache for itself. It does not request clearing second-level cache entries of other statements or previously held old results.

At the same time, it can still use the local cache if the same statement and same parameters are called again in a session with `localCacheScope=SESSION`.

```java
Product first = mapper.findLiveById(10L);
Product second = mapper.findLiveById(10L);
// useCache=false does not guarantee the second call executes SELECT against the DB.
```

Therefore, `useCache=false` fits the goal “do not participate in the second-level cache,” not the goal “every call reads from the database.”

### 2.2. `useCache` Does Not Turn DML into a Result-Cached Operation

`insert`, `update`, and `delete` go through the write execution path, not the SELECT result cache mechanism. Setting `useCache="true"` on a write statement does not turn the updated row count into a cached entry to reuse and skip later writes.

For DML, the relevant attribute in this lesson is `flushCache`, since write operations typically need to invalidate stored read results.

## 3. `flushCache`: Requesting Cache Invalidation

Typical example:

```xml
<update id="updatePrice" flushCache="true">
    UPDATE product
    SET price = #{price}
    WHERE id = #{id}
</update>
```

For the second-level cache, MyBatis handles the cache-clear request attached to a mapped statement through the transactional cache management layer. Emptying the shared cache is coordinated when the session/transaction completes appropriately; do not treat it as all other sessions immediately changing the instant Java calls the mapper.

For the local cache, distinguish two cases:

- **DML:** the executor clears the local cache upon receiving a write operation, independent of whether `flushCache=true` is set.
- **Regular top-level SELECT:** `flushCache=true` causes the local cache to be cleared before processing the query.

### 3.1. Flush Scope Is Not Limited to a Single Record ID

Suppose the second-level cache holds:

```text
findById(10)
findById(20)
findOnSale()
countActiveProducts()
```

When an update requests flushing the cache bound to the namespace, MyBatis does not deduce that only `findById(10)` is affected. The entire related cache is invalidated per configuration.

This is a relatively broad invalidation mechanism that avoids analyzing dependencies between write SQL and individual read results. It is not an automatic tracker of relationships across all tables, statements, and namespaces in the application.

### 3.2. `flushCache` Is Not `flushStatements`

These two names serve two different tasks:

| Name | Meaning |
|---|---|
| `flushCache` on mapped statement | Requests cache invalidation |
| `SqlSession.flushStatements()` | Executes statements queued in the batch executor |

`flushCache=true` does not mean commit. `flushStatements()` also does not mean commit or a general local-cache-clearing command. In a BATCH executor, a query may trigger pending batches to be executed per executor behavior; that is not the dedicated meaning of the `flushCache` flag.

## 4. Default Values by Statement Type

| Statement Type | Default `useCache` Meaningful for Read Results | Default `flushCache` |
|---|---|---|
| `<select>` | `true` | `false` |
| `<insert>` | Does not cache results like SELECT | `true` |
| `<update>` | Does not cache results like SELECT | `true` |
| `<delete>` | Does not cache results like SELECT | `true` |

The defaults reflect common needs:

- Reading data can use caching and should not clear the cache after every read.
- Writing data generally renders previously stored read results untrustworthy.

The fact that SELECT defaults to `useCache=true` does not mean the application has second-level caching enabled. Beyond the statement flag, namespace cache configuration and matching usage conditions are still required.

With annotation configuration, the default `flushCache` policy is expressed by `DEFAULT`, letting MyBatis pick based on statement type. Do not mistake `DEFAULT` for always disabling flush.

## 5. Combination Matrix on SELECT

Consider a SELECT called at the top level, where the namespace has a second-level cache and `localCacheScope=SESSION`:

| `useCache` | `flushCache` | Main Behavior |
|---|---|---|
| `true` | `false` | Can use second-level cache; if reaching executor, can still use local cache |
| `false` | `false` | Skips second-level cache, yet can still use local cache |
| `true` | `true` | Invalidates related cache, clears local cache before query; new result can still be recorded for caching |
| `false` | `true` | Invalidates related cache, clears local cache before query, does not use second-level cache for this statement's result |

### 5.1. `true / false`: Reading Cacheable Data

```xml
<select id="findCategoryById"
        resultType="com.example.domain.Category"
        useCache="true"
        flushCache="false">
    SELECT id, name FROM category WHERE id = #{id}
</select>
```

This is the standard read configuration. It suits cases where the data and update paths satisfy the designed cache invalidation policy, such as rarely changing categories where category edits are bound to the proper cache.

### 5.2. `false / false`: Not Participating in Second-Level Cache

```xml
<select id="findCurrentStock"
        resultType="java.lang.Integer"
        useCache="false"
        flushCache="false">
    SELECT available_quantity FROM stock WHERE product_id = #{productId}
</select>
```

This setting does not automatically clear other statements' caches. If the same session reads stock multiple times, the local cache can still reuse the result. When you need to re-read on every call, address the local cache or choose an appropriate session lifecycle.

### 5.3. `true / true`: Flush Yet Still Allow Caching the New Result

```xml
<select id="reloadCategoryById"
        resultType="com.example.domain.Category"
        useCache="true"
        flushCache="true">
    SELECT id, name FROM category WHERE id = #{id}
</select>
```

Each top-level call requests invalidation before reading, yet the newly fetched result remains eligible to enter the second-level cache. There is no contradiction: the first flag controls cache usage, and the second flag controls cache clearing.

However, wiping the entire namespace cache on every call to one read query can drastically drop hit rates for other queries. This should be a deliberate policy, not a default setting on every API with “refresh” in its name.

### 5.4. `false / true`: Bypass Cache and Invalidate Related Caches

```xml
<select id="refreshCurrentStock"
        resultType="java.lang.Integer"
        useCache="false"
        flushCache="true">
    SELECT available_quantity FROM stock WHERE product_id = #{productId}
</select>
```

For top-level calls, the old local cache is cleared and the second-level cache is not used for this result. Yet the statement simultaneously requests invalidating related caches, which may be broader than just reading one product.

If you only want the current read to bypass the second-level cache without wiping other shared cache entries, you can combine `useCache=false` with `clearCache()` on the right session, or use local scope `STATEMENT` by design. These options still require considering database transaction isolation.

## 6. Complete Example: Reading and Updating a Product

Simple result object compatible with the default cache configuration:

```java
package com.example.domain;

public class Product implements java.io.Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String name;
    private java.math.BigDecimal price;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public java.math.BigDecimal getPrice() { return price; }
    public void setPrice(java.math.BigDecimal price) { this.price = price; }
}
```

Mapper interface:

```java
package com.example.persistence;

public interface ProductMapper {
    com.example.domain.Product findById(long id);

    com.example.domain.Product findWithoutSecondLevelCache(long id);

    int updatePrice(@org.apache.ibatis.annotations.Param("id") long id,
                    @org.apache.ibatis.annotations.Param("price")
                    java.math.BigDecimal price);
}
```

XML:

```xml
<mapper namespace="com.example.persistence.ProductMapper">
    <cache/>

    <select id="findById"
            resultType="com.example.domain.Product"
            useCache="true"
            flushCache="false">
        SELECT id, name, price FROM product WHERE id = #{id}
    </select>

    <select id="findWithoutSecondLevelCache"
            resultType="com.example.domain.Product"
            useCache="false"
            flushCache="false">
        SELECT id, name, price FROM product WHERE id = #{id}
    </select>

    <update id="updatePrice" flushCache="true">
        UPDATE product SET price = #{price} WHERE id = #{id}
    </update>
</mapper>
```

Using a manual session to show explicit boundaries:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(10L);
    Product second = mapper.findById(10L);

    mapper.updatePrice(10L, new java.math.BigDecimal("180000"));
    // DML clears local cache and requests namespace cache invalidation.

    Product afterUpdate = mapper.findById(10L);
    // Reads within the same transaction, not reusing pre-DML local cache.

    session.commit();
    // Completes data write and applies managed cache changes.
}
```

Second-level cache entries are also tied to statement, SQL, and parameters, not just table or ID. Thus, `findById(10L)` and `findWithoutSecondLevelCache(10L)` are two different statements, even though their SQL is identical.

## 7. Second-Level Cache and Transactions: A Flush Request Is Not Immediate Global Effect

MyBatis has a transactional cache management layer to avoid naively publishing cache changes independently of commit/rollback outcomes.

An illustrative scenario:

```text
Session A:
  SELECT -> read DB, record result for cache
  COMMIT -> publish eligible cache result

Session B:
  UPDATE flushCache=true
  COMMIT -> apply related cache invalidation
```

If session B rolls back instead of committing, that transaction's cache-flush request is not treated like a committed update. Do not describe `flushCache=true` as “the instant the mapper is called, every session immediately loses its cached data.”

Within the session that requested the clear itself, MyBatis can prevent reusing old second-level cache contents via the transactional cache mechanism. At the same time, the DML path has already cleared the session's local cache. Both mechanisms work together so the session does not simply retrieve pre-write local results.

Points to keep separate:

- Other sessions' local caches are not cleared merely because the second-level cache is invalidated.
- An active transaction may see data according to the database's snapshot.
- Concurrency between transactions and caching does not automatically guarantee linearizability for all reads and writes.
- Writers outside MyBatis do not automatically notify the default MyBatis cache.

In Spring applications, let the transaction manager and MyBatis-Spring coordinate session and transaction lifecycles. Do not call `commit()` on `SqlSessionTemplate` to force cache synchronization; the template does not let application code control that operation directly.

## 8. Why Shouldn't You Arbitrarily Set `flushCache=false` on UPDATE?

Suppose a namespace both reads and writes the `product` table and has a second-level cache:

```xml
<update id="updatePrice" flushCache="false">
    UPDATE product SET price = #{price} WHERE id = #{id}
</update>
```

Possible sequence of events:

1. Session A reads the old price and finishes in a way that publishes the result to the second-level cache.
2. Session B updates to the new price, yet does not request clearing the second-level cache.
3. Session B commits the new data.
4. Session C runs a cache-enabled SELECT and receives the old price.

The misleading part is that session B itself might read back the new price after the update. B's local cache was cleared by the DML path, so what happens inside the updating session does not prove the application's second-level cache remains consistent.

`flushCache=false` does not preserve the DML's local cache; it primarily risks dropping the second-level cache invalidation request. You need a clear reason and another consistent policy if changing the default.

A write statement that affects no cached result might be a special case to review separately. Yet MyBatis does not verify that conclusion automatically; responsibility rests on the application's SQL and cache design.

## 9. Invalidation Follows Namespace or Shared Cache, Not Tables Automatically

A common structure:

```text
ProductReadMapper  -> SELECT product, has <cache/>
ProductWriteMapper -> UPDATE product
```

If the two mappers have independent caches or the write mapper does not reference the read mapper's cache, the default `flushCache=true` on writes does not make MyBatis find every namespace reading the `product` table.

Solutions can be placing related operations in the same namespace, or deliberately having them share a cache using `cache-ref`:

```xml
<!-- ProductReadMapper.xml -->
<mapper namespace="com.example.persistence.ProductReadMapper">
    <cache/>

    <select id="findById" resultType="com.example.domain.Product">
        SELECT id, name, price FROM product WHERE id = #{id}
    </select>
</mapper>
```

```xml
<!-- ProductWriteMapper.xml -->
<mapper namespace="com.example.persistence.ProductWriteMapper">
    <cache-ref namespace="com.example.persistence.ProductReadMapper"/>

    <update id="updatePrice" flushCache="true">
        UPDATE product SET price = #{price} WHERE id = #{id}
    </update>
</mapper>
```

Both namespaces now reference the same cache. The write mapper's DML can invalidate the shared cache under transaction semantics.

However, if a JOIN query in a third namespace also depends on `product`, it does not automatically become a member of this policy. Map dependencies between write paths and cached result groups before enabling caching broadly.

Sharing a cache widens the flush scope. Weigh correctness first, then evaluate impacts on cache hits and performance.

## 10. Configuring via Annotations

Example mapper using annotations and a cache namespace:

```java
@org.apache.ibatis.annotations.CacheNamespace
public interface CategoryMapper {

    @org.apache.ibatis.annotations.Select("""
        SELECT id, name FROM category WHERE id = #{id}
        """)
    @org.apache.ibatis.annotations.Options(
        useCache = true,
        flushCache = org.apache.ibatis.annotations.Options.FlushCachePolicy.FALSE
    )
    Category findById(long id);

    @org.apache.ibatis.annotations.Select("""
        SELECT id, name FROM category WHERE id = #{id}
        """)
    @org.apache.ibatis.annotations.Options(
        useCache = false,
        flushCache = org.apache.ibatis.annotations.Options.FlushCachePolicy.TRUE
    )
    Category refreshById(long id);

    @org.apache.ibatis.annotations.Update("""
        UPDATE category SET name = #{name} WHERE id = #{id}
        """)
    @org.apache.ibatis.annotations.Options(
        flushCache = org.apache.ibatis.annotations.Options.FlushCachePolicy.TRUE
    )
    int rename(@org.apache.ibatis.annotations.Param("id") long id,
               @org.apache.ibatis.annotations.Param("name") String name);
}
```

`Category` must map the returned columns and meet the requirements of the chosen cache.

`Options.FlushCachePolicy` has three meanings:

| Value | Meaning |
|---|---|
| `DEFAULT` | Use default based on statement type |
| `TRUE` | Request cache flush |
| `FALSE` | Do not request cache flush via the statement attribute |

On DML, `FALSE` still does not prevent the local cache from being cleared on the executor update path. Keep this behavior in mind whether configuring via XML or annotations.

Do not redundantly configure a single statement in both XML and annotations in conflicting ways. Each mapped statement needs one clear source of definition so maintainers know which policy actually applies.

## 11. Commonly Confused Options

| Setting or API | What Does It Actually Control? |
|---|---|
| `useCache=false` | Opts eligible queries out of second-level cache participation |
| `flushCache=true` | Requests invalidating related caches; top-level SELECT also clears local cache before query |
| `localCacheScope=STATEMENT` | Does not retain local cache across independent statement executions |
| `cacheEnabled=false` | Disables second-level cache mechanism at configuration level, not local cache |
| `SqlSession.clearCache()` | Clears the current session's local cache |
| `<cache flushInterval="..."/>` | Controls timed flush cycle per the corresponding second-level cache mechanism |
| Commit or rollback | Handles transaction boundaries while also impacting cache lifecycle |

For example, to prevent a query from using the second-level cache and from reusing local cache from an earlier call, you can use `useCache=false` together with `localCacheScope=STATEMENT`. This differs from `flushCache=true`: it does not request clearing the entire namespace's second-level cache after every call.

Choose settings based on the scope you want to affect rather than picking names that sound like “refresh.”

## 12. Do Not Substitute These Two Flags for Transaction Correctness

A query that bypassed caching can still read stale data under transaction isolation. For instance, a transaction using a stable snapshot can keep seeing the data version from before another transaction committed, even though SQL was re-sent to the database.

Conversely, reading from the database at the right instant still does not prevent race conditions:

```text
Transaction A reads stock = 1
Transaction B reads stock = 1
A and B both decide to sell one item
```

`useCache=false` or `flushCache=true` does not solve this scenario on its own. Correctness requires conditional update SQL, checking affected row counts, optimistic locking, or appropriate locking mechanisms.

For write SQL returning data such as `UPDATE ... RETURNING`, if declared under `<select>`, configure it according to its actual write effect. In supported versions, `affectData=true` serves transaction state management, while `flushCache=true` and `useCache=false` may be needed per cache policy. Do not assume MyBatis always infers write effects merely by reading the SQL string.

## 13. Testing Each Role Clearly

A good test must observe executed SQL, session/transaction boundaries, and return values. Do not look solely at mapper call counts in mock tests.

### 13.1. Verify `useCache=false` Still Has Local Cache

- Use a session with local scope `SESSION`.
- Call the same SELECT with `useCache=false` twice using the same parameters.
- Observe JDBC: the second call may send no SELECT.
- Call `session.clearCache()` and read again to confirm the difference.

### 13.2. Verify Second-Level Cache Across Two Sessions

- Enable caching on the right namespace.
- Session A calls the cache-enabled SELECT and commits explicitly.
- Close A, open session B, call the same statement and parameters.
- Observe SQL to determine whether B uses the second-level cache.

If you only call twice in the same session, the result can come from the local cache; that does not prove the second-level cache works.

### 13.3. Verify Invalidation After a Write

- Populate the second-level cache via an appropriately completed read.
- Open a new session, execute a default or `flushCache=true` update, then commit.
- Open another session to read again.
- Verify the fresh data and actual SQL.

You can add a `flushCache=false` update case to reproduce the stale-data risk, but isolate test data so inconsistent cache state is not left behind for other tests.

### 13.4. Verify Rollback Is Not Confused with Commit

Execute an update then roll back, then read from a new session. Check both database contents and cache behavior per configuration. Do not assume a mapper call immediately publishes every shared cache change.

With Spring, a test annotated with `@Transactional` may defer actual commit until the test ends and typically rolls back. When testing the second-level cache lifecycle, actively control those boundaries or invoke services from a test without an enclosing transaction.

## 14. Practical Policy for a MyBatis Application

An easy-to-control starting point is keeping statement defaults and enabling second-level caching only for datasets with clear update paths and invalidation boundaries.

When changes are needed, answer specific questions:

1. Is this result allowed to be reused across multiple sessions?
2. Is this read allowed to reuse results within the same session?
3. Which write statements can render that result stale?
4. Are they bound to the right shared cache?
5. At which transaction boundaries is the cache published or invalidated?
6. If writes happen outside MyBatis, what mechanism maintains consistency?

`useCache` primarily answers whether the query participates in the second-level cache. `flushCache` expresses a request to invalidate related caches, with local effects evaluated by statement type. Understanding both roles helps pick just enough configuration and predict read-after-write behavior in Java applications.