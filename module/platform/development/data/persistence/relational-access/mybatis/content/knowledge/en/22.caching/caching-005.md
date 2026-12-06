# Operations That Modify or Clear the Session Cache

The session cache in MyBatis is the **local cache**, commonly called the first-level cache. It belongs to a `SqlSession`, enables reusing query results during that session's lifetime, and participates in handling certain object-mapping scenarios with nested relationships.

When working with MyBatis, distinguish two questions: which operations change data in the database, and which operations cause MyBatis to stop reusing results held in the session. These two things do not always happen together. A JDBC statement run outside MyBatis can change data without clearing the local cache; conversely, `clearCache()` clears the local cache without executing any write SQL.

This lesson explains the operations that populate, modify, or clear the session cache, along with how they apply in plain Java applications and Spring-integrated applications.

## 1. What Does the Session Cache Hold?

Consider a simple mapper:

```java
public interface ProductMapper {
    Product findById(long id);
    int updatePrice(@org.apache.ibatis.annotations.Param("id") long id,
                    @org.apache.ibatis.annotations.Param("price")
                    java.math.BigDecimal price);
}
```

```xml
<mapper namespace="com.example.persistence.ProductMapper">
    <resultMap id="productMap" type="com.example.domain.Product">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findById" resultMap="productMap">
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

If the local cache has `SESSION` scope, two calls to `findById(10L)` through the same session may execute SQL only once:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(10L);  // Reads DB, stores result locally.
    Product second = mapper.findById(10L); // Can fetch from local cache.
}
```

To focus on the local cache, the examples assume second-level caching is not enabled for the mapper and no interceptor alters query behavior.

MyBatis does not use only the `id` parameter as the key. The local cache key is built from information such as the mapped statement, actual SQL after dynamic SQL evaluation, parameter values, `RowBounds` pagination limits, and the environment identifier when present. Therefore:

- Same statement and same query conditions can reuse a result.
- Changing parameters usually creates another cache entry rather than clearing the old entry.
- Two different statements can have different keys even if the SQL looks identical.
- Two different `SqlSession` instances have separate local caches, even when reading the same record.

The local cache does not track individual rows like an object-to-database synchronizer. It stores results by query key. When invalidation is needed due to a write operation, MyBatis typically clears the entire local cache of the session rather than deducing exactly which queries are affected.

## 2. Map of Key Operations

| Operation | Impact on Session Local Cache |
|---|---|
| SELECT without a matching cache entry | Executes the query and can put the result into the local cache |
| SELECT with a matching key | Can retrieve the held result, if not cleared |
| Changing query parameters | Usually creates a different key; old entries can still remain |
| Mutating properties of a queried object | Can alter the object referenced by the local cache |
| `insert`, `update`, `delete` via the session's executor | Clears the local cache before executing the write operation |
| `SqlSession.clearCache()` | Clears the local cache; does not commit or roll back |
| SELECT with `flushCache="true"` on a top-level query call | Clears the local cache before processing the query |
| `commit()` or `rollback()` via `SqlSession` | Clears the local cache when the executor handles this boundary |
| `close()` | Ends the session and eliminates reuse of its cache |
| `localCacheScope=STATEMENT` | Limits the cache to a single top-level statement execution |
| `flushStatements()` | Executes pending batch statements; not a general local cache clear command |
| `useCache="false"` or `cacheEnabled=false` | Not a way to disable the local cache; these options primarily control the second-level cache |

The table describes standard MyBatis behavior. When using plugins or custom cache implementations, also check the contract of those components.

## 3. SELECT Adds to Cache Without Removing Prior Results

With `SESSION` scope, a sequence of queries can cause the local cache to grow:

```java
Product p10 = mapper.findById(10L); // Caches id = 10.
Product p20 = mapper.findById(20L); // Adds cache for id = 20.
Product again = mapper.findById(10L); // Can reuse the first result.
```

Querying `id = 20` does not automatically remove the result for `id = 10`. This is important to remember when processing many records in a long session: changing parameters does not empty the local cache.

The local cache also has no TTL or entry-count limit configuration like a standalone caching system. If a session runs very many distinct queries and stays open long, retained results can increase memory usage. You can mitigate this by shortening session lifetime, clearing the cache at suitable milestones, or using `localCacheScope=STATEMENT` when that behavior meets application needs.

If a query actually finds no record, the empty query result can also be reused. Thus, after a read that finds no data, another actor inserting the record into the database does not guarantee the current session will automatically see it on an identical subsequent call.

## 4. Modifying Returned Objects Can Alter Data Observed from Cache

The local cache does not create an independent copy for each returned result by default. With mutable object models, queries can reference the same object held in the session.

```java
Product first = mapper.findById(10L);
first.setName("Name modified only in memory");

Product second = mapper.findById(10L);
System.out.println(second.getName());
// May print: Name modified only in memory.
```

If the second call uses the local cache result, the Java mutation on `first` can appear on `second` even though `UPDATE` was never called. This does not mean MyBatis automatically wrote the data to the database.

MyBatis has no automatic dirty-checking mechanism like an ORM persistence context. Modifying object properties and executing SQL updates are two separate operations.

Confusion can be reduced by:

- Using immutable DTOs for read data where appropriate.
- Creating a copy before transforming data for display or temporary calculations.
- Calling an update statement explicitly when changes need to be persisted.
- Not relying on reference identity across reads as a business contract.

If you mutate an object and then call `clearCache()`, the Java reference held in `first` still exists and still carries the modified value. Clearing the cache only removes the reference managed by the cache; it does not revert objects already returned to application code.

## 5. INSERT, UPDATE, and DELETE Clear the Local Cache

MyBatis write calls ultimately pass through the `Executor.update(...)` path, whether expressed in the mapper as `insert`, `update`, or `delete`. The executor clears the local cache before executing the write operation.

```java
Product before = mapper.findById(10L);

mapper.updatePrice(10L, new java.math.BigDecimal("125000"));
// The session's local cache has been cleared.

Product after = mapper.findById(10L);
// Does not reuse the local cache entry created by the first findById.
```

There are three important consequences.

### 5.1. Clears More Than Just the Updated Record

If the session has queried product 10, product 20, and a list of active products, a single `updatePrice(10L, ...)` call can clear all of those local cache results.

MyBatis does not need to analyze which table or cache entry the write statement affects. Clearing everything avoids reusing various query results that may no longer be valid.

### 5.2. DML Affecting Zero Rows Still Clears the Local Cache

The following call may return `0` because no matching product exists:

```java
int changed = mapper.updatePrice(-999L, java.math.BigDecimal.ZERO);
```

The local cache is still cleared because clearing occurs before the executor knows the affected row count. It does not depend on `changed > 0`.

For the same reason, if a DML operation fails after entering the update execution path, you should not expect the previous local cache to remain intact.

### 5.3. `flushCache="false"` on DML Does Not Preserve the Local Cache

This is an easily misunderstood distinction:

```xml
<update id="updatePrice" flushCache="false">
    UPDATE product SET price = #{price} WHERE id = #{id}
</update>
```

That attribute does not prevent the `Executor.update(...)` path from clearing the local cache. Clearing the local cache on DML is separate executor behavior.

`flushCache` also pertains to the second-level cache, yet you cannot use `flushCache="false"` on an update to turn the local cache into an area that stays intact across write operations.

## 6. `clearCache()` Clears Only the Current Session's Cache

When the application knows data may have changed outside the current session's write path, it can proactively clear the local cache:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(10L);

    // An operation outside the session may have changed the data.
    session.clearCache();

    Product refreshed = mapper.findById(10L);
}
```

`clearCache()`:

- Clears the local cache entries of the current session.
- Does not execute `COMMIT` or `ROLLBACK`.
- Does not open a new connection or transaction.
- Does not automatically clear the local cache of any other session.
- Is not an API to clear the mapper's second-level cache.

After `clearCache()`, the next query will not use the old local cache entry, yet if the second-level cache is enabled, MyBatis can still retrieve the result from that cache layer. To diagnose a true database read, you must control both layers—for example, using a statement with `useCache="false"` combined with clearing the local cache or using an appropriate session.

`clearCache()` is typically useful at an intentional processing boundary. Calling it after every statement “just to be safe” reduces result reuse and can mask session or transaction design issues.

## 7. SELECT with `flushCache="true"`

A regular SELECT does not clear the cache before reading. You can instruct MyBatis to clear the cache when the statement is called:

```xml
<select id="findFreshById"
        resultMap="productMap"
        flushCache="true"
        useCache="false">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

In a normal top-level query call:

1. MyBatis sees the `flushCache` request and clears the local cache.
2. The statement cannot reuse the just-cleared local cache entry.
3. `useCache="false"` skips the second-level cache for this statement.
4. The result can still be placed into the local cache during query execution.

If you continue calling `findFreshById` at the top level, it clears the local cache again before that read. Thus, the effect does not come from `useCache="false"` disabling the first-level cache; it comes from requesting a cache flush before the query.

With annotation-based mappers, this can be expressed similarly:

```java
@org.apache.ibatis.annotations.Select("""
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
    """)
@org.apache.ibatis.annotations.Options(
    flushCache = org.apache.ibatis.annotations.Options.FlushCachePolicy.TRUE,
    useCache = false
)
Product findFreshById(long id);
```

Configure appropriate mapping if column names and properties do not match; the annotation example above assumes `id`, `name`, and `price` already align.

At the executor level, clearing the local cache due to a SELECT's `flushCache` flag is evaluated at the top-level query boundary. Do not view this attribute as an arbitrary command to clear cache between every nested mapping step. The local cache also serves deferred loading and object-relationship resolution within the same execution.

Furthermore, `flushCache` already carries meaning for the second-level cache if the mapper enables that layer. Use it only when the corresponding invalidation scope is acceptable.

## 8. Commit, Rollback, and Closing the Session

### 8.1. Commit Clears the Local Cache

In manual session management:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    mapper.findById(10L);
    mapper.updatePrice(10L, new java.math.BigDecimal("150000"));

    session.commit();
    // The local cache does not retain results from before this commit boundary.

    mapper.findById(10L);
}
```

The earlier DML already cleared the local cache once. Commit continues to act as a boundary where the executor clears the cache and flushes pending statements as needed.

There is no need to use `commit()` merely to refresh the cache. Commit has transactional meaning: it can make pending changes durable. If the goal is only to discard stale query results, use the cache-specific API.

### 8.2. Rollback Also Clears the Local Cache

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    mapper.findById(10L);
    mapper.updatePrice(10L, new java.math.BigDecimal("999999"));

    session.rollback();
    // Written data is rolled back; the local cache is also cleared.

    Product afterRollback = mapper.findById(10L);
}
```

However, rollback does not restore properties of Java objects that the application already modified and holds. It affects the database transaction and the cache managed by the session, not all objects in application memory.

Whether a physical commit/rollback is sent to the connection also depends on session state, auto-commit mode, and transaction management. Do not infer that every `commit()` or `rollback()` call always produces an exact corresponding JDBC command merely from seeing the local cache cleared.

### 8.3. Closing the Session Ends the Cache Lifecycle

After `session.close()`, the application must not continue using the session or mappers obtained from that session. A closed session's local cache does not become a shared cache for the next session.

Using `try-with-resources` for sessions opened directly by the application helps avoid leaking connections and memory. In Spring integration, session lifecycle is managed by MyBatis-Spring; do not manually close sessions managed by the template.

## 9. `localCacheScope=STATEMENT` Changes Cache Retention

The typical default is `SESSION`. You can restrict the scope:

```xml
<configuration>
    <settings>
        <setting name="localCacheScope" value="STATEMENT"/>
    </settings>
</configuration>
```

With MyBatis Spring Boot Starter, the corresponding setting is typically declared in the MyBatis configuration section:

```yaml
mybatis:
  configuration:
    local-cache-scope: STATEMENT
```

Choose one consistent configuration method across the application; avoid putting conflicting values across Java configuration, Spring Boot properties, and the MyBatis config file.

`STATEMENT` does not mean completely removing the local cache mechanism. MyBatis can still use it within a single execution, including related mapping needs. Once the top-level query finishes, the local cache is cleared instead of being kept for reuse by a subsequent independent call.

| Scenario | `SESSION` | `STATEMENT` |
|---|---|---|
| Calling the same query twice independently in one session | Can reuse local result | Typically must read again through lower layers |
| Supporting mapping within the same execution | Yes | Yes |
| Retaining many different results in a long session | Can accumulate | Reduces retaining results across calls |
| Guaranteeing visibility of another transaction's latest commit | No | Also no; still depends on second-level cache and isolation |

Changing local cache scope should stem from data-lifetime and memory requirements. It does not replace choosing transaction isolation or designing a second-level cache policy.

## 10. Operations That Do Not Automatically Refresh Local Cache

### 10.1. `useCache="false"`

```xml
<select id="findById" resultMap="productMap" useCache="false">
    SELECT id, name, price FROM product WHERE id = #{id}
</select>
```

This flag controls whether the statement uses the second-level cache. It does not tell the executor to skip the local cache. Within the same session under `SESSION` scope, repeated calls to the statement can still use local results.

### 10.2. `cacheEnabled=false`

The following global setting is not a switch to disable the first-level cache:

```xml
<setting name="cacheEnabled" value="false"/>
```

The application still needs to account for the local cache even if `<cache/>` has never been declared in any mapper.

### 10.3. TTL and `flushInterval` on `<cache>`

Attributes like `flushInterval` belong to second-level cache configuration. Do not use them to explain when a `SqlSession`'s local cache expires.

### 10.4. Writing via Direct JDBC or Another Session

```text
Session A: SELECT product 10 -> retains local result
Session B: UPDATE product 10 -> COMMIT
Session A: SELECT product 10 -> can still use stale local result
```

Session B is unaware of A's local cache. Likewise, if the application uses direct JDBC, `JdbcTemplate`, another framework, or an external process to write, the current MyBatis session is not automatically notified to clear its local cache.

Even when direct JDBC uses the same transaction connection, the MyBatis executor does not automatically infer that application code just executed DML. If you need to re-read through MyBatis, proactively manage the local cache and related data-visibility conditions.

### 10.5. `flushStatements()`

In the BATCH executor, `flushStatements()` sends queued DML statements down to JDBC. DML that passed through the update path usually cleared the local cache when it was accepted. Thus, you might observe an empty cache around a flush without attributing the cause to the flush API.

`flushStatements()` is neither a general local-cache-clear API nor a commit. When you need to clear cache, call `clearCache()`; when you need to execute a batch, call `flushStatements()`; when you need to finish a transaction, use the appropriate transaction mechanism.

## 11. Clearing Cache Does Not Guarantee System-Wide Latest Data

Suppose session A is inside a transaction using a stable read snapshot. Session B updates a product and commits. Session A calls `clearCache()` and queries again.

There are two layers to distinguish:

1. **MyBatis layer:** the old local cache entry has been removed, so it is no longer the source of the result for that read.
2. **Database layer:** transaction A can still see the old snapshot according to its isolation level and the DBMS mechanism.

Therefore, an unchanged result after `clearCache()` does not prove that the cache-clearing command failed. Check whether SQL was actually sent, whether the second-level cache was involved, and check the isolation level and transaction start time.

Do not use `clearCache()` as a concurrency-control mechanism. If business requirements need to prevent lost updates, use appropriate solutions such as optimistic locking, conditional update statements, or database locks.

## 12. Cache Lifecycle with Spring Integration

Within a Spring transaction, MyBatis-Spring typically holds a `SqlSession` bound to the `SqlSessionFactory` and the current transaction. Multiple mappers sharing the same factory can share this session.

```java
@org.springframework.transaction.annotation.Transactional
public void adjustPrice(long id, java.math.BigDecimal newPrice) {
    Product first = productMapper.findById(id);
    productMapper.updatePrice(id, newPrice);
    Product second = productMapper.findById(id);
}
```

The local cache is cleared when the update passes through the executor. The read method after the update will not reuse the local cache entry from the earlier read. This does not mean all external caches or all other sessions have been cleared.

If proactive clearing is needed, you can inject the appropriate `SqlSessionTemplate` and call:

```java
sqlSessionTemplate.clearCache();
```

Within the current transaction, the call must target the exact factory/session used by the mappers. With multiple templates, factories, or `DataSource` beans, distinguish the beans clearly. Calling `clearCache()` on an unrelated template does not remove the target mapper's cache.

Outside a Spring transaction, each operation through the template typically has its own short-lived session. Therefore, two consecutive mapper calls at the service layer do not inherently share a local cache the way two calls in a manually opened `SqlSession` do.

Do not call `commit()`, `rollback()`, or `close()` on `SqlSessionTemplate` to control caching. These operations are managed by Spring, and the template forbids application code from invoking them directly. Define proper transaction boundaries, then use `clearCache()` if you only want to discard local results.

A transaction also does not automatically propagate to `@Async`, `CompletableFuture`, or manually spawned threads. The calling thread's session cache should not be treated as a shared cache for those tasks.

## 13. Some Special Situations

### 13.1. Write SQL Declared Under `<select>`

Some databases support SQL that writes and returns data, such as `UPDATE ... RETURNING`. If a mapped statement is declared as a SELECT, do not assume all update-path behaviors will apply automatically.

In MyBatis versions that support it, configure the data-returning write statement according to its real intent, including `affectData="true"` for proper transaction state management and `flushCache="true"` when cache invalidation is needed. `useCache="false"` helps avoid second-level caching for this result. SQL syntax and support depend on the database.

The main point is that the local cache reacts to MyBatis execution paths and metadata, not an SQL parser capable of detecting every side effect.

### 13.2. Stored Procedures with Write Side Effects

If a stored procedure modifies data yet is invoked along a query path, the application must declare and manage those effects explicitly. Do not rely on the procedure name or internal database logic expecting MyBatis to automatically clear the cache at the right moment.

### 13.3. Multiple Mappers in One Session

The local cache belongs to the session, not to individual namespaces. A DML statement executed through mapper A can cause local results of mapper B in the same session to be cleared. Conversely, the same namespace executed across two sessions does not share a local cache.

## 14. How to Test Behavior Without Confusing It with Isolation or Second-Level Cache

A test focused on the local cache should:

1. Use an explicit session and temporarily disable second-level caching for the test mapper.
2. Record actual JDBC SELECT executions via logs or an appropriate query counter.
3. Call the same statement with the same parameters twice to observe reuse.
4. Perform the exact single operation under test, such as `clearCache()` or an update.
5. Re-run the query and compare SQL execution counts along with data state.

Valuable scenarios:

| Scenario | What to Verify |
|---|---|
| Two identical SELECTs in `SESSION` | Second call may send no SQL |
| SELECT, `clearCache()`, SELECT | Later call does not use prior local cache entry |
| SELECT, update affecting 0 rows, SELECT | DML still causes local cache to be cleared |
| SELECT, DML with `flushCache="false"`, SELECT | Local cache is still cleared by the update path |
| Repeated SELECT with `useCache="false"` | Local cache can still be used |
| Two independent calls in `STATEMENT` | Local result is not retained across the two calls |
| Mutate property of a read object | Same mutation can be observed through local result |
| Another session writes data | Current session does not automatically invalidate its cache |

Do not rely solely on `assertSame()` to prove every query used the cache: mappers, plugins, or mapping behavior can affect returned objects. Observing SQL directly verifies whether a query executed.

When testing with Spring, know whether the test is wrapped in an auto-rolling-back transaction. This affects session lifetime, commit timing, and how other connections observe data.

## 15. Choosing an Operation Based on the Goal

| Goal | Appropriate Approach |
|---|---|
| Discard query results held in the current session | `SqlSession.clearCache()` or `SqlSessionTemplate.clearCache()` on the right session |
| Write data changes through MyBatis | Use DML mapper; session local cache is cleared along the update path |
| Read via a statement that always clears local cache before a top-level call | Consider `flushCache="true"`, and also control second-level cache |
| Avoid retaining local results across multiple query calls | Consider `localCacheScope=STATEMENT` or shorten the session |
| Execute queued DML in a batch executor | `flushStatements()`, while keeping proper transaction boundaries |
| Persist transactional changes durably | Commit using the active transaction management mechanism |
| Synchronize cache across multiple sessions or machines | Design another suitable mechanism; the local cache does not provide that feature |

Knowing clearly which operations clear the cache and which only alter data helps predict read outcomes accurately. With MyBatis's local cache, the three things to track are which session owns the cache, which boundary invalidated it, and whether the subsequent result came from the local cache, the second-level cache, or the database.