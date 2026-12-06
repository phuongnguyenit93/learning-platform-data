# Verifying Caching Under Concurrent Sessions or Multiple Processes

A query returning quickly or showing no SQL on a second call is insufficient to conclude that MyBatis's second-level cache works properly. Both calls may be using the same `SqlSession`, data may come from the local cache, or the test may never have committed the cache-warming transaction.

With multiple sessions or multiple processes, verify both sides: whether caching reduces database hits as expected, and whether data after updates complies with the chosen consistency policy. A trustworthy verification suite must simultaneously observe session boundaries, JDBC execution counts, commit timing, and the version of returned data.

## 1. Precisely Identify the Scopes to Verify

| Scope | What Can Be Shared in Standard Config | What Not to Assume |
|---|---|---|
| Two calls in the same `SqlSession` | Local cache; possibly second-level cache outside | Do not assume the second call is a second-level hit |
| Two `SqlSession` instances from the same factory | Can share the namespace's second-level cache | Do not share local caches |
| Two independent `SqlSessionFactory` instances | Typically have separate caches per factory config | Do not assume shared caching merely because they are in the same JVM |
| Two application processes | Same database if configured that way | Default second-level cache does not become a distributed cache |
| Two machines or two containers | Can access the same database | No cross-machine invalidation merely from declaring `<cache/>` |

With MyBatis's standard in-memory cache, practical scope is tied to the cache object created in one factory's configuration. Two sessions in the same application can share it, whereas another JVM cannot see that in-memory map.

A custom cache or external cache integration can alter scope. Verification must then be grounded in the actual implementation rather than inferred from the name “second-level cache.”

## 2. Design a Dataset That Makes Stale Data Easy to Detect

Comparing query timings alone is easily skewed by connection pools, drivers, execution plans, or DBMS caches. Use a record with an explicitly incrementing version field.

Illustrative schema:

```sql
CREATE TABLE cache_probe (
    id BIGINT PRIMARY KEY,
    label VARCHAR(100) NOT NULL,
    version BIGINT NOT NULL
);

INSERT INTO cache_probe (id, label, version)
VALUES (91001, 'initial', 1);
```

Each test run should use its own `id` or an isolated fixture set. When updating, change both `label` and `version`:

```sql
UPDATE cache_probe
SET label = 'updated', version = version + 1
WHERE id = 91001;
```

The `version` field distinguishes:

- A result cached at version 1.
- Committed data at version 2.
- Whether a new read actually observes version 2.

Do not rely on low-resolution timestamps as sole proof, because two operations can receive the same timestamp value.

## 3. Create Two Read Paths for Cross-Checking

A test mapper should have one statement allowed to use the second-level cache and one statement bypassing the second-level cache:

```java
public interface CacheProbeMapper {
    ProbeRow findCached(long id);
    ProbeRow findDb(long id);

    int update(@org.apache.ibatis.annotations.Param("id") long id,
               @org.apache.ibatis.annotations.Param("label") String label);
}
```

`ProbeRow` is a DTO mapping `id`, `label`, and `version` and implementing `Serializable` when using the default read/write cache.

```xml
<mapper namespace="com.example.persistence.CacheProbeMapper">
    <cache readOnly="false"/>

    <select id="findCached"
            resultType="com.example.model.ProbeRow"
            useCache="true"
            flushCache="false">
        SELECT id, label, version
        FROM cache_probe
        WHERE id = #{id}
    </select>

    <select id="findDb"
            resultType="com.example.model.ProbeRow"
            useCache="false"
            flushCache="false">
        SELECT id, label, version
        FROM cache_probe
        WHERE id = #{id}
    </select>

    <update id="update" flushCache="true">
        UPDATE cache_probe
        SET label = #{label}, version = version + 1
        WHERE id = #{id}
    </update>
</mapper>
```

`findDb` does not guarantee every call reaches the database, because `useCache=false` does not disable the local cache. To use it as a baseline comparison path, call it once in a **new session**, or clear the local cache before calling it.

Two statements with different IDs have different cache keys. Account for this when interpreting results: calling `findCached` then `findDb` does not repeat the exact same local cache key.

## 4. Measure JDBC Execution, Not Just Mapper Call Counts

Have at least three observation sources:

| Source | What Can It Prove? |
|---|---|
| SQL execution counter at JDBC or datasource proxy | How many SELECT/UPDATE calls were actually sent for execution |
| Returned `version` value | Which version of data is being observed |
| Session, transaction, and process traces | Whether operations actually separated sessions and occurred in the right order |

Counting mapper method invocations does not prove SQL ran: mappers are still called when MyBatis serves results from cache.

Similarly, counting only `prepareStatement()` may misrepresent execution count since statements can be reused. Counters should observe actual JDBC execution calls like `executeQuery()` or `execute()`, and separate test SELECTs from initialization statements, connection checks, or background queries.

You can combine SQL logging with a datasource observer layer in integration tests. If using cache hit statistics, know which cache layer and timing they measure; a high hit ratio does not prove data is still fresh.

To keep logs readable, attach these fields to each event:

```text
runId, processId, factoryId, sessionLabel, stage,
statementId, rowId, observedVersion, jdbcSelectCount
```

Session labels assigned by the test must correspond to actual `openSession()` calls, not merely variable names or service method names.

## 5. Verify Local Cache Before Verifying Second-Level Cache

Use `findDb` with `useCache=false`, the same session, and the same parameter:

```java
try (org.apache.ibatis.session.SqlSession session =
         factory.openSession(false)) {
    CacheProbeMapper mapper = session.getMapper(CacheProbeMapper.class);

    ProbeRow first = mapper.findDb(91001L);
    ProbeRow second = mapper.findDb(91001L);

    session.commit();
}
```

With `localCacheScope=SESSION`, no intervening cache clear, and no behavior-altering plugin, the two calls can generate only one JDBC SELECT.

Continue checking:

```java
try (org.apache.ibatis.session.SqlSession session =
         factory.openSession(false)) {
    CacheProbeMapper mapper = session.getMapper(CacheProbeMapper.class);

    ProbeRow first = mapper.findDb(91001L);
    session.clearCache();
    ProbeRow second = mapper.findDb(91001L);

    session.commit();
}
```

The read after `clearCache()` must not use the old local cache entry, so on this read path it must execute SQL again. The data value may remain identical because the database did not change or due to isolation, yet the JDBC execution count shows the local cache was bypassed.

Without establishing this baseline step, multi-session tests easily misattribute a local hit as a second-level hit.

## 6. Proving Second-Level Cache Across Two Separate Sessions

A minimal test must close session A before reading via session B, while completing A in a way that explicitly publishes cache results.

```java
try (org.apache.ibatis.session.SqlSession sessionA =
         factory.openSession(false)) {
    ProbeRow row = sessionA.getMapper(CacheProbeMapper.class)
                           .findCached(91001L);
    sessionA.commit();
}

try (org.apache.ibatis.session.SqlSession sessionB =
         factory.openSession(false)) {
    ProbeRow row = sessionB.getMapper(CacheProbeMapper.class)
                           .findCached(91001L);
    sessionB.commit();
}
```

Expectations when the cache initially lacks the target key:

| Step | Additional JDBC SELECTs | Expected Version |
|---|---:|---:|
| A reads, commits, and closes | 1 | 1 |
| B reads same statement and parameters | 0 | 1 |

If B executes no SELECT and does not reuse session A, that is stronger evidence for a second-level cache hit.

If B still runs SQL, check in order:

- Does the namespace have a cache, or only `useCache=true`?
- Is caching disabled in global configuration?
- Do both sessions share the same factory and cache configuration?
- Are statement, actual SQL, parameters, and pagination identical?
- Did A properly complete its transaction/session?
- Did any `flushCache=true` statement, expiration, or eviction occur in between?
- Did the DTO hit a serialization error when publishing cache?

Do not expand testing to multiple processes before confirming this two-session case.

## 7. Verifying Invalidation After UPDATE in the Same Factory

After warming the cache at version 1:

```java
try (org.apache.ibatis.session.SqlSession writer =
         factory.openSession(false)) {
    int changed = writer.getMapper(CacheProbeMapper.class)
                        .update(91001L, "updated-by-writer");
    if (changed != 1) {
        throw new IllegalStateException("Fixture is no longer valid");
    }
    writer.commit();
}

try (org.apache.ibatis.session.SqlSession reader =
         factory.openSession(false)) {
    ProbeRow row = reader.getMapper(CacheProbeMapper.class)
                         .findCached(91001L);
    // Verify row.getVersion() == 2L.
    reader.commit();
}
```

Expectations for the example setup:

1. DML goes through a mapper in the same cache namespace and requests cache flush.
2. Writer commits data and applies invalidation per transactional mechanics.
3. New reader does not receive the stale version 1 cache entry.
4. Reader executes SELECT to fetch version 2 if no other actor already warmed the cache with matching fresh data.

Keep the test environment isolated to assert exact SELECT counts. If another worker already read and cached version 2 before the reader, the reader can see right data without sending SQL itself.

An additional test should execute update then roll back, then check data from a new session. That prevents assuming every write mapper call commits or broadcasts global invalidation immediately upon returning.

## 8. A Live Session Can Retain Local Cache Even After Another Session Writes

This is a different case from the new reader in the previous section.

```text
A: opens session, findDb(id) -> version 1
B: opens another session, UPDATE -> COMMIT version 2
A: findDb(id) again -> can still be version 1 from local cache
```

Here `findDb` is used to skip the second-level cache. Session A does not automatically receive local cache clear requests from B.

To verify, keep A open, let B update and commit, then observe:

| Action by A | Can New SQL Be Sent? | Guaranteed to See Version 2? |
|---|---|---|
| Repeat same query while local cache stays | Possibly not | No |
| Call `clearCache()` then query | Yes, on a path skipping second-level cache | Still depends on isolation |
| Close A, open new transaction/session, read bypassing second-level cache | Yes | Depends on new transaction visibility and connection path |

To assert “must see version 2 after clear,” the test must pick an isolation level with matching visibility—for example, controlling `READ_COMMITTED` per the test database—and ensure B committed before A re-read.

Do not impose the same expectation on a transaction using a stable snapshot. There, even when SELECT re-executes, the database can return the old version per isolation. That is not proof the local cache failed to clear.

## 9. Same JVM but Different Factories Also Need Separate Checks

An application can inadvertently create two `SqlSessionFactory` instances, e.g., due to multiple datasource setups or initializing infrastructure in two contexts.

Experiment:

```text
Factory F1: session A reads and warms cache version 1
Factory F2: session B updates and commits version 2
Factory F1: new session C reads same key
```

If F1 and F2 create independent standard caches, invalidation in F2 does not clear F1's cache map. Session C can receive version 1 from F1's cache.

This shows “same process” is not enough; you must know whether they share the exact same cache object. Comparing JDBC URLs alone does not solve it, because URLs describe data storage rather than proving in-memory caches are shared.

If the system intentionally uses multiple factories, verify consistency under that topology before enabling caching on cross-updated data.

## 10. Two-Process Scenario with Default Cache

Suppose P and Q are two JVMs using the same database/schema and same mapper XML with `<cache/>`, without an external cache or cross-process invalidation mechanism.

```mermaid
sequenceDiagram
    participant P as Process P
    participant PC as Cache in P
    participant DB as Database
    participant Q as Process Q
    P->>DB: SELECT version 1
    P->>PC: publish cache version 1
    Q->>DB: UPDATE and COMMIT version 2
    Note over PC: Q does not directly clear P's cache map
    P->>PC: new session reads same key
    PC-->>P: version 1 may still remain
    P->>DB: new session reads via cache-bypassing path
    DB-->>P: version 2
```

Controlled execution scenario:

1. Prepare version 1 data and start P/Q with defined initial caches.
2. P reads `findCached`, commits, and confirms cache warming.
3. Q updates the same record, commits, and signals completion.
4. P opens a **new session**, calls `findCached`, and records the value plus JDBC SELECT count.
5. P opens another new session and calls `findDb` once for direct comparison.

With standard cache still holding the stale entry, an illustrative result:

| Process | Stage | Observed Version | Additional JDBC SELECTs |
|---|---|---:|---:|
| P | Warm cache | 1 | 1 |
| Q | Commit update | 2 in DB | 0 SELECTs for the UPDATE itself |
| P | Cached read via new session | 1 | 0 |
| P | Cache-bypassing baseline read via new session | 2 | 1 |

This proves P's cache is unsynchronized, not stale session local cache, because the re-read used a new session.

Restarting P empties its in-memory cache and causes subsequent reads to receive version 2. That is only a diagnostic comparison, not an operational invalidation policy.

## 11. Coordinating Order with Signals, Avoiding Sleep-Based Waits

A concurrency test needs an explicit ordering relationship:

```text
P committed warming read
    -> Q is allowed to update
Q committed update
    -> P is allowed to re-read
```

Within one JVM, use `CountDownLatch`, barriers, or futures to coordinate. Each task must open its own session:

```java
var warmed = new java.util.concurrent.CountDownLatch(1);
var updated = new java.util.concurrent.CountDownLatch(1);

// Reader task:
// 1. Open own session, read, commit, close.
// 2. warmed.countDown().
// 3. Await updated with a finite timeout.
// 4. Open new session, read again, and record result.

// Writer task:
// 1. Await warmed with a finite timeout.
// 2. Open own session, update, commit, close.
// 3. updated.countDown().
```

The code above is a coordination sketch, not a full test suite. Real tests must propagate exceptions from tasks back to the test thread, set timeouts, and release resources if a task fails to avoid hanging indefinitely.

Across two processes, use a test orchestrator via process stdin/stdout or a dedicated signaling channel. The condition is that the “updated” signal is emitted only after the commit call has completed successfully.

Do not use a fixed `sleep` duration assuming another transaction has finished. It both slows tests down and causes flaky results under machine load.

Do not share a manual `SqlSession` across multiple threads. `SqlSessionTemplate` can be shared as a bean, yet it manages sessions per Spring context; that does not automatically make threads share a session or a transaction.

## 12. Verifying External Shared Caches with the Same Criteria

If the application uses a custom or distributed cache, repeat the P/Q scenario rather than assuming sharing a backend guarantees consistency.

Verify:

- Do P and Q actually use the exact same key/cache namespace?
- Does Q's UPDATE emit invalidation for the exact data region P reads?
- Is invalidation applied before or after commit, and what happens on rollback?
- Does a local cache sit in front of the shared cache causing P to keep stale data?
- If a process crashes between database commit and cache sync, how does the system recover?
- When two read/write transactions overlap, can stale data be reloaded into cache after invalidation?
- Can instances running different DTO versions or serialization formats read the values?

TTL can cap how long stale entries survive per config, yet does not provide immediate post-commit read freshness guarantees. If the system tolerates a data lag window, express that lag as a measurable test criterion.

A shared backend also does not make MyBatis understand table relationships. Write and read mappers still need alignment with the right invalidation policy; `cache-ref` only applies within configured cache structures, not as a parser of all SQL dependencies.

## 13. Checking Non-MyBatis Sources of Stale Data

When results mismatch expectations, isolate each cause:

| Observation | Where to Check |
|---|---|
| No JDBC SQL on subsequent read | Local cache, second-level cache, or external application cache |
| SQL ran yet old value still seen in live transaction | Isolation, snapshot, writer commit timing |
| New session bypassing cache still sees old data | Writer uncommitted, wrong database/schema, lagging read replica, datasource routing |
| Only one instance sees old data | Per-instance cache or differing config across processes |
| DB updated right yet read namespace not invalidated | Different mapper's cache, DML `flushCache=false`, writes outside MyBatis |
| Mutating DTO in one request alters another despite unchanged DB | Shared reference in `readOnly=true` cache or another cache |
| Test intermittently passes and fails | Missing explicit commit ordering, shared fixtures, background tasks, or bad timeouts |

Cross-check database/schema, datasource resources, and actual read/write roles of each process. Similar configuration names do not prove they access the same data.

## 14. Specifics When Testing in Spring

In a Spring transaction, multiple mapper calls using the same factory can reuse a single session bound to the transaction. Therefore:

```java
@org.springframework.transaction.annotation.Transactional
public void verify() {
    readerA.read(id);
    readerB.read(id);
}
```

Two different services do not guarantee two different sessions. If inner methods both use `REQUIRED`, they can join the outer transaction.

When testing multiple transactions:

- Call transactional beans through proper proxies.
- Avoid self-invocation that loses intended transaction boundaries.
- Let the first call genuinely finish before calling the read in a new transaction.
- If using `REQUIRES_NEW`, understand it creates an independent transaction and needs a separate connection while the outer one is suspended.
- Do not rely on `@Async` to propagate transactions from the calling thread.

A test annotated with `@Transactional` typically has an outer transaction that rolls back automatically. That can prevent the “cache-warming” read from committing as imagined or make services share a session. To verify second-level caching, use a test without an outer transaction and invoke services with explicit transaction boundaries, or use test infrastructure to end transactions intentionally.

Do not manually call `commit()`, `rollback()`, or `close()` on `SqlSessionTemplate`. That is the responsibility of the Spring integration mechanism.

## 15. A Verification Matrix to Keep Alongside Configuration

| Test Case | Scope | Expectation to Define Upfront |
|---|---|---|
| Two identical SELECTs in one session | Local cache | Reuse or not per `localCacheScope` |
| Session A warms, B reads | Second-level cache, same factory | Does B hit cache and get right version? |
| Writer commits, new reader reads | Same-factory invalidation | No stale entry if config demands post-write consistency |
| Writer rolls back, new reader reads | Transaction/cache | Uncommitted data is not published as durable |
| Long-lived session A, B writes | Local cache and isolation | Separate result reuse from DB snapshot |
| Two factories in one JVM | Cache scope | Independent or integrated as shared by design? |
| Two JVMs/containers | Process scope | Do lag and invalidation policies meet requirements? |
| Write via JDBC or another service | Non-MyBatis write path | What updates or expires the read cache? |
| Old reader finishes after writer | Concurrency | Is there risk of re-publishing stale data under actual mechanics? |

For each case, record cache config, factory, datasource, isolation, operation order, SQL counts, and observed version. A “PASS” result applies only to the tested conditions and does not substitute for guarantees under all concurrent orderings.

Verifying multi-session and multi-process caching starts with proving they truly are independent sessions or processes. Next, use JDBC traces and data versions to pinpoint where results originate, then measure against the consistency policy your application must deliver.