# When Caching and Transactions Coordinate

In MyBatis, finishing a SQL statement execution does not mean all cache changes have been published to other sessions. The local cache and second-level cache have different lifecycles; commit at the MyBatis layer must also be distinguished from physical commit on the database connection.

Understanding this timing helps explain three common phenomena: repeated reads not running SQL, another session not yet able to use a newly read result, and cached data being cleared when a write transaction completes. This is essential knowledge when coordinating Mappers, `SqlSession`, and Spring transactions in a Java application using MyBatis.

## 1. Three States to Track Separately

A data-access flow can simultaneously involve:

| Component | Scope | What Matters About Timing |
|---|---|---|
| Database transaction state | Connection/transaction | Executed SQL may not yet be committed and can still roll back |
| Local cache (first-level cache) | A single `SqlSession` | Can serve results within the session; write commands clear this cache immediately |
| Second-level cache | Configured cache region, typically by namespace | Has a pending-changes area to coordinate publishing and clearing with transaction lifecycle |

Do not merge them into a single “saved” state. For example, an `UPDATE` that has executed but not yet committed may have already cleared the local cache, while the shared second-level cache has not yet been cleared immediately in a way observable by other sessions.

This lesson assumes the standard Executor, a relational database supporting transactions, and MyBatis's built-in second-level cache. Custom caches or interceptors can add behavior requiring separate verification.

## 2. A Running Example

Suppose the Mapper is configured as follows:

```java
public interface ProductMapper {
    Product findById(@Param("id") long id);

    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

```xml
<mapper namespace="example.ProductMapper">
    <cache/>

    <select id="findById" resultType="example.Product">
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

Examples assume the namespace matches the interface's fully qualified name, `Product` has matching properties, and the result graph satisfies serialization requirements of the default `<cache/>`. `cacheEnabled` is enabled and `localCacheScope=SESSION` unless stated otherwise.

We will track product `id=10`, with an initial price of 100.

## 3. When SELECT Runs: Having a Result in Session Does Not Mean a Shared Entry Exists

When a query cannot retrieve a result from the second-level cache, MyBatis forwards the read down to the underlying Executor. The Executor can hit the local cache or execute SQL.

The read result can be placed in the local cache and simultaneously recorded as a pending entry for the second-level cache. Those two actions have different meanings:

```text
Session A calls findById(10)
    |
    +-- second-level cache miss
    |
    +-- local cache miss --> run SELECT --> receive price 100
    |
    +-- A's local cache holds result
    |
    +-- record pending entry for second-level cache
```

At this point, A can reuse the result within its session, while B must not be assumed to see A's pending entry. If B reads before A publishes the cache, B may have to execute its own query.

### 3.1. A Read-Only Transaction Still Has Cache-Related Work

The following snippet modifies no records, yet the commit call is still a cache-publishing milestone:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product product = mapper.findById(10L);
    session.commit();
}
```

In MyBatis's commit flow, pending second-level cache entries can be published even if the session had no write commands marking it dirty. Whether a physical commit is executed on JDBC is a separate decision.

Therefore, “read-only sessions don't need to care about commit” is an oversimplification when analyzing the second-level cache.

## 4. When DML Runs: Local Cache and Second-Level Cache Act at Different Times

With regular `INSERT`, `UPDATE`, and `DELETE`, the session's local cache is cleared when the write passes through the Executor. This happens before waiting for the transaction to end.

With the second-level cache and DML's default `flushCache=true`, MyBatis records a request to clear the related cache region. Clearing the shared cache region is coordinated through the transactional cache layer.

```text
Session A runs updatePrice(10, 120)
    |
    +-- A's local cache is cleared immediately
    |
    +-- mark second-level cache region as needing flush
    |
    +-- UPDATE executes inside transaction
    |
    +-- transaction not yet committed
```

While the transaction remains open, another session can still read the old entry from the shared cache. Do not assume that merely because the update Mapper method returned, every session has already received an invalidation notice.

Within session A itself, the transactional cache knows there is a flush request, so it will not treat the shared region's old entry as valid to reuse in that flow. At the same time, the local cache was already cleared, ensuring reads after the write do not reuse pre-write first-level entries.

### 4.1. Read, Write, Read Example in the Same Transaction

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product before = mapper.findById(10L);
    mapper.updatePrice(10L, new BigDecimal("120"));
    Product after = mapper.findById(10L);

    session.commit();
}
```

In a normal execution flow, the later read does not use the old first-level entry and can see the current transaction's own change. When commit completes, the second-level cache can both be cleared of old entries and receive newly read results that were pending publication.

Thus, after commit, the cache region does not necessarily have to be completely empty. Check whether the transaction performed subsequent reads and recorded new entries after marking the region for flush.

If `ExecutorType.BATCH` is used, write SQL has an additional timing aspect for sending batches to JDBC; distinguish when the Mapper records a command from when the batch actually executes. That does not merge the local cache and second-level cache into a single layer.

## 5. Commit Flow When MyBatis Manages Transactions Directly

With standard JDBC configuration and non-auto-commit `openSession()`, the commit flow can be pictured as:

```text
session.commit()
    |
    +-- clear local cache
    |
    +-- flush pending statements if any
    |
    +-- commit JDBC transaction if required
    |
    +-- publish pending changes to second-level cache
```

Internal details can vary by Executor and Transaction type, yet this conceptual order highlights two points:

- The first-level cache is not preserved merely because the `SqlSession` object stays open after commit.
- Publishing the second-level cache is a separate step, not an SQL operation performed by the database itself.

With a direct commit flow, if the Executor's commit fails before reaching the second-level cache commit step, pending entries must not be considered successfully published. The application must handle the error and properly end the session/transaction, rather than continuing to use the session as if commit succeeded.

Even when the order is database commit followed by cache commit, the two operations do not form a single atomic transaction spanning the database and cache memory. Cache update failure after database commit remains a scenario to account for when using cache implementations that can fail.

## 6. Rollback: Understand the Force-Rollback Flag Too

For a transaction with uncommitted DML, rollback typically clears local state, discards appropriate pending statements, and requests a database rollback. Pending second-level cache changes are also handled along the rollback branch instead of being published as a successful commit.

Direct MyBatis example:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    mapper.updatePrice(10L, new BigDecimal("120"));
    Product changed = mapper.findById(10L);

    session.rollback();
}
```

The `changed` variable can still hold price 120 in Java memory after rollback. MyBatis does not automatically mutate back all previously returned objects to reflect price 100 in the database.

### 6.1. Read-Only Sessions and Non-Forced Rollback

Do not claim every `rollback()` call has the same effect on pending second-level cache changes. When using MyBatis directly, `DefaultSqlSession` checks the dirty state, auto-commit mode, and the force parameter to decide whether to request a full rollback down to the Executor.

A read-only session may not be considered needing rollback if only an unforced `rollback()` is called. On the standard execution path, the second-level cache distinguishes a requested rollback branch from an unrequested one. Therefore, if a test aims to definitely discard pending second-level entries of a read-only session, create an explicit boundary:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.findById(10L);

    // In direct MyBatis example: requests taking the full rollback branch.
    session.rollback(true);
}
```

This is why a “read then rollback” test must specify the exact API called. `rollback(true)` cannot reverse an SQL statement previously auto-committed by the database.

With Spring, do not manually add `rollback(true)` into service code using Mapper proxies. Request rollback through the Spring transaction so the infrastructure manages `SqlSession` via the integration mechanism.

## 7. Closing the Session Is Also a Coordination Point

Exiting a `try-with-resources` block calls `SqlSession.close()`. The impact on the second-level cache depends on whether the session closes along a rollback-needed path or a path that can finish cache changes.

Two easily distinguished cases when using MyBatis directly:

| Case | How to Understand |
|---|---|
| Read-only session, no unfinished write work | Closing the session can publish pending read entries into the second-level cache |
| Session with DML in a manual transaction but uncommitted | Closing the session can take the rollback path; do not treat this as a way to commit writes |

Therefore, do not rely on a catchphrase like “close always rolls back everything” or “close always publishes cache.” When writing examples and tests, use explicit commit or rollback so the intent is clear to observe.

After closing the session, that session's first-level cache ends. Already published second-level cache entries can continue existing for other sessions to use; closing the session that loaded the data does not mean wiping the entire second-level cache.

## 8. Auto-Commit Introduces Another Timing Window to Watch

```java
try (SqlSession session = sqlSessionFactory.openSession(true)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.updatePrice(10L, new BigDecimal("120"));

    // JDBC may have committed the UPDATE under auto-commit mode.
    // Finalizing the second-level cache still has its own lifecycle.
}
```

In auto-commit mode, the database may confirm the write as soon as the statement finishes. MyBatis's transactional cache layer does not thereby turn into an instant-update cache after every SQL call at all times.

If an auto-commit session stays open long after a write statement, there can be a window where database data has changed while the second-level cache clear request has not yet completed under the session lifecycle. Closing sessions promptly and understanding the cache commit path is essential.

Auto-commit also does not disable the first-level cache. An auto-commit session using `localCacheScope=SESSION` can still reuse read results across two calls with the same key.

## 9. Spring: MyBatis Commit and Physical Commit Are Not the Same Call

When using MyBatis-Spring and `SqlSessionTemplate`, Spring manages transactions along with session synchronization. Services typically only declare business boundaries:

```java
@Service
public class ProductService {
    private final ProductMapper mapper;

    public ProductService(ProductMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public void changePrice(long id, BigDecimal price) {
        mapper.updatePrice(id, price);
    }
}
```

The example assumes the method is called via a Spring proxy, the transaction manager manages the right datasource, and the Mapper uses the integrated factory.

In this integration, a `SqlSession` commit step can be invoked during synchronization before Spring executes the physical commit on the connection. A Spring-managed transaction does not let MyBatis perform a physical commit in the same way as a standalone JDBC transaction.

Hence, “the second-level cache is always updated after the database has physically committed” is not a universal guarantee across all integration setups. One must inspect the transaction callbacks of the infrastructure in use.

What the application should do is place `@Transactional` boundaries accurately, let the framework manage sessions, and verify behavior with integration tests. Do not manually call `commit()`, `rollback()`, or `close()` on sessions managed by `SqlSessionTemplate` to control caching.

If strict consistency across multiple systems is required or data must always reflect the latest commit, the built-in second-level cache is not a distributed commit protocol. Choose an access and invalidation strategy that meets real requirements.

## 10. Transaction Coordination Does Not Eliminate All Stale Data Cases

### 10.1. Another Reading Session Still Has Its Own Local Cache

```text
A reads product price 100 --> A's local cache retains result
B updates price 120 --> commits --> clears related second-level cache
A reads same key again --> can still get price 100 from A's local cache
```

B's commit does not automatically clear A's local cache. If A already holds the result in its session, clearing the second-level cache does not turn objects A already holds into fresh data.

### 10.2. An Old Read Transaction Can Publish Results After a New Write

Consider a possible sequence:

```text
1. A reads price 100 from database, holds A's pending entry.
2. B updates price to 120 and completes clearing the related cache.
3. A completes after B and publishes the entry A read earlier.
```

This sequence shows that a cache layer with transaction-scoped pending buffers does not automatically become a data-versioning system. Knowing commit and cache flush happen is not enough to deduce that every reader always gets the latest version.

Additionally, database isolation levels can cause an actually executed SQL statement to still read the same old snapshot. Distinguish that from a cache hit.

### 10.3. Invalidation Still Depends on Cache Region

A write statement in another namespace does not automatically clear every namespace whose SQL queries the same table. Writes from another application or JDBC outside MyBatis also do not automatically join namespace flush mechanisms.

Therefore, “already using `@Transactional`” does not mean read and write paths everywhere are participating in a complete cache policy.

## 11. Do Not Arbitrarily Modify Results Pending Publication

The second-level pending area can hold Java results before entries are placed into the actual cache. If application code modifies an object received from a query before completion, the published data may no longer match the row originally read.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product product = mapper.findById(10L);
    product.setName("Temporary label for UI");

    session.commit();
}
```

The snippet has no SQL updating the name. Even though the default second-level cache uses serialization copying, do not interpret that as protecting all object mutations before publication time.

Create separate DTOs for presentation or calculation needs. Mapper result objects, especially when used with caching, should have clear usage rules and avoid unintended mutation.

## 12. Designing Tests by Timing

A worthwhile test must observe both when SQL runs and when transactions/sessions complete. You can use the following scenarios with fixed data, independent sessions, and the same factory:

| Scenario | Observation Purpose |
|---|---|
| A reads on empty cache, B reads before A commits | A's pending entry is not yet a published shared entry |
| A reads then commits, B then reads same key | B can use the second-level cache |
| A updates then commits, B then reads | Verify flush request is applied and data is reloaded |
| A updates then rolls back, B then reads | Verify write transaction is not treated as a successful commit |
| A read-only then `rollback(true)`, B then reads | Observe discarding read pending buffer in direct MyBatis testing |
| A already holds local cache, B writes then commits, A reads again | Distinguish A's local cache from the flushed second-level cache region |

When wanting to confirm whether a database hit occurred, inspect SQL execution logs or count JDBC calls. Comparing return values alone is insufficient: the same value can come from cache, from a snapshot, or from a fresh SQL query reading unchanged data.

In Spring, test methods need to create genuinely independent transaction boundaries. A test method wrapping the entire scenario in a single transaction can cause calls to share a session and mask the second-level cache with the first-level cache.

## 13. How to Reason When Encountering Puzzling Behavior

First, determine whether the SQL actually executed. If not, inspect the local cache and second-level cache separately. If it did, check transaction state and database isolation level.

Next, mark the milestones clearly: session open, query, write command, batch flush if any, MyBatis commit or rollback, physical commit if managed by infrastructure, and session close. For the second-level cache, know whether an entry is pending or published and which cache region a flush request applies to.

Finally, inspect other write paths and how code uses result objects. Caching and transactions coordinate at their designed points, yet overall flow correctness still depends on session boundaries, namespaces, transactions, and the application's consistency requirements.