# Testing Cross-Session Caching with Data Updates

A test calling a Mapper twice inside the same `SqlSession` does not prove second-level caching works. A test updating and then reading in the same session also does not prove other sessions see the new data.

MyBatis caching must be tested together with session lifecycle, commit/rollback, namespaces, and how data is updated. Returning the right value is not enough to prove a cache hit; seeing fewer queries is also not enough to prove data is not stale. Tests must verify both data correctness and the database access path.

## 1. Distinguish the two cache layers before designing scenarios

| Aspect | Local cache | Second-level cache |
|---|---|---|
| Scope | Executor/session per configuration | Cache configured per namespace or shared via `cache-ref` |
| Typical scenario | Same session re-runs the same query | Another session reads a published result |
| Key factors | `localCacheScope`, clear/commit/rollback, query key | `cacheEnabled`, `useCache`, `flushCache`, transaction cache, namespace |
| Test calling twice in one session | Likely hitting local cache | Does not prove cross-session caching |

`useCache=false` on SELECT relates primarily to the second-level cache; it is not equivalent to eliminating all local caching. A long-lived session can still hold results in its local cache depending on settings.

Second-level cache does not automatically track every table appearing in SQL. An UPDATE in another namespace or outside MyBatis may not invalidate read caches the way the application expects.

## 2. Define configuration and data model for tests

Example table:

```sql
CREATE TABLE price (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    amount NUMERIC(19, 2) NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);
```

Initial data:

```text
tenant_id = 7
id        = 10
amount    = 100.00
version   = 0
```

Mapper:

```java
package com.example.price;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface PriceMapper {
    PriceRow findById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );

    PriceRow findLocalOnly(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );

    int setAmount(
        @Param("tenantId") long tenantId,
        @Param("id") long id,
        @Param("amount") BigDecimal amount
    );
}
```

XML:

```xml
<mapper namespace="com.example.price.PriceMapper">
  <cache eviction="LRU" size="128" readOnly="false"/>

  <resultMap id="price" type="com.example.price.PriceRow">
    <id property="tenantId" column="tenant_id"/>
    <id property="id" column="id"/>
    <result property="amount" column="amount"/>
    <result property="version" column="version"/>
  </resultMap>

  <sql id="findSql">
    SELECT tenant_id, id, amount, version
    FROM price
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
  </sql>

  <select id="findById" resultMap="price"
          useCache="true" flushCache="false">
    <include refid="findSql"/>
  </select>

  <select id="findLocalOnly" resultMap="price"
          useCache="false" flushCache="false">
    <include refid="findSql"/>
  </select>

  <update id="setAmount" flushCache="true">
    UPDATE price
    SET amount = #{amount, jdbcType=NUMERIC},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
  </update>
</mapper>
```

`PriceRow` is a JavaBean with the properties above and implements `Serializable`, including serializable nested data. This matches a read/write cache selected via `readOnly="false"` in the example.

If using `readOnly="true"`, object sharing carries a different contract; the application must safely handle shared instances. Do not flip settings just to dodge a serialization error without evaluating mutation safety.

Test configuration explicitly sets `cacheEnabled=true`, `localCacheScope=SESSION`, with no expiration or external cache adapter altering expectations. Tests run against an isolated database fixture with no outer Spring transaction merging sessions accidentally.

## 3. Observe real SQL instead of inferring from values

If both a database read and a cache read return `100.00`, value assertions cannot tell the two paths apart.

You need a query probe at the JDBC/datasource layer or an equivalent test hook to count real `price` SELECT statements. This probe is a project-configured test tool, not a built-in query-counting API on `SqlSession`.

Example fixture helpers:

```java
private PriceRow readAndCommit(long tenantId, long id) {
    try (SqlSession session = factory.openSession(false)) {
        PriceRow row = session.getMapper(PriceMapper.class)
            .findById(tenantId, id);
        session.commit();
        return row;
    }
}
```

```java
private void clearPriceCache() {
    Cache cache = factory.getConfiguration()
        .getCache(PriceMapper.class.getName());
    if (cache == null) {
        throw new IllegalStateException("Price cache is not configured");
    }
    cache.clear();
}
```

These helpers use `org.apache.ibatis.session.SqlSession` and `org.apache.ibatis.cache.Cache`. Direct clearing here isolates fixtures; it is not a recommended production invalidation strategy per request.

Before each scenario:

1. No old sessions have pending cache entries waiting to publish.
2. Reset the database to initial data and commit the fixture.
3. Clear the namespace cache under test.
4. Reset the probe after setup statements.

If tests share a factory/cache and run in parallel, one test can wipe another test's cache. Isolate or order execution scopes accordingly.

## 4. First scenario: cross-session read after commit

```text
Session A: SELECT -> database, receives 100.00
Session A: commit
Session B: SELECT same statement and parameters -> receives 100.00 from cache
```

Illustrative test, where `probe` is the JDBC SELECT counter fixture:

```java
@Test
void sharesACommittedReadAcrossDifferentSessions() {
    clearPriceCache();
    probe.reset();

    PriceRow first = readAndCommit(7L, 10L);
    PriceRow second = readAndCommit(7L, 10L);

    assertEquals(
        0,
        new BigDecimal("100.00").compareTo(first.getAmount())
    );
    assertEquals(
        0,
        new BigDecimal("100.00").compareTo(second.getAmount())
    );
    assertEquals(1, probe.priceSelectCount());
}
```

The prerequisite to claim second-level caching was tested is that A and B are genuinely two separate sessions/connections per configuration, not two variables pointing to the same Spring transaction-bound session.

Do not use `assertSame(first, second)` as the criterion for a cache hit. Read/write caches can return deserialized copies; equal data does not imply identical object references.

## 5. Cache publication follows transaction boundaries

Under standard transactional caching, a newly read result is not simply pushed into the shared cache at arbitrary times. Scenario to test:

```text
A reads 100.00 without completing yet.
B is another session running the same query.
B still hits SELECT if no published cache entry exists from another source.
A commits.
C runs the same query and can reuse the entry published by A.
```

To avoid interfering with the scenario, B can call `rollback(true)` to discard B's own pending cache entry after checking.

A common pitfall is closing session A before observing B. A read-only session can finalize cache work on normal close per MyBatis mechanics. Thus, "the test didn't call commit" does not prove the cache remained unpublished if the test called close.

To test a specific boundary, keep the session open and sequence operations explicitly. Never use sleep to guess when the cache updated.

## 6. Committed UPDATE must be checked from a fresh read session

Sequential flow, with no stale reader waiting to publish:

```mermaid
sequenceDiagram
    participant A as Session A read
    participant C as Namespace cache
    participant B as Session B write
    participant D as Fresh Session C read
    participant DB as Database
    A->>DB: SELECT 100.00
    A->>C: Commit read result
    B->>DB: UPDATE 125.50, version + 1
    B->>C: Commit invalidation
    D->>C: Lookup after B commits
    C-->>D: Miss
    D->>DB: SELECT 125.50
```

In the diagram, the final read must be a fresh session; never reuse an old session's local cache.

Test:

```java
@Test
void refreshesTheNamespaceCacheAfterACommittedUpdate() {
    clearPriceCache();
    probe.reset();

    readAndCommit(7L, 10L); // Warm cache: 100.00

    try (SqlSession writer = factory.openSession(false)) {
        int affected = writer.getMapper(PriceMapper.class)
            .setAmount(7L, 10L, new BigDecimal("125.50"));
        assertEquals(1, affected);
        writer.commit();
    }

    PriceRow fresh = readAndCommit(7L, 10L);
    PriceRow cachedAgain = readAndCommit(7L, 10L);

    assertEquals(0, new BigDecimal("125.50").compareTo(fresh.getAmount()));
    assertEquals(Long.valueOf(1L), fresh.getVersion());
    assertEquals(
        0,
        new BigDecimal("125.50").compareTo(cachedAgain.getAmount())
    );
    assertEquals(2, probe.priceSelectCount());
}
```

The probe counts only matching SELECTs, excluding UPDATEs, commits, or connection initialization statements. This scenario proves that after commit, a fresh database read occurs, and the updated result can then be cached again.

Default namespace invalidation is not per-row invalidation. Updating one ID can evict other cached entries in the same scope. Do not expect unrelated keys to stay cache hits when the active design flushes the entire namespace cache.

## 7. Rolled-back writes must never publish uncommitted data

Scenario:

```text
A reads and commits 100.00 into cache.
B UPDATEs to 999.00 then rolls back.
C reads from a new session.
```

C must receive the committed `100.00`, not `999.00`. Under the transactional cache configuration in this example, B's pending invalidation is also handled on rollback; tests can inspect SELECT counts to verify whether the prior cached entry is preserved per contract.

```java
try (SqlSession writer = factory.openSession(false)) {
    writer.getMapper(PriceMapper.class)
        .setAmount(7L, 10L, new BigDecimal("999.00"));
    writer.rollback(true);
}
```

Confirm actual database contents via an independent connection or uncached read path alongside checking Mapper return values.

With BATCH, the UPDATE might not even have been sent to JDBC at the mapper call site. A batch rollback test should specify whether it tests discarding un-flushed statements or rolling back flushed statements; both matter, yet differ.

## 8. Read-only session rollback must be structured explicitly in tests

Do not assume every zero-argument `rollback()` will always discard pending cache entries on a SELECT-only session across all session-management modes.

In standard MyBatis execution paths, mandatory rollback also depends on commit/rollback-required state. When a plain-MyBatis scenario definitely needs a forced rollback, use the flag API:

```java
try (SqlSession reader = factory.openSession(false)) {
    reader.getMapper(PriceMapper.class).findById(7L, 10L);
    reader.rollback(true);
}
```

Afterward, a fresh session must read from the database if no other source warmed the cache. This tests discarding a pending read, unlike testing rollback after an UPDATE that already dirtied the session.

When Spring manages sessions, do not call manual commit/rollback on an abstraction that forbids it. Use real integration transaction boundaries and verify corresponding outcomes.

## 9. Updates outside MyBatis do not automatically notify the cache

An important scenario to test:

```text
1. MyBatis reads and commits 100.00 into cache.
2. Direct JDBC or another application updates database to 125.50, commits.
3. MyBatis opens a new session and reads the same key.
```

Without an extra invalidation mechanism, step 3 can still return `100.00`. Opening a new session does not bypass a stale second-level cache.

Tests can use this scenario to document the limits of the current setup. If business rules require seeing fresh writes, adopt an appropriate strategy:

- Do not cache data modified by multiple writers without synchronized invalidation.
- Provide reliable invalidation across writers.
- Pick acceptable staleness and expiration, then verify that contract.
- Use a versioned cache design or appropriate consistency model when needed.

Clearing cache manually in a test and then observing the new value only proves the cache had hidden stale data; it does not prove the real application has working invalidation.

Updating directly inside an uncommitted test transaction also does not simulate an external writer publishing data. Control fixture commits or use an independent writer.

## 10. Two namespaces on the same table do not share invalidation by default

Example:

```text
PriceQueryMapper
    SELECT from price, cached.

PriceCommandMapper
    UPDATE price, different namespace.
```

An UPDATE in the command mapper is not automatically inferred to clear every cache selecting from `price`.

One option when sharing cache scope is configuring the writer namespace:

```xml
<cache-ref namespace="com.example.price.PriceQueryMapper"/>
```

and ensuring write statements declare matching flush behavior. Another option is disabling second-level cache on that read path or coordinating invalidation intentionally elsewhere.

A regression test needs:

1. Warm cache via query mapper, commit.
2. Update via command mapper, commit.
3. Read via fresh session and query mapper.
4. Verify updated value and expected SQL miss/hit counts.

Without step 2 going through the actual command namespace, testing a single mapper misses split-namespace bugs.

Sharing caches also widens invalidation boundaries; do not slap `cache-ref` across modules just to avoid clarifying data ownership.

## 11. Local cache and isolation can preserve stale data differently

To test local cache in isolation, use `findLocalOnly` with `useCache=false`:

```text
A reads via findLocalOnly and keeps session open.
B updates in another session and commits.
A re-runs the same statement and parameters.
```

With `localCacheScope=SESSION`, A can receive its stale local result without re-running SELECT. B's commit does not reach into session A to clear A's local cache.

After `A.clearCache()`, A must hit the database on re-read. Still, returned data depends on isolation level: inside a repeatable-snapshot transaction, a fresh query can still observe the older snapshot even after a MyBatis cache miss.

To tell the two causes apart, explicitly set scenario isolation—such as READ COMMITTED when testing visibility—and count JDBC SQL statements. Never conclude every stale value means broken cache invalidation.

`localCacheScope=STATEMENT` limits retention across statements, yet does not solve second-level caching or database snapshots.

## 12. Test a stale reader publishing after a newer writer

The sequential UPDATE scenario above does not cover all concurrency interleavings. Consider an important case:

```text
A reads 100.00 on a cache miss, before finishing cache work.
B updates to 125.50 and commits, running configured invalidation.
A completes after B and publishes the older value it read earlier.
C reads from a fresh session.
```

With ordinary caches lacking version checks on pending entries, stale data from A can re-enter the cache after B's invalidation. Thus, simple sequential read-after-write tests do not prove strong consistency against concurrent readers.

Control ordering via sessions and explicit synchronization points. Never use `Thread.sleep()` hoping A or B reached a particular point.

Test expectations should follow product requirements:

- If a staleness window is acceptable, document and verify that bound.
- If fresh data after every commit is a strict contract, evaluate whether the current cache meets it.
- If adding versions, coordination, or removing cache from this path, re-verify the design after changing it.

Do not treat MyBatis second-level cache as a global transaction synchronization layer across all writers in a system.

## 13. Cache keys must distinguish context affecting results

Alongside updating the same ID, test:

- Two tenants with the same local ID.
- Two different filter parameter sets.
- Two pages or sort orders when they alter SQL/results.
- Two actors with different permission scopes when queries depend on permissions.
- Different final SQL produced by plugins or routing.

For example, `tenantId` must appear in the query and cache identity along the active processing path. Keeping tenant only in a `ThreadLocal` applied too late may not suffice.

Revoking permissions is also a data update affecting cache validity. Same actor/tenant/ID does not mean a permission decision stays valid forever. Test invalidation or non-caching policies on paths with strict permission freshness requirements.

## 14. Spring tests must establish genuinely independent transactions

An outer `@Transactional` on a test class can make multiple `SqlSessionTemplate` calls share the same transaction-bound session/connection. Then "reader A" and "reader B" in code might not be two independent sessions as the test claims.

Options include:

- Testing plain MyBatis directly using a factory with JDBC transactions and no outer Spring transaction.
- Spring integration tests using explicitly configured separate transaction boundaries, then verifying sessions/connections match intent.
- Concurrency tests using controlled worker tasks and synchronization points when multiple transactions must overlap.

Even when opening two `SqlSession`s manually, check whether the transaction factory and datasource cause them to share a Spring-managed connection. Distinct variable names are not proof of transaction independence.

Never let a default post-test transaction rollback hide the fact that data or cache was never committed at the step the scenario claims committed.

## 15. Minimum matrix to consider

| Scenario | Values to verify | Execution path to observe |
|---|---|---|
| Two reads in same session | Right data | Local hit per configuration |
| Two sessions reading after commit | Right data | Second-level hit, fewer JDBC SELECTs |
| Unpublished read | Another session skips pending entry | Real SELECT when cache was previously empty |
| Committed UPDATE | Fresh reader sees new value in sequential flow | Invalidation then miss/hit accordingly |
| Rolled-back UPDATE | Uncommitted value never leaks | Cache/database match rollback contract |
| Forced reader rollback | Pending read does not become shared entry | Next reader runs SELECT if no other cache source |
| Non-MyBatis writer | Freshness matches designed policy | Invalidation or cache limit proved |
| Split read/write namespaces | No out-of-contract stale reads | `cache-ref` or matching mechanism |
| Stale reader finishes late | Matches declared consistency requirement | Publication and invalidation ordering |
| Different tenant/permission/page | Never reuses wrong result | Cache key distinguishes properly |

Not every module needs the entire matrix. Pick cases matching how data is written, sensitivity to stale reads, and active cache configuration.

A good cache test specifies session, transaction, committed data, namespace scope, and JDBC SQL count. When those factors are controlled, a passing result proves concrete facts about cross-session caching instead of showing two Mapper calls happened to return the same value.