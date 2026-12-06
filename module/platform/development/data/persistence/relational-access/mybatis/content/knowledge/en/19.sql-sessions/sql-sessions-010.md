# Clearing the Local Cache with clearCache

`SqlSession.clearCache()` clears the local cache of the session on which it is called. It is useful when you need to discard read results MyBatis is holding in the session, but it is not a command to refresh all application data.

To use it correctly, distinguish local cache, second-level cache, and the database transaction's snapshot. Clearing only one layer does not automatically change the other two. `clearCache()` also does not commit, rollback, or send pending batch statements for execution.

## 1. What does the local cache hold in a SqlSession?

MyBatis uses a local cache to reuse read results and support certain nested mapping processes. With `localCacheScope = SESSION`, results can be retained within the session scope until cleared by MyBatis mechanisms.

A subsequent read can reuse an existing result if the corresponding cache key matches. The key is not just a record ID. It involves the mapped statement, final SQL, parameter values, result bounds, and applicable configuration context.

Conceptual example:

```text
session A
  findById(10) -> sends SELECT, receives AccountRow
  findById(10) -> may use local cache
  clearCache()
  findById(10) -> previous local entry is no longer present
```

A different session B has its own local cache. Calling `clearCache()` on A does not clear B's local cache.

```mermaid
flowchart LR
    A[SqlSession A] --> CA[Local cache A]
    B[SqlSession B] --> CB[Local cache B]
    A --> X[clearCache]
    X --> CA
    CA --> D[Query via executor when cache does not serve]
    CB --> D
```

This is why a raw `SqlSession` should not be shared across multiple requests or threads: the cache is part of the state tied to that session's transaction and executor.

## 2. What scope does clearCache affect?

How to call it:

```java
session.clearCache();
```

There is no ID argument because this method clears the session's local cache, not just one specific object or statement.

| Component | Cleared by the session's clearCache? |
| --- | --- |
| Local cache belonging to the current session's executor | Yes, per MyBatis mechanism |
| Local cache of another session | No |
| Namespace second-level cache | Not by this call alone |
| Cache in Redis or the service layer | No |
| Database buffers | No |
| Current transaction's snapshot | No |
| Java objects to which the caller already holds references | Not automatically modified or invalidated |

`clearCache()` does not send a SQL statement to the database just to clear local cached data. Its effect is discarding cache state inside the current session.

The session must still be active under its usage contract. Do not keep a closed session and call clear as a way to reopen or reuse it.

## 3. Example: reading the same object in one session

Mapper:

```java
public interface AccountMapper {
    @Select("SELECT id, display_name FROM app_account WHERE id = #{id}")
    @Options(useCache = false)
    @Results(id = "accountRowMap", value = {
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName")
    })
    AccountRow findById(@Param("id") Long id);

    @Update("""
        UPDATE app_account
        SET display_name = #{displayName}
        WHERE id = #{id}
        """)
    int rename(
            @Param("id") Long id,
            @Param("displayName") String displayName);
}
```

The annotations belong to `org.apache.ibatis.annotations`. The example uses a Java 17 text block.

DTO:

```java
public class AccountRow {
    private Long id;
    private String displayName;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

With local cache at `SESSION` scope and no clearing in between:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    AccountMapper mapper = session.getMapper(AccountMapper.class);

    AccountRow first = mapper.findById(10L);
    AccountRow second = mapper.findById(10L);
}
```

Under standard local cache behavior, both results can point to the same already-read object. Do not mutate that object and assume a subsequent read in the same session will be a fresh instance from the database.

`@Options(useCache = false)` in the example only excludes the statement from using the applicable second-level cache. It does not disable the local cache, so reuse within the same session can still be observed.

## 4. Already-returned objects do not change automatically after clearCache

Example:

```java
AccountRow first = mapper.findById(10L);
first.setDisplayName("Value modified only in memory");

session.clearCache();
AccountRow reloaded = mapper.findById(10L);
```

`clearCache()` drops the local entry, but does not revert `first`. The caller still holds the object mutated in memory.

MyBatis also has no automatic dirty checking just because a DTO was read inside a session. Calling a setter does not generate an UPDATE. Without a write statement, the database value does not automatically change to match `first`.

On re-read, the result also depends on second-level cache and the transaction. In the example with second-level cache disabled for the statement and no corresponding DB change, the new SELECT will read data visible to the transaction.

An immutable model or avoiding mutating read DTOs can reduce reference confusion. However, `clearCache()` remains a cache-management operation, not a defensive-copy or object-rollback mechanism.

## 5. Two-session example when data is updated externally

To observe the effect of local cache clearly, set these test conditions:

- Local cache scope is SESSION.
- SELECT does not use second-level cache, as with `@Options(useCache = false)` above.
- Database uses READ COMMITTED with visibility of new commits on the next statement, such as PostgreSQL under the corresponding configuration.
- Record ID 10 exists with initial name `An`.
- The pool has enough capacity for two sessions to acquire separate connections.

Illustrative code:

```java
try (SqlSession reader = sqlSessionFactory.openSession(
            TransactionIsolationLevel.READ_COMMITTED);
     SqlSession writer = sqlSessionFactory.openSession(false)) {

    AccountMapper readMapper = reader.getMapper(AccountMapper.class);
    AccountMapper writeMapper = writer.getMapper(AccountMapper.class);

    AccountRow before = readMapper.findById(10L);

    int rows = writeMapper.rename(10L, "An updated");
    if (rows != 1) {
        writer.rollback();
        throw new IllegalStateException("Expected one updated row");
    }
    writer.commit();

    AccountRow cached = readMapper.findById(10L);
    assertEquals("An", cached.getDisplayName());

    reader.clearCache();

    AccountRow afterClear = readMapper.findById(10L);
    assertEquals("An updated", afterClear.getDisplayName());
    assertEquals("An", before.getDisplayName());

    reader.rollback(true);
}
```

`SqlSession` and `TransactionIsolationLevel` belong to `org.apache.ibatis.session`; the assertions illustrate JUnit tests.

Sequence to distinguish:

1. Reader reads and stores the result in its local cache.
2. Writer updates and commits on another session.
3. The writer's write does not automatically clear the reader's local cache.
4. Reader runs the same statement and parameters, so it may still return the old value.
5. `reader.clearCache()` discards the local result.
6. The next SELECT can see the new commit under the stated isolation conditions.
7. Object `before` retains its initial data because it was not modified by `clearCache`.

The example does not apply the conclusion "guaranteed to see the new name" to every isolation level or every DBMS.

## 6. Why can stale data still be read after clearCache?

### 6.1. Second-level cache still holds the result

If the SELECT is allowed to use second-level cache and the namespace has a matching cache, dropping the local cache does not force the executor to hit the database. It can still receive the result from that cache layer.

A method using:

```java
@Options(useCache = false)
```

does not use second-level cache per statement policy, yet still has a local cache. These are two switches at two different layers.

### 6.2. The transaction continues seeing the old snapshot

Under isolation based on a stable transaction snapshot, a truly re-sent SELECT may still see the same prior data. `clearCache()` does not end the transaction and does not ask the database to change its snapshot.

If business logic needs a fresh view, design the transaction boundary or isolation accordingly. Do not call commit merely as a trick to clear cache, because commit means finalizing the unit of work's changes.

### 6.3. Results also pass through other caches

A service might return data from an application cache before calling the mapper, or the caller might still display an old object held in memory. Clearing local cache has no effect on those sources.

When diagnosing, check whether the SQL statement is actually sent and which call produced the result the user is seeing.

## 7. Operations that already clear the local cache

MyBatis clears the local cache along multiple paths in the executor lifecycle, such as session write operations and completing transactions under the corresponding mechanism.

```java
AccountRow before = mapper.findById(10L);
mapper.rename(10L, "New name");
AccountRow after = mapper.findById(10L);
```

When an UPDATE is executed through the same session via normal MyBatis mechanisms, the local cache is cleared. You do not necessarily have to add `clearCache()` after every write command.

However, an UPDATE from another session does not clear the reading session's local cache. A raw JDBC statement bypassing the executor is also not automatically recognized by MyBatis as one of its write commands.

Commit and rollback have transaction-tied cache management behavior, but should not be treated as aliases for `clearCache`. They have broader responsibilities and also depend on state and the transaction factory.

## 8. When coordinating with raw JDBC

In legacy code, part of the writes might go directly through the session's connection. The following example assumes:

- Plain MyBatis with JDBC transaction, non-auto-commit.
- Mapper SELECT does not use second-level cache.
- Caller manages the entire unit of work and handles `SQLException`.

```java
try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        AccountMapper mapper = session.getMapper(AccountMapper.class);
        mapper.findById(10L);

        try (PreparedStatement statement = session.getConnection()
                .prepareStatement(
                    "UPDATE app_account SET display_name = ? WHERE id = ?")) {
            statement.setString(1, "Name written via JDBC");
            statement.setLong(2, 10L);
            statement.executeUpdate();
        }

        session.clearCache();
        AccountRow reloaded = mapper.findById(10L);

        session.commit(true);
    } catch (SQLException | RuntimeException failure) {
        session.rollback(true);
        throw failure;
    }
}
```

`PreparedStatement` and `SQLException` belong to `java.sql`. The method containing the example must declare or handle the checked exception appropriately.

The two calls solve two different problems:

- `clearCache()` discards read results MyBatis did not know were staled by raw JDBC.
- `commit(true)` requests transaction completion via force mode, because external JDBC changes may not be flagged dirty by MyBatis like its own write statements.

Do not bring this manual commit pattern into a Spring-managed session. If the operation can be expressed using a regular mapper, that usually makes execution and cache boundaries clearer.

## 9. clearCache does not flush batch statements

With `ExecutorType.BATCH`, some write statements may be waiting for execution:

```java
session.insert("account.commands.insert", command);
session.clearCache();
```

Calling clear does not mean the INSERT was sent to the database. To explicitly flush the batch, use the corresponding API:

```java
List<BatchResult> results = session.flushStatements();
```

Flushing is still not committing. Batch results and JDBC errors have their own timing that must be handled per unit of work.

A subsequent SELECT can cause the batch executor to flush pending statements before reading. If you observe the INSERT executing after clear then read, do not conclude that clear caused the flush; distinguish which executor calls were actually involved.

## 10. Comparison with localCacheScope = STATEMENT

The configuration:

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

narrows local cache reuse to statement scope according to MyBatis mechanisms. The local cache can still serve internal needs during statement processing; this does not remove the entire local cache mechanism from the library.

| Option | Meaning |
| --- | --- |
| SESSION and calling clear when needed | Keeps reuse benefits within the session, with explicit clearing points |
| STATEMENT | Does not retain local results for reuse across statements in the same way as SESSION |
| `useCache = false` | Controls second-level cache per statement; does not replace `localCacheScope` |
| `flushCache` on mapped statement | Statement-level flush policy, distinct from direct local clear calls |

Choosing `STATEMENT` for the entire factory can increase query counts compared to `SESSION`. Do not change it merely to mask an overly long session scope or an improper resource lifecycle.

Even with `STATEMENT`, SELECT can still be affected by second-level cache or transaction snapshots. Do not treat this as a setting that guarantees every call sees the latest committed data everywhere.

## 11. When calling through SqlSessionTemplate

`SqlSessionTemplate.clearCache()` is forwarded to the session the template acquires for that call. Inside a matching Spring transaction, it can affect the session being used by mapper calls in the same scope.

Without an enclosing transaction, each call may have its own separate session scope. A clear command placed between two mapper calls then does not find and clear local caches of every session the template ever created.

Conceptual example:

```text
without a shared transaction
  mapper.findById -> session 1, call ends and releases
  template.clearCache -> a session scope for the clear call
  mapper.findById -> another session
```

Do not use `template.clearCache` to clear local caches of other requests. Nor does it clear system-wide second-level caches.

If coordinating with JDBC in a Spring application, use data access mechanisms participating in the same transaction and `DataSource`, and test cache boundaries explicitly. Do not grab a raw session and manually commit to replace Spring's management.

## 12. Testing effects and limits

| Test case | Expectation to verify |
| --- | --- |
| Repeated read in same session, SESSION scope | Can reuse local result when no clearing occurs |
| clear then read, L2 not involved | A new read does not use the previous local entry |
| Update from another session | Reader's local cache is not cleared automatically |
| READ COMMITTED in chosen environment | Read after clear sees new commit per DB rules |
| Stable transaction snapshot | Clear does not force a snapshot change |
| Object already modified by caller | Clear does not revert that object |
| UPDATE via same MyBatis session | Write statement's local clearing mechanism works |
| Raw JDBC in same transaction | Clear and transaction completion are coordinated properly |
| Batch | Clear is not treated as flush or commit |
| Template with and without transaction | Call affects the actual session scope |

Verify both data and the actual statement count sent to the database. A read returning the same value could be due to cache or because the DB still returns the same data; looking only at values is not enough to distinguish them.

Do not claim clear succeeded merely because a new Java object has a different address. What needs verification is the read source and data matching the expected contract, especially when `TypeHandler`, mapper plugins, or other cache layers are involved.

## 13. When to use it and when to revisit the design?

`clearCache()` makes sense when there is a clear point where local results should no longer be used, such as after a planned raw JDBC change within the same unit of work, or in a test deliberately separating two reads.

If you have to call clear before every SELECT, check:

- Is the session living too long or being shared across the wrong scope?
- Are read DTOs being mutated while relying on the cache as an identity map with dirty checking?
- Are there multiple write paths bypassing MyBatis without synchronization rules?
- Does the actual read requirement involve isolation or second-level cache rather than local cache?
- Which `localCacheScope` fits the module's data access characteristics?

Clearing constantly can discard reuse benefits and mask the root cause of stale data. Choosing the right session lifecycle is usually more important than adding clear calls in many places.

## 14. Key takeaways

`clearCache()` only clears the local cache of the current session. It does not commit, rollback, flush batch statements, clear caches outside the session, or change transaction snapshots.

When re-reading data is needed, trace the full result path: local cache, second-level cache, database, and objects the caller already holds. Use clear at intentional boundaries, while testing isolation conditions and session lifecycles so you know what the next read truly means.