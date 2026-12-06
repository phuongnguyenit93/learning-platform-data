# Local Cache Lifecycle in SqlSession

The local cache, commonly called the **first-level cache** or **local cache**, is a cache bound to a MyBatis `SqlSession`. It stores query results so equivalent reads within the same session can reuse already fetched data, while also supporting relationship mappings that require nested queries.

The key point to grasp is: **this cache follows the session, not a Mapper method, and it is not a shared application-wide cache**. To predict whether a `SELECT` statement will actually execute, you need to know which session is being used, whether the query keys match, and when the cache was cleared.

## 1. What Does SqlSession Hold in Cache?

A `SqlSession` is the entry point for running mapped statements, obtaining Mappers, managing transactions when using MyBatis directly, and closing related resources. The executor behind the session maintains the local cache.

With the default `localCacheScope=SESSION` configuration, the result of a regular read query can remain in the local cache until a cache-clearing operation occurs or the session ends.

Mapper example:

```java
public interface ProductMapper {
    Product findById(long id);
}
```

```xml
<mapper namespace="example.ProductMapper">
    <select id="findById" resultType="example.Product">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

Assuming `Product` is a JavaBean with matching properties, `SqlSessionFactory` is initialized, and the namespace matches the Mapper interface's fully qualified name:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(42L);
    Product second = mapper.findById(42L);

    System.out.println(first == second);
}
```

If no cache-clearing operation occurs in between, the first query executes SQL and the second query can reuse the result from the local cache. For object results of regular queries, the two variables reference the same cached object.

This still holds even when the Mapper XML does not declare `<cache/>`. That tag serves the second-level cache; the local cache is a separate mechanism.

## 2. A Typical Lifecycle

Picture the session holding a memory area with pairs of query keys and results:

```text
Open SqlSession S1
    |
    +-- findById(42) --> cache miss --> run SELECT --> store result A
    |
    +-- findById(42) --> cache hit --> return A
    |
    +-- updatePrice(42, ...) --> clear local cache --> run UPDATE
    |
    +-- findById(42) --> cache miss --> run SELECT --> store result B
    |
    +-- commit / rollback / clearCache --> clear local cache
    |
Close SqlSession S1 --> end S1 cache lifecycle
```

The cache does not hold results for only one Mapper. Within the same session, Mappers share that session's Executor. An update executed through one Mapper can invalidate cached reads from another Mapper.

Two sessions opened from the same `SqlSessionFactory` still have independent local caches:

```text
SqlSessionFactory
    +-- SqlSession S1 --> S1's local cache
    +-- SqlSession S2 --> S2's local cache
```

S2 does not read S1's local cache. If a second-level cache is configured, that is a separate layer with different sharing and invalidation rules.

## 3. When Are Two Calls Considered the Same Query?

Do not think of the local cache as a simple map from record `id` to entity. MyBatis builds the cache key based on the statement execution context.

Important components include:

| Component | Consequence for Cache |
|---|---|
| Full mapped statement ID, including namespace | Two different statements do not share an entry merely because their SQL is identical |
| Actual SQL after dynamic SQL evaluation | Different `<if>`, `<choose>`, or `<foreach>` branches can produce different keys |
| Parameter values used in the SQL | Same statement, but `id=42` and `id=43` are two different keys |
| `RowBounds` including offset and limit | Different pagination requests do not share a key |
| Environment ID if configuration has an environment | The environment context is part of the key created by the standard Executor |

Example:

```java
mapper.findById(42L); // Key A: miss, runs SQL.
mapper.findById(42L); // Key A: can be reused.
mapper.findById(43L); // Key B: runs SQL.
```

When the parameter is a JavaBean or `Map`, passing the same Java object does not guarantee a cache hit: if the values used by the SQL have changed, the key changes as well. Conversely, two different parameter objects with identical mapped values can produce the same key.

Do not rely on the local cache to unify two Mapper methods that read the same record. `findById` and `findSummaryById` can return two different objects even when querying the same row.

## 4. Operations That Clear the Local Cache

In normal usage with the standard Executor, remember these milestones:

| Operation | Effect on Local Cache |
|---|---|
| Open a new `SqlSession` | Starts with its own empty cache containing no query results |
| Re-run a query with the same key | Can retrieve the cached result if it has not been cleared |
| `insert`, `update`, `delete` | Clears the session's local cache before executing the write operation |
| `session.clearCache()` | Clears the local cache; the session remains usable |
| `session.commit()` | Clears the local cache; a direct session can still be used further if not closed |
| `session.rollback()` | Clears the local cache; a direct session can still be used further if not closed |
| `session.close()` | Ends the session and releases the cache and associated resources |
| A `SELECT` with `flushCache="true"` | Requests clearing the cache before that query executes at the top level |
| End of a top-level query when using `localCacheScope=STATEMENT` | Clears the local cache so the next top-level query does not reuse first-level results |

### 4.1. Writing Data Clears the Entire Local Cache of the Session

Suppose an update statement is added:

```xml
<update id="updatePrice">
    UPDATE product
    SET price = #{price}
    WHERE id = #{id}
</update>
```

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product before = mapper.findById(42L);
    mapper.updatePrice(42L, new BigDecimal("125000"));
    Product after = mapper.findById(42L);

    session.commit();
}
```

The Java method for the update example can be declared as:

```java
int updatePrice(@Param("id") long id,
                @Param("price") BigDecimal price);
```

The read after `updatePrice` does not reuse the first-level entry from the earlier read. With a regular non-batch Executor, it queries again within the open transaction and can observe the change made by that transaction itself.

Cache clearing does not analyze which table was affected. Even if the write targets a different table or updates zero rows, you should not expect the session's local cache to remain intact.

### 4.2. `clearCache()` Is Not a Commit

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(42L);
    session.clearCache();
    Product second = mapper.findById(42L);
}
```

`clearCache()` removes results from the local cache. It does not commit the transaction, does not roll back, and does not wipe out Java objects to which application code still holds references.

If the second-level cache is enabled, a read after `clearCache()` can still be served from that cache layer. Therefore, the accurate statement is “does not reuse the old first-level entry,” not always “definitely sends SQL to the database.”

### 4.3. Commit Does Not Mean Closing the Session

With direct MyBatis usage, the following code remains within the same `SqlSession`:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    mapper.findById(42L);
    session.commit();
    mapper.findById(42L);
}
```

Commit clears the local cache; the subsequent read does not reuse the pre-commit first-level entry. Whether a physical JDBC commit is invoked depends on the transaction state and the force-commit parameter, but that should not be used to assume local cache entries will be retained.

Similarly, rollback clears the local cache. Java variables fetched before rollback still exist in caller code; they are not automatically reverted to the database contents.

### 4.4. Auto-Commit Mode Does Not Disable the Local Cache

```java
try (SqlSession session = sqlSessionFactory.openSession(true)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.findById(42L);
    mapper.findById(42L);
}
```

`openSession(true)` selects auto-commit mode for the connection, not the cache scope. With `localCacheScope=SESSION`, the second read can still use the local result from the first read.

## 5. The Two Scopes: SESSION and STATEMENT

Configure the scope in the MyBatis configuration:

```xml
<settings>
    <setting name="localCacheScope" value="SESSION"/>
</settings>
```

Or:

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

| Characteristic | `SESSION` | `STATEMENT` |
|---|---|---|
| Default | Yes | No |
| Reuse between two top-level queries in one session | Possible | Not via local cache |
| Keeps results for the rest of the session | Yes, until cleared | No, after the top-level query finishes |
| Supports nested query processing during a single mapping | Yes | Still yes |
| Automatically disables second-level cache | No | No |

### 5.1. Understanding “One Statement” Correctly

`STATEMENT` does not mean MyBatis never creates a local cache at all. While processing a top-level query, MyBatis may still need to run nested selects, handle internal lazy loading, and resolve references between results.

The local cache plays a role in that process. With `STATEMENT`, it is cleared when the top-level query processing chain finishes, after related steps complete. Therefore, do not describe this setting as “disabling all caching behavior across every SQL call.”

For example, an `Order` uses a nested select to load `Customer`: multiple order rows in the same read may reference the same customer. The local cache helps avoid some repeated reads during mapping. Once the top-level read finishes, `STATEMENT` does not retain that result for the next top-level Mapper call.

### 5.2. Choosing a Scope Based on Access Needs

`SESSION` fits when sessions have a short lifecycle, repeated reads are intentional, and application code controls mutations to result objects.

`STATEMENT` can fit when you need to limit retaining read results between consecutive calls in the same session. In return, repeated reads may generate additional queries. This setting also does not change the database's transaction isolation level.

The primary fix for a session holding too much data is usually redesigning the session lifecycle or batch reading pattern. Do not default to keeping one session alive for the entire application lifetime and treat `STATEMENT` as a cure-all.

## 6. Results Are Held by Reference: Mutating Objects Can Alter Later Reads

MyBatis does not automatically create an independent copy every time it returns a result from the local cache.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(42L);
    first.setName("Temporary display name");

    Product second = mapper.findById(42L);
    System.out.println(second.getName());
}
```

With the same key and an uncleared cache, the subsequent read may print `Temporary display name` even without any `UPDATE` statement. This is a change to the Java object in memory, not proof that the database data changed.

For queries returning lists, adding or removing elements on the returned list can also affect results retrieved from cache later. When designing processing flows, you should:

- Treat results read from a Mapper as data not to be arbitrarily mutated if more reads will follow in the same session.
- Create DTOs for display or calculation when data needs transformation.
- Remember that `new ArrayList<>(results)` only copies the list shell; the inner elements can still be the exact same objects.
- Execute explicit update statements when changes need to be saved. MyBatis does not detect every setter call to generate SQL like the dirty-checking mechanism of some ORMs.

`clearCache()` also does not turn `first` into a copy or wipe that object's contents. It only stops the session from keeping the entry in the local cache.

## 7. Why Does Re-Reading Still Show Stale Data?

Separate three possible sources that can keep a result unchanged:

1. **Local cache:** the session is returning the result for the same key read earlier.
2. **Second-level cache or application cache tier:** the result may be served from another layer.
3. **Database and transaction:** SQL executed, yet still reads the same snapshot or state under the current isolation level.

Example with two independent sessions, considering only the first-level cache:

```text
Session A: SELECT product 42 --> receives price 100 --> stored in A's local cache
Session B: UPDATE product 42 to 120 --> COMMIT
Session A: SELECT product 42 --> may still receive price 100 from A's local cache
```

B's commit does not automatically send a notification to clear A's local cache. This also applies when another process, another application, or a JDBC task outside MyBatis modifies the data.

If A calls `clearCache()` and reads again, the first-level entry has been removed. However, for a transaction using a stable snapshot, the database may still return price 100 even though the SQL actually ran. Explaining the result requires checking session lifecycle, cache configuration, isolation level, and transaction boundaries together.

Do not turn `clearCache()` into a promise of “reading the latest value across the entire system.” It only addresses result reuse within a single session.

## 8. Distinguishing Commonly Confused Options

### 8.1. `useCache="false"` Does Not Disable Local Cache

```xml
<select id="findById"
        resultType="example.Product"
        useCache="false">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

`useCache` controls whether the statement uses the second-level cache. It does not mean every `findById` call within the same session bypasses the local cache.

Similarly, setting `cacheEnabled=false` is not a switch to turn off the first-level cache. To change local cache scope, look at `localCacheScope`; to clear locally at an explicit point, use `SqlSession.clearCache()`.

### 8.2. `flushCache="true"` on SELECT Is a Clear Request

```xml
<select id="findCurrentPrice"
        resultType="java.math.BigDecimal"
        flushCache="true"
        useCache="false">
    SELECT price
    FROM product
    WHERE id = #{id}
</select>
```

When called as a top-level query, this statement requests clearing the cache before reading; `useCache="false"` simultaneously avoids serving the statement from the second-level cache. After the query runs, the result can still be placed into the local cache under normal execution rules.

This is a statement-level option and can forfeit cache benefits for other queries in the same session. Avoid slapping it onto every `SELECT` just because you haven't identified which layer is returning stale data.

Nested queries have their own processing context; do not infer that putting `flushCache="true"` on a nested select creates the same clearing boundary as a top-level Mapper call.

## 9. Lifecycle When Integrating with Spring Boot

In a Spring application using MyBatis-Spring, Mappers are typically provided via proxies and use `SqlSessionTemplate`. Application code generally does not manually open, commit, roll back, or close sessions per DAO method.

When an active Spring transaction exists, MyBatis calls matching the same transaction resource typically use the session bound to that transaction. Therefore, multiple calls to the same statement in a service can share the local cache:

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional(readOnly = true)
    public void inspectProduct(long id) {
        Product first = productMapper.findById(id);
        Product second = productMapper.findById(id);
        // Can reuse the first-level result in the session bound to the transaction.
    }
}
```

The example assumes the method is invoked through the Spring proxy, and that transaction management and the `SqlSessionFactory`/datasource configuration are wired properly. Without an enclosing Spring transaction, independent Mapper calls through `SqlSessionTemplate` generally do not retain a single session to share the local cache across calls.

The corresponding configuration when using the MyBatis Spring Boot starter can be written as:

```yaml
mybatis:
  configuration:
    local-cache-scope: STATEMENT
```

If the project manages MyBatis configuration via XML or manually builds `SqlSessionFactory`, place the setting in the configuration source that is actually used. Do not assume adding a property to YAML always affects every factory in the application.

`@Transactional(readOnly = true)` is not a directive to disable caching or refresh data on every read. Nor does it automatically revert changes made to Java objects.

A directly used `SqlSession` is not safe to share arbitrarily across threads. Do not store a session in a `static` field or singleton to exploit the local cache. Session lifetime should follow a unit of work; in Spring integration, let the infrastructure manage sessions per transaction.

## 10. Observing Behavior with a Small Experiment

To observe the local cache in isolation, use fixed test data and a Mapper without second-level cache configured. Run each scenario with a fresh session, enable appropriate SQL logging or count JDBC executions if exact proof is needed.

| Scenario with `SESSION` Setting | Expected SELECT Count (considering only local cache and no behavior-altering interceptors) |
|---|---:|
| Same session, same statement, same parameters, called twice | 1 |
| Same session, changing `id` between two calls | 2 |
| Same session, calling `clearCache()` between two reads of the same key | 2 |
| Same session, running an `UPDATE` between two reads of the same key | 2 |
| Two different sessions, each reading once | 2 |
| Same session, committing between two reads of the same key | 2 |
| Same session, reading the same key twice with `STATEMENT` | 2 |

A simple test snippet:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(42L);   // First SELECT.
    Product cached = mapper.findById(42L); // No additional SELECT in this scenario.

    session.clearCache();

    Product reloaded = mapper.findById(42L); // Second SELECT.
}
```

Do not rely solely on `first == cached` to conclude the number of database hits in all situations. It only illustrates object reuse in a simple example. Execution logs, actual configuration, and fresh session boundaries help determine the exact query path.

When an experiment does not match expectations, check in order: whether the two calls actually use the same session, whether the mapped statement and parameters match, whether a write or clear operation occurred in between, and whether the second-level cache or another cache layer is involved.

## 11. Rules to Remember When Designing Data Flows

- The local cache belongs to a `SqlSession`; a Mapper does not have an independent first-level cache region of its own.
- The default scope is `SESSION`; the same key can reuse results until the cache is cleared.
- Writes through the session, commit, rollback, `clearCache()`, and closing the session are key milestones in the cache lifecycle.
- `STATEMENT` limits retaining results across top-level queries, while still allowing the cache to assist nested query processing.
- Cached results can be returned by the same reference. Mutating an entity or list in memory can affect subsequent reads without any write SQL.
- Clearing the local cache and reading fresh data under transaction semantics are two separate concerns to verify independently.
- In Spring Boot, identify transaction boundaries and the actual session before concluding why a Mapper call did or did not execute SQL.