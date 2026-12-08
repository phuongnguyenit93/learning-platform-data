# Transaction Boundaries Between Redis and Relational Databases

## 1. One Java Method Does Not Equal One Commit Point

Consider a method updating a product:

```java
@Transactional
public void renameProduct(long productId, String name) {
    jdbcTemplate.update(
        "update product set name = ? where id = ?", name, productId
    );
    redisTemplate.opsForValue().set("product:" + productId + ":name", name);
}
```

In source code, both statements sit inside one `@Transactional` method. Yet at least two resource systems are involved: the relational database and Redis. You need to know what the transaction manager actually manages, whether `RedisTemplate` participates in synchronization, and who repairs state if one side commits and the other fails.

Separate these distinct concepts:

- **Database local transaction:** changes belonging to the database and connection managed by the transaction manager.
- **Redis transaction:** commands queued with `MULTI` and executed with `EXEC` within an appropriate Redis scope.
- **Spring transaction synchronization:** callbacks coordinating resources along a managed transaction's lifecycle.
- **Atomic distributed transaction:** all participating resources reaching one unified commit/abort outcome via a supporting protocol.

Enabling a feature in the third category does not automatically grant the fourth.

## 2. What Does a Redis Transaction Guarantee?

A basic Redis transaction:

```redis
MULTI
SET demo:{42}:status ready
INCR demo:{42}:updates
EXEC
```

Commands after `MULTI` are queued; `EXEC` triggers execution. During batch execution, commands from other clients do not interleave with commands in that batch. `DISCARD` drops queued commands; it does not undo commands executed earlier.

`WATCH` provides optimistic change detection on Redis keys. It does not watch a row in a relational database and creates no transactional link with JDBC. See [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).

Key comparison:

| Aspect | Redis `MULTI`/`EXEC` | Relational Database |
|---|---|---|
| Primary scope | Batch of Redis commands within allowed connection and cluster scope | Database resources inside that transaction |
| Execution timing | Commands queue until `EXEC` | DB-dependent; writes usually execute inside transaction prior to commit |
| Reading mid-batch results | Queued commands have no execution result yet | Supports in-transaction reads per DB isolation level |
| Rollback on runtime error | No general rollback of already-executed commands | Handled by transaction engine and error rules |
| Business constraints | Commands/scripts and application-designed checks | Can enforce constraints, locks, and isolation per config |
| Automatically includes other systems | No | A local DB transaction does not include Redis either |

Do not assume from the word "transaction" that every system shares identical undo, isolation, or durability mechanisms. In Cluster deployments, multi-key transactions are also bound by hash-slot rules; a Java annotation does not remove that constraint.

## 3. An Error in a Redis Transaction Does Not Always Mean Zero Commands Ran

Example on test keys:

```redis
SET demo:{42}:counter not-an-integer
MULTI
INCR demo:{42}:counter
SET demo:{42}:flag completed
EXEC
```

`INCR` can fail because the value is not an integer, while the subsequent `SET` still executes. This differs from the "one statement fails, roll back everything" expectation learners often carry over from relational databases.

Distinguish queueing-time errors from execution-time errors. Syntax errors or queueing rejections can cause the whole batch to be rejected; type/value errors at runtime behave differently. Applications must inspect results or driver exceptions rather than treating "called `EXEC`" as proof that every command succeeded.

If the connection drops after sending `EXEC` and before receiving the reply, the client may not know whether the batch ran. Re-sending the entire batch can repeat `INCR`, `XADD`, or other side effects. Idempotency and reconciliation remain essential.

Calling `DISCARD` after a connection error only attempts to clear queued state if any remains; it never revokes an `EXEC` already executed by Redis.

## 4. Default RedisTemplate and `@Transactional`

By default, `RedisTemplate` does not join Spring-managed transactions. A `@Transactional` annotation backed by a JDBC/JPA transaction manager does not roll back Redis writes alongside the database.

To make `RedisTemplate` use Redis transactions bound to an active Spring transaction, enable transaction support on that template:

```java
@Bean("transactionalRedis")
StringRedisTemplate transactionalRedis(RedisConnectionFactory factory) {
    StringRedisTemplate template = new StringRedisTemplate(factory);
    template.setEnableTransactionSupport(true);
    return template;
}
```

This example assumes the application already configured a connection factory and a suitable `PlatformTransactionManager`. Spring Data Redis does not provide a standalone `PlatformTransactionManager` that turns Redis into a JDBC-style transactional database. Rules and caveats are documented in [Spring Data Redis: Redis Transactions](https://docs.spring.io/spring-data/redis/reference/redis/transactions.html).

Enabling this flag does **not** mean:

- It does not create an active transaction just by flipping the flag.
- It does not alter other templates or connections in the application.
- It does not create an XA resource or prepare phase for Redis.
- It does not enable rolling back Redis writes after commands have executed.

Use clear bean names and purposes. A template for frequent cache reads likely should not share the same transaction-queueing policy as a template queueing Redis batches along a transaction lifecycle.

## 5. Two Different Timelines When the Database Rolls Back

### 5.1. Transaction Support Disabled

```text
T1: database transaction begins
T2: UPDATE product in database
T3: Redis SET executes immediately and returns success
T4: business error occurs
T5: database ROLLBACK

Possible outcome: database retains old data, Redis holds new data.
```

An exception occurring after `SET` does not automatically emit a compensating Redis command or restore the previous value. If Redis acts as a cache, the application may have exposed uncommitted data.

### 5.2. Transaction Support Enabled and Participating Properly

```text
T1: database transaction begins
T2: UPDATE product in database
T3: Redis SET is queued on the transaction-bound connection
T4: an error causes the primary transaction to roll back
T5: Redis queue is discarded via synchronization

Queued Redis commands that have not executed are not applied.
```

The second behavior is helpful, yet it only covers rollback *before* the Redis batch runs. It still does not close the window where the database commits successfully and Redis `EXEC` fails afterward.

Also verify whether an exception actually triggers a rollback. Catching an exception and returning normally, or throwing an exception outside configured rollback rules, can yield a different transaction outcome than expected.

## 6. Database Commit and Redis EXEC Remain Separate Commit Points

In Spring Data Redis's synchronization mechanism, the Redis transaction concludes in the `afterCompletion` callback: if the primary status committed, `EXEC` runs; if rolled back or unknown, the queue is discarded accordingly. Inspect [RedisConnectionUtils](https://raw.githubusercontent.com/spring-projects/spring-data-redis/main/src/main/java/org/springframework/data/redis/core/RedisConnectionUtils.java).

A failure window still exists:

```text
Database                         Redis
   │                               │
UPDATE                             MULTI + queue
   │                               │
COMMIT succeeds                    │
   │                               │
   ├── JVM crash / network drop ───┤
   │                               │
New data is durable            EXEC did not run or outcome is unknown
```

You cannot roll back an already-committed database simply because the Redis callback failed. How exceptions are logged or surfaced to callers depends on callback/framework handling; even if the caller sees an error, never assume the database rolled back.

Post-commit and completion callbacks run *after* the primary transaction has already reached its outcome. Spring documents this timing in [TransactionSynchronization](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html).

Reversing the order to commit Redis before the database merely changes which failure window you face: Redis can change while the database rolls back. Two independent commit points never merge into one simply by occurring close together.

## 7. Do Not Rely on Read-Your-Writes from a Redis Queue

When Redis transaction support joins a Spring transaction, writes are queued. Reads classified by Spring as read-only may execute over an unbound connection to obtain immediate replies.

Example:

```java
@Transactional
public String updateAndRead(long id, String newName) {
    transactionalRedis.opsForValue().set("product:" + id + ":name", newName);
    return transactionalRedis.opsForValue().get("product:" + id + ":name");
}
```

Do not expect the result to reliably equal `newName`: the write may not have executed yet. If the key already existed, the read can see the stale value; if absent, it can return missing.

With manual `MULTI`, queued commands likewise lack actual results at call time. `null` values in deferred-response contexts do not always signify cache misses or failed business checks.

If you need to compute from Redis data and update atomically, consider a Lua script or `WATCH`/CAS within Redis. If conditions depend on authoritative relational data, check and mutate relational state inside the database transaction boundary.

## 8. Local Redis Transactions with SessionCallback

When grouping Redis commands onto a single connection, use `SessionCallback`; never stitch together standalone `multi()`/write/`exec()` template calls while ignoring how templates acquire connections.

Example of a standalone manual Redis transaction invoked outside an active Spring transaction:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.RedisOperations;
import org.springframework.data.redis.core.SessionCallback;

import java.time.Duration;
import java.util.List;

List<Object> results = stringRedisTemplate.execute(
    new SessionCallback<List<Object>>() {
        @Override
        @SuppressWarnings({"rawtypes", "unchecked"})
        public List<Object> execute(RedisOperations operations)
                throws DataAccessException {
            try {
                operations.multi();
                operations.opsForValue().set(
                    "demo:tx:{42}:status", "ready", Duration.ofMinutes(5)
                );
                operations.opsForValue().increment("demo:tx:{42}:updates", 1L);
                return operations.exec();
            } catch (RuntimeException original) {
                try {
                    operations.discard();
                } catch (RuntimeException cleanupError) {
                    original.addSuppressed(cleanupError);
                }
                throw original;
            }
        }
    }
);
```

This callback uses raw types at the `SessionCallback` generic boundary, consistent with `StringRedisTemplate` where keys and values are Strings. Keep serializers consistent when reading `EXEC` results.

Both keys share the `{42}` tag for same-slot compatibility in Redis Cluster. Inspect results and exceptions per driver and Spring version; clients may surface batch errors as exceptions rather than solely as error entries inside the returned list.

The cleanup branch attempts to discard the queue on error. If a network drop leaves the connection's transaction state uncertain, ensure the driver/pool evicts or resets the connection rather than returning an ambiguous-state connection to other requests. A successful `DISCARD` also does not prove an earlier `EXEC` never ran.

`SessionCallback` scopes Redis connections across multiple template calls. It does not include JDBC in a transaction merely by running inside the same service.

## 9. Role of Transaction Managers, Proxies, and Threads

An annotation takes effect only when routed through the corresponding transaction infrastructure. Verify:

| Configuration Point | Question |
|---|---|
| Transaction manager | Which JDBC/JPA manager is selected? Are there multiple managers? |
| Entry point | Does the call pass through the Spring proxy? |
| Rollback rules | Does this exception type trigger rollback? |
| Redis template | Is transaction support enabled and is it using the right factory? |
| Threads | Are Redis and JDBC running inside the same transaction context? |
| Propagation | Do independent transactions or savepoints change expectations? |

In normal proxy mode, self-invocation does not start a new transaction merely because the target method carries `@Transactional`. Also never assume a transaction propagates across `@Async`, custom executors, or callbacks on other threads. Guidance on proxies and manager selection is in [Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

`REQUIRES_NEW` starts an independent relational transaction under that manager; it does not bind two systems into a single commit. A database savepoint likewise does not translate into partial undo of a Redis queue or executed Redis commands.

The examples in this lesson follow the imperative model. Reactive transactions use different contexts and managers; never copy ThreadLocal assumptions from imperative templates onto reactive flows and treat them as equivalent.

## 10. When Redis Is a Cache: Wait for Database Commit Before Touching Cache

When the database is the authoritative source, cache contents should reflect committed state. A common pattern updates the database first and invalidates the cache after commit.

### 10.1. Commit-Bound Events

The following example illustrates updating data and publishing an event inside a JDBC transaction. `jdbcTemplate` and the transaction manager must share the same `DataSource` per application configuration.

```java
public record ProductChanged(long productId) {}

@Service
public class ProductService {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public ProductService(JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void rename(long id, String name) {
        int updated = jdbc.update(
            "update product set name = ? where id = ?", name, id
        );
        if (updated != 1) {
            throw new IllegalStateException("Product not found");
        }
        events.publishEvent(new ProductChanged(id));
    }
}
```

A listener:

```java
@Component
public class ProductCacheInvalidator {
    private final StringRedisTemplate cacheRedis;

    public ProductCacheInvalidator(
            @Qualifier("cacheRedis") StringRedisTemplate cacheRedis) {
        this.cacheRedis = cacheRedis;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(ProductChanged event) {
        cacheRedis.delete("product:" + event.productId() + ":name");
    }
}
```

The annotations, event publisher, JDBC template, and Redis template belong to their respective Spring modules. This example assumes `cacheRedis` executes immediately inside the listener rather than being held inside an unexecuted Redis `MULTI`. If the app also uses a transaction-aware template on the same connection factory, check bound resources; simply naming a bean differently or disabling the flag on one template does not create an independent factory or connection.

An `AFTER_COMMIT` listener fires only when a transaction actually commits; by default, when no transaction is active, such listeners do not run unless fallback execution is enabled. See [Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

### 10.2. What After-Commit Listeners Do Not Solve

- The JVM can crash after database commit and before invalidation executes.
- Redis may be unreachable when the listener runs.
- In-memory events do not survive process restarts.
- Post-commit errors cannot roll back committed relational data.
- A concurrent reader refilling the cache can write stale data right after invalidation.

Thus, after-commit listeners improve ordering and prevent caching uncommitted rolled-back data, but they are not durable delivery guarantees for every change.

Do not insert a new database row inside an `AFTER_COMMIT` listener expecting the original transaction to commit it too. If another database write is needed, run it in a new transaction explicitly; better yet, records guaranteed together with the business change should be written before commit in the original transaction.

## 11. Transaction-Aware Caching Differs from Template Transaction Support

Spring Cache can configure `RedisCacheManager` as transaction-aware:

```java
RedisCacheManager manager = RedisCacheManager.builder(connectionFactory)
    .transactionAware()
    .build();
```

This belongs to the cache abstraction. It is not identical to `RedisTemplate.setEnableTransactionSupport(true)` and does not change direct template operations. See [Redis Cache](https://docs.spring.io/spring-data/redis/reference/redis/redis-cache.html).

A transaction-aware cache can defer operations like `put`, `evict`, and `clear` until after a Spring transaction commits successfully. Operations requiring immediate return values such as `putIfAbsent` or `evictIfPresent` have different semantics and are not deferred the same way. Rules are described in [TransactionAwareCacheDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/transaction/TransactionAwareCacheDecorator.html).

You must still handle post-commit Redis failures, crash windows, and cache-fill races. "Transaction-aware" means aware of transaction lifecycle, not that Redis became an XA participant with the database.

## 12. Why Post-Commit Invalidation Can Still Leave Stale Reads

A classic race condition:

```text
Reader A                            Writer B
   │                                    │
cache miss                              │
reads DB version 1                      │
   │                              updates DB to version 2
   │                              COMMIT
   │                              DEL cache
SET cache version 1                     │
   │                                    │
Subsequent readers may see version 1 until the cache is corrected/expires.
```

"Commit then `DEL`" is already better than caching uncommitted data, yet it cannot prevent a slow cache fill from completing late.

Options depend on requirements:

- Accept a bounded stale window with contract-defined TTL and fallbacks.
- Use version/revision checks so stale writes cannot overwrite a known newer revision.
- Coordinate cache fills and invalidations with explicit generation/fencing protocols.
- For reads requiring strict freshness, query the authoritative source or verify the required revision.

Never promise that a Lua script inspecting only Redis data can determine which database transaction committed. Scripts need proper inputs and coordination protocols; they cannot observe the relational database atomically.

## 13. Outbox: Persisting Sync Intent Alongside Business Data

When invalidation or event publication intent must not be lost after commit, store an outbox record inside the **same database and same transaction** as the business update.

```text
Database transaction:
    UPDATE product
    INSERT outbox_event
    COMMIT both or roll back both within database scope

Relay:
    reads committed outbox rows
    → updates/invalidates Redis or publishes message
    → records delivery per protocol
```

Illustrative schema:

```text
outbox_event
  event_id             unique identifier
  aggregate_id         related product
  aggregate_version    revision if used
  event_type
  payload
  created_at
  published_at         or delivery status
  attempts
  next_attempt_at
```

An outbox does not make Redis and the database commit simultaneously. It turns post-commit intent into durable data inside the source transaction so a relay can resume after recovery.

Key requirements:

1. Writing to the outbox must genuinely share the business data's database and transaction.
2. Relays read only committed records using an appropriate claiming/assignment mechanism.
3. Never mark an event published before completing the delivery step per contract.
4. Tolerate crashes after Redis receives the update but before the outbox row is marked delivered.
5. Enforce bounded/rate-limited retries, alerting, and dead-letter handling for stuck events.

If a relay publishes to Redis Streams, lost responses can cause duplicate deliveries of the same `event_id`. Consumers must be idempotent by event or business key; `XADD` generating a new stream ID does not deduplicate. If the relay only invalidates cache keys, repeating `DEL` is safer than repeating increments, though interactions with concurrent cache fills still matter.

Final durability also depends on Redis persistence, retention, and write acknowledgments. Never treat a primary reply as an infinite guarantee that every replica and disk already persisted the event.

## 14. Idempotency, Ordering, and Reconciliation

Reliable retries need stable identifiers. For critical business creates/updates, unique constraints or an idempotency ledger in the authoritative store prevent duplicate execution when callers do not know if a commit succeeded.

TTL-bounded markers in Redis help within a specific deduplication window, but cannot replace durable business constraints if Redis loses data or the TTL expires.

When processing events per aggregate:

- Use `event_id` to detect duplicate deliveries.
- Use revisions or sequence numbers to detect events older than already-applied state.
- Define handling for version gaps, out-of-order arrivals, or unsupported payloads.
- Maintain a reconciliation path from the authoritative source when derived state drifts.

For caches, rebuilding from the database is often simpler than undoing individual writes. For indexes, counters, or side-effecting projections, define explicit recovery contracts instead of a blanket catch block deleting keys.

## 15. Coordination Patterns That Do Not Create Distributed Atomicity

| Approach | What It Provides | What It Still Lacks |
|---|---|---|
| `@Transactional` with JDBC | Relational transaction per manager | Redis does not automatically participate |
| Template transaction support enabled | Queues Redis commands along transaction lifecycle | Two commit points remain separate |
| `SessionCallback` + `MULTI/EXEC` | Single connection and Redis batch | Does not cover JDBC |
| Lua | Atomic logic inside Redis within allowed scope | Does not cover external databases or APIs |
| After-commit listener | Executes work after DB commit | Does not persist intent across crashes |
| Transaction-aware cache | Defers certain cache mutations | Not XA; post-commit failures still occur |
| Redis lock around DB update | Coordinates concurrency within a protocol | Does not unify commits; requires lease/fencing analysis |
| Outbox | Persists delivery intent durably at source | Target sync still has lag and requires deduplication |

Native Redis `MULTI`/`EXEC` offers no XA prepare/commit phases to join JDBC in 2PC. Sequentially committing two resources or holding a distributed lock does not grant atomic rollback if a process crashes mid-flight.

When an invariant must commit at one atomic point, keep the authoritative decision data inside a single transactional store. Redis can serve as a cache or projection rebuilt under its own consistency contract.

## 16. Testing Failure Windows, Not Just Final Happy Paths

Integration tests should run against real database and Redis versions, invoke through Spring proxies, and inspect state after transactions truly finish.

| Scenario | What to Verify |
|---|---|
| DB rollback, Redis support disabled | Immediate Redis writes remain persisted |
| DB rollback, Redis support enabled | Queued commands are discarded rather than committed |
| DB commit, Redis fails at completion | DB does not automatically revert to prior state |
| Redis runtime error inside `EXEC` | Other commands in the batch may still execute |
| `GET` after queued `SET` | Do not assume queued values are readable immediately |
| Self-invocation | Confirm whether `@Transactional` actually intercepts that call path |
| Offloading to an executor | ThreadLocal transaction context does not carry over automatically |
| Crash after DB commit before listener | In-memory events can be lost |
| Relay delivers then crashes before marking | Redelivered events do not duplicate side effects |
| Stale cache fill finishes after invalidation | Defined stale/version policy handles it |

A test method annotated with `@Transactional` that rolls back at the end may never trigger `AFTER_COMMIT` branches. Explicitly commit or structure test transaction boundaries properly, and verify committed state using an independent context/connection rather than reading uncommitted state within the same transaction.

Also monitor outbox lag, retries, decode errors, invalidation failures, indeterminate-outcome counts, and drift duration. Synchronization errors logged silently without failing callers are still errors that need observability.

## 17. Self-Check Questions

1. What does a `@Transactional` method containing both JDBC and Redis guarantee when Redis transaction support is disabled?
2. Does enabling `setEnableTransactionSupport(true)` make Redis an XA resource?
3. Why can Redis `EXEC` still fail after the database has committed?
4. How does `DISCARD` differ from rolling back an already-executed Redis change?
5. Why can a read after a queued `SET` observe stale or missing data?
6. What scope does `SessionCallback` address, and what scope does it leave unsolved?
7. How does an after-commit listener differ from an outbox regarding surviving crashes?
8. Why are TTLs and post-commit `DEL` insufficient on their own to guarantee readers always see the latest data?

A sound transaction-boundary design names the authoritative source, each system's commit point, and how partial failures are handled when an earlier step succeeds and a later step does not. Spring helps coordinate lifecycles; consistency between Redis and databases still requires explicit data, delivery, and recovery contracts.
