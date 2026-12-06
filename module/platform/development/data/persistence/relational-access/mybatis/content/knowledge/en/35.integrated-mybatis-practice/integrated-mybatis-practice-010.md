# Verifying Cache Behavior When Two Sessions Read and Update Sequentially

A session that read a user before another session updated it may continue receiving the stale value. However, the cause could be local cache, second-level cache, or transaction snapshot isolation. Looking at the returned value alone is not enough to know which layer determined the result.

This hands-on exercise uses two `SqlSession` instances A and B, a versioned record, and a counter of JDBC read calls. We will verify local cache, second-level cache, commit, rollback, and direct writes bypassing the mapper separately.

This exercise belongs to the **Integrated Practice** chapter of **MYBATIS**. The example uses plain MyBatis, JUnit 5, and in-memory H2 so execution schedules are easy to observe. Any conclusions for production databases or drivers must be re-verified in the corresponding environment.

## 1. What Needs to Be Proven

Four experiments:

| Experiment | Question |
|---|---|
| L1 | Does A reuse its result after B updates and commits? |
| L2 | A publishes to cache, B reads from cache then updates: does A see the change after commit? |
| Rollback | Does B updating then rolling back corrupt data or published cache? |
| Out-of-band writer | Does writing directly via JDBC automatically invalidate the namespace cache? |

Each experiment creates a fresh database and factory so cache state from a previous experiment never skews conclusions.

Two key principles:

1. Identical returned values do not prove a cache hit, because the database might have just returned the same data again.
2. Absence of SQL logs does not guarantee a cache hit, because logging configuration might simply be wrong.

Therefore, this exercise uses both data assertions and a counter of actual reads reaching `StatementHandler.query`.

## 2. Fixing Transaction Scope to Avoid Misattributing Causes

Sessions in this exercise are opened with `READ_COMMITTED`:

```java
factory.openSession(TransactionIsolationLevel.READ_COMMITTED);
```

The goal is to allow a fresh JDBC read to see committed updates from another session in this test environment. Using a longer-lived snapshot isolation level could cause a re-read after clearing local cache to still return the old version from the database rather than from MyBatis caching.

This exercise uses non-autocommit sessions with explicit commit and rollback calls. This is a plain MyBatis laboratory; do not put manual commit calls like these into a Spring-managed `SqlSessionTemplate`.

## 3. Creating an Object Suitable for Read-Write Caching

The second-level cache in this exercise uses `readOnly=false`, so the result object must support Java serialization.

```java
package example.cache;

import java.io.Serializable;

public class UserSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String displayName;
    private Long version;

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

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }
}
```

`version` distinguishes pre- and post-update data without depending on clock precision. It increments in the same update statement alongside the modified data.

Do not mutate the returned object to simulate an update. We want to test database writes via mapper or JDBC, not mutating a Java reference cached in local cache.

## 4. Creating a Mapper with Two Read Paths

```java
package example.cache;

import org.apache.ibatis.annotations.Param;

public interface CacheProbeMapper {
    UserSnapshot findLocal(@Param("userId") long userId);

    UserSnapshot findShared(@Param("userId") long userId);

    int rename(
            @Param("userId") long userId,
            @Param("name") String name);
}
```

Test XML resource at `example/cache/CacheProbeMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="example.cache.CacheProbeMapper">

    <cache eviction="LRU" size="32" readOnly="false"/>

    <resultMap id="snapshotMap" type="example.cache.UserSnapshot">
        <id property="id" column="id"/>
        <result property="displayName" column="display_name"/>
        <result property="version" column="row_version"/>
    </resultMap>

    <select id="findLocal"
            resultMap="snapshotMap"
            useCache="false">
        SELECT id, display_name, row_version
        FROM cache_user
        WHERE id = #{userId,jdbcType=BIGINT}
    </select>

    <select id="findShared"
            resultMap="snapshotMap"
            useCache="true">
        SELECT id, display_name, row_version
        FROM cache_user
        WHERE id = #{userId,jdbcType=BIGINT}
    </select>

    <update id="rename" flushCache="true">
        UPDATE cache_user
        SET display_name = #{name,jdbcType=VARCHAR},
            row_version = row_version + 1
        WHERE id = #{userId,jdbcType=BIGINT}
    </update>

</mapper>
```

Both read statements have equivalent SQL, differing in ID and L2 policy:

- `findLocal` does not use L2, though it can still use local cache.
- `findShared` is permitted to use the namespace's L2 cache.

Cache keys include the statement ID, so do not use a `findLocal` result to conclude that `findShared` hit cache. In each cache-hit verification, repeat the exact same statement and parameters.

Do not declare `flushInterval` so periodic cache sweeps do not interfere with expected results during experiments.

## 5. Counting Reads Reaching JDBC

```java
package example.cache;

import java.sql.Statement;
import java.util.concurrent.atomic.AtomicInteger;

import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.session.ResultHandler;

@Intercepts({
    @Signature(
        type = StatementHandler.class,
        method = "query",
        args = {Statement.class, ResultHandler.class}
    )
})
public final class SelectCounter implements Interceptor {

    private final AtomicInteger count = new AtomicInteger();

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        count.incrementAndGet();
        return invocation.proceed();
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    public int value() {
        return count.get();
    }
}
```

The counter increments whenever the statement handler's read path is actually invoked. In the non-error tests below, it indicates how many queries reached that layer.

It does not count setup SQL executed directly over JDBC, measure latency, or cover every API such as cursors. This scope suffices for the standard mapper selects in this exercise.

`AtomicInteger` gives the counter well-defined behavior if multi-threaded experiments are added later. Current experiments still execute in explicit order to isolate cache mechanisms.

## 6. Preparing an Isolated Factory and Database per Test

Test dependencies require MyBatis, JUnit Jupiter, and H2 at project-appropriate versions. Spring is not needed for this test class.

The test harness below creates a fresh H2 database, holds a keeper connection so the in-memory database persists throughout the test, and closes it after sessions are closed.

```java
package example.cache;

import java.io.Reader;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;

import org.apache.ibatis.builder.xml.XMLMapperBuilder;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.LocalCacheScope;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.session.TransactionIsolationLevel;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

class TwoSessionCacheTest {

    private UnpooledDataSource dataSource;
    private Connection keeper;
    private SqlSessionFactory factory;
    private SelectCounter counter;

    @BeforeEach
    void setUp() throws Exception {
        dataSource = new UnpooledDataSource(
                "org.h2.Driver",
                "jdbc:h2:mem:cache_" + UUID.randomUUID(),
                "sa",
                "");

        keeper = dataSource.getConnection();
        keeper.setAutoCommit(true);
        try (Statement statement = keeper.createStatement()) {
            statement.executeUpdate(
                    "CREATE TABLE cache_user ("
                    + "id BIGINT PRIMARY KEY, "
                    + "display_name VARCHAR(100) NOT NULL, "
                    + "row_version BIGINT NOT NULL)");
            statement.executeUpdate(
                    "INSERT INTO cache_user VALUES (1, 'before', 1)");
        }

        Environment environment = new Environment(
                "cache-lab",
                new JdbcTransactionFactory(),
                dataSource);
        Configuration configuration = new Configuration(environment);
        configuration.setCacheEnabled(true);
        configuration.setLocalCacheScope(LocalCacheScope.SESSION);

        counter = new SelectCounter();
        configuration.addInterceptor(counter);

        String resource = "example/cache/CacheProbeMapper.xml";
        try (Reader reader = Resources.getResourceAsReader(resource)) {
            new XMLMapperBuilder(
                    reader,
                    configuration,
                    resource,
                    configuration.getSqlFragments())
                    .parse();
        }

        factory = new SqlSessionFactoryBuilder().build(configuration);
    }

    @AfterEach
    void tearDown() throws SQLException {
        if (keeper != null) {
            keeper.close();
        }
    }

    private SqlSession openSession() {
        return factory.openSession(
                TransactionIsolationLevel.READ_COMMITTED);
    }

    private String readNameWithJdbc() throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     "SELECT display_name FROM cache_user WHERE id = ?")) {
            statement.setLong(1, 1L);
            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    throw new IllegalStateException("Fixture is missing");
                }
                return resultSet.getString(1);
            }
        }
    }

    // Add the @Test methods in the following sections to this class.
}
```

The XML parser binds the namespace to the corresponding mapper interface. The fully qualified name in `namespace` must match `example.cache.CacheProbeMapper` and that class must be on the test classpath.

Sessions inside each test use try-with-resources. The `keeper` connection does not participate in A's or B's transactions; it merely keeps the in-memory database alive so sessions can open independent connections.

## 7. Experiment 1: Local Cache Retains Old Value After B Commits

Add the following method to the test class:

```java
@Test
void localCacheIsScopedToSession() {
    try (SqlSession a = openSession();
         SqlSession b = openSession()) {
        CacheProbeMapper reader = a.getMapper(CacheProbeMapper.class);
        CacheProbeMapper writer = b.getMapper(CacheProbeMapper.class);

        UserSnapshot first = reader.findLocal(1L);
        assertEquals("before", first.getDisplayName());
        assertEquals(Long.valueOf(1L), first.getVersion());
        assertEquals(1, counter.value());

        assertEquals(1, writer.rename(1L, "after"));
        b.commit();

        UserSnapshot second = reader.findLocal(1L);
        assertSame(first, second);
        assertEquals("before", second.getDisplayName());
        assertEquals(Long.valueOf(1L), second.getVersion());
        assertEquals(1, counter.value());

        a.clearCache();
        UserSnapshot refreshed = reader.findLocal(1L);
        assertEquals("after", refreshed.getDisplayName());
        assertEquals(Long.valueOf(2L), refreshed.getVersion());
        assertEquals(2, counter.value());
    }
}
```

Execution schedule:

| Step | Action | Result | Counted queries |
|---:|---|---|---:|
| 1 | A reads `findLocal` | `before`, version 1 | 1 |
| 2 | B renames and commits | Database becomes `after`, version 2 | 1 |
| 3 | A re-reads same statement | Local cache returns `before` | 1 |
| 4 | A clears local cache then reads | JDBC read sees `after` | 2 |

`useCache=false` on `findLocal` does not disable local cache. The reference-identity assertion shows that SESSION-scoped local cache can reuse the exact previously read object instance.

B committing does not reach into session A to clear A's local cache. That is one reason not to hold a raw `SqlSession` open for a long time as a shared application cache.

### Self-Check Variant

Create a new factory with `LocalCacheScope.STATEMENT`, rerun a similar schedule, and adjust expectations: A's second read will not reuse local cache from the prior statement. Under `READ_COMMITTED` in this exercise, it can read the value committed by B.

Never alter settings on a factory actively shared by multiple callers just to test a hypothesis; isolate experimental configurations cleanly.

## 8. Experiment 2: L2 Publishing and Invalidation via Mapper

```java
@Test
void committedWriteInvalidatesSharedCache() {
    try (SqlSession a = openSession();
         SqlSession b = openSession()) {
        CacheProbeMapper mapperA = a.getMapper(CacheProbeMapper.class);
        CacheProbeMapper mapperB = b.getMapper(CacheProbeMapper.class);

        UserSnapshot first = mapperA.findShared(1L);
        assertEquals("before", first.getDisplayName());
        assertEquals(1, counter.value());
        a.commit();

        UserSnapshot cached = mapperB.findShared(1L);
        assertEquals("before", cached.getDisplayName());
        assertEquals(1, counter.value());

        assertEquals(1, mapperB.rename(1L, "after"));
        b.commit();

        UserSnapshot fresh = mapperA.findShared(1L);
        assertEquals("after", fresh.getDisplayName());
        assertEquals(Long.valueOf(2L), fresh.getVersion());
        assertEquals(2, counter.value());
        a.commit();
    }
}
```

Observed schedule:

```mermaid
sequenceDiagram
    participant A as Session A
    participant C as Namespace cache
    participant B as Session B
    participant D as Database
    A->>D: findShared, cache miss
    D-->>A: before, version 1
    A->>C: Publish result via session commit
    B->>C: findShared
    C-->>B: before, no new JDBC query
    B->>D: rename to after
    B->>D: Commit
    B->>C: Complete related cache invalidation
    A->>D: findShared after local cache was cleared by prior commit
    D-->>A: after, version 2
```

Two details make this test meaningful:

1. A completes commit after its first read so the result is published to L2 per the transactional cache mechanism.
2. That commit also ends A's local cache scope before A's final read, so stale local cache does not mask L2 invalidation.

`rename` resides in the same cached namespace with `flushCache=true`. B's commit completes the database update and related cache invalidation per MyBatis's lifecycle.

Calling `a.commit()` on a read-only session in this exercise explicitly controls cache lifecycle. Do not interpret this as meaning cache can only be published when a physical COMMIT wrote data; non-rollback session close also plays a role in cache management.

### Variant Omitting Commit After First Read

Remove the first `a.commit()` in a separate test and observe the counter on B's read. A's result is still pending publication, so you should not expect B to certainly use that entry as a completed cache hit.

Checking only that B also sees `before` will miss the difference; the query counter reveals where B actually got the data.

## 9. Experiment 3: Rollback Does Not Publish Updates

```java
@Test
void rolledBackWriteDoesNotPublishNewValue() throws SQLException {
    try (SqlSession a = openSession();
         SqlSession b = openSession()) {
        CacheProbeMapper mapperA = a.getMapper(CacheProbeMapper.class);
        CacheProbeMapper mapperB = b.getMapper(CacheProbeMapper.class);

        assertEquals("before", mapperA.findShared(1L).getDisplayName());
        a.commit();
        assertEquals(1, counter.value());

        assertEquals(1, mapperB.rename(1L, "not-committed"));
        b.rollback();

        assertEquals("before", readNameWithJdbc());
        UserSnapshot observed = mapperA.findShared(1L);
        assertEquals("before", observed.getDisplayName());
        assertEquals(Long.valueOf(1L), observed.getVersion());
        assertEquals(1, counter.value());
    }
}
```

Two independent pieces of evidence:

- Out-of-cache JDBC read confirms the database still holds `before`.
- A can continue using the cache holding the valid version prior to the rolled-back transaction, without needing a new MyBatis query in this test schedule.

If you only asserted that A returned `before`, the test could miss a bug where the database was written improperly while the cache masked the discrepancy. Cross-checking directly avoids that blind spot.

Rollback is also why you should not emit a "data changed" event merely because a mapper update was invoked. External notifications must tie to completed transaction state by design.

## 10. Experiment 4: Direct Writes Do Not Automatically Invalidate L2

In this experiment, B intentionally writes through the session's JDBC connection instead of `mapper.rename`:

```java
@Test
void directJdbcWriteDoesNotInvalidateNamespaceCache()
        throws SQLException {
    try (SqlSession a = openSession();
         SqlSession b = openSession()) {
        CacheProbeMapper mapperA = a.getMapper(CacheProbeMapper.class);

        assertEquals("before", mapperA.findShared(1L).getDisplayName());
        a.commit();
        assertEquals(1, counter.value());

        try (PreparedStatement statement = b.getConnection()
                .prepareStatement(
                    "UPDATE cache_user "
                    + "SET display_name = ?, row_version = row_version + 1 "
                    + "WHERE id = ?")) {
            statement.setString(1, "external");
            statement.setLong(2, 1L);
            assertEquals(1, statement.executeUpdate());
        }
        b.commit(true);

        assertEquals("external", readNameWithJdbc());

        UserSnapshot stale = mapperA.findShared(1L);
        assertEquals("before", stale.getDisplayName());
        assertEquals(Long.valueOf(1L), stale.getVersion());
        assertEquals(1, counter.value());

        a.clearCache();
        assertEquals("before", mapperA.findShared(1L).getDisplayName());
        assertEquals(1, counter.value());

        UserSnapshot direct = mapperA.findLocal(1L);
        assertEquals("external", direct.getDisplayName());
        assertEquals(Long.valueOf(2L), direct.getVersion());
        assertEquals(2, counter.value());
    }
}
```

### Why Use commit(true)?

In this plain MyBatis example, the update was called directly on the JDBC connection, so the session did not record a standard mapper insert/update/delete. `commit(true)` forces connection commit explicitly even though MyBatis did not mark any mapper write dirty.

This is an intentional test-harness detail, not a pattern for calling manual commit on a Spring-managed session.

### What Was Proven

1. The database now has `external` and version 2.
2. `findShared` still returns the stale L2 entry because no mapper write triggered namespace invalidation.
3. `a.clearCache()` does not remove that L2 entry.
4. `findLocal` bypasses L2, and on a fresh JDBC read under `READ_COMMITTED`, reads the current data.

This experiment models a class of problems that also occurs when writers are batch jobs, scripts, direct JDBC, or other applications. MyBatis does not automatically watch table mutations to invalidate dependent caches.

## 11. Reading the Results Table Instead of Just Saying "Cache Works"

| Scenario | Observed data | Did MyBatis queries increase? | Conclusion in experiment |
|---|---|---|---|
| A repeats `findLocal` before clear | Old | No | Local cache was reused |
| A clears L1 then `findLocal` | New committed | Yes | Fresh JDBC read saw the update |
| B `findShared` after A publishes cache | Same value | No | Shared across sessions via L2 |
| A reads after B's mapper write commits | New | Yes | Related entry was invalidated |
| B writes then rolls back | Old valid value | No increase on A's L2 read | Rolled-back update was not published |
| B direct JDBC commits | New DB, stale L2 | No increase on `findShared` | Writer bypassed mapper invalidation |

Absolute numbers in the test depend on the specific fixture and single record. If you add diagnostic statements or queries passing through MyBatis, update how the counter is read rather than dropping assertions just to keep tests green.

## 12. What Changes with Other Namespaces or Multiple Instances?

This exercise puts reads and writes in the same namespace to verify basic mechanics. If splitting writers into a different mapper:

- Do not assume the reader's cache clears automatically just because two mappers touch the same table.
- `cache-ref` can be used when namespaces need to share a cache scope within the same configuration.
- All query dependencies, including joined tables, must be accounted for.

With the default in-memory cache, separate application instances have separate memory. Two `SqlSession`s from one factory do not represent two JVMs. Verifying cross-instance invalidation requires a deployment experiment or cache provider scoped accordingly.

Never generalize "two sessions saw it correctly" into "the whole cluster sees it correctly".

## 13. Limits of Sequential Execution Schedules

These tests intentionally serialize execution to isolate mechanisms. They do not prove strict freshness under every concurrent schedule.

A scenario requiring separate testing:

```text
Reader reads old value without completing cache publication yet.
Writer updates, commits, and invalidates.
Stale reader completes afterward and may store the previously read result into cache.
```

Additionally, isolation levels, replicas, cache providers, and session close timing can alter observed results.

If the product requires read-your-writes or strict freshness, define the exact guarantee boundary and design accordingly. The tests here are evidence for specific schedules, not a proof of strong system-wide consistency.

To test concurrent schedules, use test synchronization barriers to control when the reader read, when the writer committed, and when sessions complete. Never just add `sleep` calls and hope threads interleave in the desired order.

## 14. Porting the Exercise to Spring Boot

With `SqlSessionTemplate`, Spring typically binds a session to the current transaction. Two mapper references inside one transaction do not automatically act as two independent sessions like A and B in this exercise.

To reproduce properly:

- Create independent transaction scopes and verify actual sessions/datasources.
- Do not use a single test transaction to simulate two concurrent transactions.
- Never call commit or close manually on a Spring-managed template.
- Check isolation level and caching on the actual factory.

You can keep the plain MyBatis tests to understand the mechanics, then add integration tests confirming how the Spring application manages the corresponding lifecycle.

## 15. Completion Criteria for the Exercise

From assertions and counters, you should be able to explain:

1. Why `useCache=false` can still return local cache results.
2. Why B committing does not automatically clear A's local cache.
3. Why session lifecycle must be controlled when testing L2.
4. Why `clearCache()` cannot fix a stale L2 entry.
5. Why mapper writes and direct JDBC writes have different invalidation effects.
6. Why rollback, isolation level, and read source belong in the conclusion.

The goal of this exercise is not just a passing test, but an explainable read/write schedule: which layer supplied each value, which transaction completed, and when a query actually hit JDBC. That verification habit helps distinguish stale cache from uncommitted data or database snapshots in real MyBatis applications.
