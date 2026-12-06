# Impact of long transactions on connections and locks

A transaction can run very fast SQL statements yet still hold connections, locks, or snapshots for seconds because the application is waiting on the network, doing CPU work, or waiting for a subsequent step. Therefore, optimizing individual Mapper timings alone is not enough to solve pool connection exhaustion or widespread request blocking.

With MyBatis, measure from when the resource is borrowed and the transaction actually becomes active until commit/rollback and resource release. `SqlSession` and Spring transaction scopes must cover the business work requiring atomicity, but should not wrap work that does not need to hold database resources.

## 1. "Long transaction" does not mean "slow SQL statement"

A problematic execution timeline:

```text
0 ms      Start business operation.
5 ms      UPDATE inventory, acquiring required locks.
10 ms     Call API to fetch supplementary info.
5,000 ms  API returns result.
5,010 ms  INSERT order.
5,020 ms  COMMIT.
```

The two statements take only a few milliseconds, yet the resource and locks after the UPDATE may persist for most of five seconds.

During that time, another transaction updating the same inventory may have to wait. The waiting transaction may also hold a connection and locks it acquired earlier, creating a blocking chain across many requests.

Creating a `SqlSession` variable does not guarantee a connection has immediately been borrowed. Some execution paths defer borrowing a connection until needed. Thus, method duration, transaction duration, and connection hold duration are related but must be measured separately.

## 2. Connections held long reduce pool serving capacity

A connection participating in unfinished work normally cannot concurrently serve another independent transaction. When all connections are held, new requests must queue waiting to borrow a resource.

An average steady-state relationship helps visualize this:

```text
Average connections in use
    ≈ Task arrival rate per second × Average connection hold time
```

Illustrative example, not a pool sizing formula for every system:

| Throughput | Connection hold time | Approximate average concurrency needed |
|---|---|---|
| 40 tasks/second | 50 ms | 2 connections |
| 40 tasks/second | 5 seconds | 200 connections |

Unchanged throughput with a hundredfold increase in resource hold time causes concurrency demand to spike sharply. Averages also fail to capture traffic bursts and tail latencies.

Increasing pool size may reduce queueing momentarily but does not eliminate long transactions. It can push more work and contention into the database. Examine database capacity, active connections, waiting requests, borrow times, and return times together.

## 3. Locks can persist after a statement has finished running

Many write-protecting locks or locking reads are held until the transaction ends. Thus, an UPDATE finishing does not mean another transaction is immediately permitted to modify the same record.

Conceptual example:

```text
T1: UPDATE inventory for SKU-A.
T1: Wait on external API.
T2: UPDATE inventory for SKU-A -> waits for T1.
T3: Waits to borrow connection because pool is busy.
```

This is the difference between statement execution time and lock hold time. Specific lock scope also depends on the DBMS, isolation level, indexes, SQL predicates, and operation type.

A plain SELECT in an MVCC engine might not block an UPDATE with row locks the way a locking read does, yet one should not conclude "read-only transactions take no locks." For example, PostgreSQL still acquires appropriate table locks for SELECT, which can conflict with certain DDL operations. See [PostgreSQL explicit locking documentation](https://www.postgresql.org/docs/current/explicit-locking.html).

## 4. Long transactions widen the contention window

When a transaction stretches out, more concurrent transactions get a chance to touch the resources it holds. Consequences can include:

- Increased lock wait times.
- More connections occupied by waiting transactions.
- Higher likelihood of wait cycles and deadlocks.
- Lock timeouts or request timeouts firing before the business operation completes.
- One small change slowing down many unrelated use cases accessing hot resources.

Not every lock wait is a deadlock. Waiting on a transaction progressing toward commit is blocking; a deadlock is a dependency cycle where participants cannot proceed under the current schedule. Remediation and diagnostics must distinguish these two situations.

When multiple transactions modify multiple rows, consistent access ordering and proper indexes can reduce contention scope. MySQL likewise recommends keeping transactions short, grouping related changes properly, and modifying resources in a consistent order in its [InnoDB deadlock handling guide](https://dev.mysql.com/doc/refman/8.4/en/innodb-deadlocks-handling.html).

Do not arbitrarily lower isolation just to reduce waits. Preserve business invariants and re-verify concurrent schedules.

## 5. Under MVCC, long snapshots also affect old-version cleanup

A long-running read transaction can retain visibility of older data versions. The database must keep versions that might still be used by that snapshot, so dead-tuple cleanup or version history pruning can be delayed depending on DBMS mechanics.

The symptom might not be an immediately blocked UPDATE. It can manifest as growing old-version bloat, heavier maintenance work, extra storage pressure, or long tasks degrading performance later on.

In PostgreSQL, an `idle in transaction` session can both hold locks and block removal of old tuples that remain relevant. Waiting inside the application without executing SQL still carries a database cost. See [PostgreSQL client timeout and idle transaction documentation](https://www.postgresql.org/docs/current/runtime-config-client.html).

Impact varies by snapshot, database, and workload. Do not assume every long read transaction holds the same locks or incurs the same cost as a long write transaction; observe actual resources.

## 6. Ways applications accidentally prolong transactions in MyBatis

| Usage pattern | Why it extends scope |
|---|---|
| Making HTTP calls after writing data | Waiting on network while connection/locks remain tied to transaction |
| Reading large files or generating reports inside a transaction | CPU/I/O work holds database scope longer than needed |
| Waiting for user confirmation | No reasonable time bound on held resources |
| Looping updates over millions of rows in one transaction | Accumulates work, locks, and rollback state |
| Consuming a Cursor very slowly | Connection/snapshot may need to stay alive throughout reading |
| Lazy loading during response serialization | Queries and data lifecycle get pushed to a hard-to-control layer |
| Storing a raw SqlSession in a shared field | Session persists across unrelated tasks |
| Outer method holds a transaction spanning an entire job | Short child methods still join the long outer transaction |

A transaction with no active running statement that has not yet committed or rolled back can still be the source of trouble. Do not search only for "slowest SQL" while ignoring sessions waiting on the application side.

## 7. Separate external preparation from writes requiring atomicity

Suppose creating an order requires a product label from a lookup API and requires decrementing stock and creating the order atomically.

A structure prone to holding locks long:

```java
@Transactional
public void createOrder(CreateOrder request) {
    inventory.reserve(request.tenantId(), request.sku(), request.quantity());
    ProductInfo info = catalogClient.fetch(request.sku()); // May wait on network long.
    orders.insert(request, info.label());
}
```

This illustrates the flow, assuming dependencies are provided. It can be reorganized into two components:

```text
Facade does not open a transaction for the entire operation
    -> Validate input and fetch off-database info.
    -> Call a write service with a short transaction.
        -> Re-check data conditions needing protection.
        -> Deduct stock via conditional SQL.
        -> Insert order.
        -> Complete transaction.
```

Example in Java 17:

```java
public record CreateOrder(long orderId, long tenantId, String sku, int quantity) {}
public record ProductInfo(String label) {}
```

```java
public class OrderFacade {
    private final CatalogClient catalogClient;
    private final OrderWriter orderWriter;

    public OrderFacade(CatalogClient catalogClient, OrderWriter orderWriter) {
        this.catalogClient = catalogClient;
        this.orderWriter = orderWriter;
    }

    public void create(CreateOrder request) {
        ProductInfo info = catalogClient.fetch(request.sku());
        orderWriter.create(request, info);
    }
}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWriter {
    private final InventoryMapper inventory;
    private final OrderMapper orders;

    public OrderWriter(InventoryMapper inventory, OrderMapper orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    @Transactional
    public void create(CreateOrder request, ProductInfo info) {
        if (request.orderId() <= 0 || request.tenantId() <= 0
                || request.sku() == null || request.sku().isBlank()
                || request.quantity() <= 0 || info == null) {
            throw new IllegalArgumentException("Invalid request");
        }
        int reserved = inventory.reserve(
                request.tenantId(), request.sku(), request.quantity());
        if (reserved != 1) {
            throw new IllegalStateException("Unable to reserve sufficient stock");
        }
        if (orders.insert(request, info.label()) != 1) {
            throw new IllegalStateException("Unable to create order");
        }
    }
}
```

Contracts `CatalogClient.fetch`, `InventoryMapper.reserve`, and `OrderMapper.insert` represent application dependencies. The reserve SQL should check stock inside the write itself, such as:

```sql
UPDATE inventory
SET available = available - #{quantity}
WHERE tenant_id = #{tenantId}
  AND sku = #{sku}
  AND available >= #{quantity};
```

The example assumes Mappers are managed by MyBatis-Spring, the transaction manager matches the datasource, and the executor allows checking row counts under standard execution.

The write service is separated into a bean called through a proxy, rather than self-invoking a `@Transactional` method on the same object and assuming the new boundary took effect. The facade must also not sit inside a long outer transaction spanning the entire call if the goal is to exclude network waiting from the transaction.

Do not move critical checks outside and rely indefinitely on stale data. After preparation, the transactional part must perform conditional reads/writes to protect current data. If the external API result has freshness or version requirements, a dedicated contract is needed for that requirement.

## 8. External side effects require a different workflow

If an external call does not merely read info but also triggers an action, placing it before or after the transaction changes failure scenarios. Database rollback does not undo actions that already occurred in another system.

One design approach is writing business data along with a task to publish in the same transaction, then processing that task after commit using a mechanism such as an outbox. Other use cases may require intermediate states, retries, or compensation.

Do not hold database locks for several seconds just to create the illusion that all resources are in a single transaction when in reality they are not coordinated by the same transaction manager. Explicitly declare business states and recovery procedures.

## 9. Batch reduces round trips, does not automatically shorten transactions

`ExecutorType.BATCH` can reduce the cost of sending many statements. However, if the whole job still commits at the end, the transaction can hold resources until the job finishes.

```text
Queue statements -> flush -> queue more -> flush -> commit only at the end
```

Flushing does not automatically release all write-transaction locks. Once a batch executes, associated locks may persist until the commit/rollback decision. Some errors also appear only at flush or commit.

To reduce resource hold time in large imports, you can split into chunks if business rules accept each chunk as its own transaction. In that case, you need checkpoints, a retry policy, and duplicate-processing protection.

```text
Chunk 1 -> transaction 1 -> commit
Chunk 2 -> transaction 2 -> commit
Chunk 3 -> transaction 3 -> error/rollback
```

The outcome is no longer "all or nothing" for the whole job. Do not wrap the entire job in an outer transaction and expect child methods using default propagation to commit each chunk independently.

If requirements truly demand atomicity for a huge set, evaluate the cost and appropriate data strategies rather than inserting commits mid-way. Shortening a transaction must not silently drop business invariants.

## 10. Cursor, fetchSize, and slow data processing

A Cursor avoids loading an entire result set into memory at once, but read resources may need to remain held until data is consumed or the Cursor is closed. If each row makes a slow HTTP call, the transaction/connection can be stretched across total processing time.

`fetchSize` is a hint regarding how the driver fetches rows, not a command to release the connection after every batch, and does not guarantee identical behavior across all drivers.

Consider reading a bounded slice of data into DTOs and closing the read scope before off-database processing, or using keyset/chunking under an appropriate contract. However, splitting across multiple reads may not preserve the same snapshot; data changing between chunks must be handled deliberately.

Do not return a Cursor outside a closed session block. Nor should you hold a session open indefinitely waiting on an arbitrary consumer without a resource contract.

## 11. Distinguish timeout layers

| Limit type | What it typically bounds |
|---|---|
| Connection pool borrow wait | Time a request waits for a free resource |
| Statement/JDBC timeout | Time a statement is allowed to run per driver and config |
| Database lock timeout | Time spent waiting to acquire a lock per database rules |
| Transaction timeout | Transaction deadline per transaction manager/underlying system |
| Idle-in-transaction timeout | Time a session sits idle while remaining inside a transaction |
| HTTP/request timeout | Time at network or application layer; does not automatically equal database rollback |

MyBatis has statement timeouts, such as `@Options(timeout = 3)` in seconds. Spring can declare transaction timeout via `@Transactional(timeout = 5)`. These two values serve different roles and must be enforced by the appropriate manager/driver/database.

Do not interpret transaction timeout as a thread automatically killed precisely after five seconds even while running a CPU loop or waiting on an HTTP client with no timeout. Nor should you assume a client-side request timeout guarantees the server-side transaction has rolled back.

Spring deadlines apply according to the transaction actually created; joining an outer transaction may adopt the outer scope's properties. See [Transactional API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/annotation/Transactional.html).

Timeouts are bounding and detection mechanisms, not replacements for boundary design. Verify returned errors, rollback/close behavior, and connection health after a limit triggers.

## 12. Observe connections, transactions, and blocking together

Useful metrics:

- Full transaction duration, especially p95/p99 and longest-running transactions.
- Connection borrow duration, active/idle connection counts, and tasks waiting on the pool.
- Per-statement duration and query counts.
- Transaction age and state (active, waiting on locks, or idle in transaction).
- Who is blocking whom, blocked resources, and access ordering.
- Deadlock, lock timeout, transaction timeout, and retry counts.

Example monitoring query for PostgreSQL:

```sql
SELECT pid,
       state,
       now() - xact_start AS transaction_age,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

Permissions to view monitoring data depend on accounts and configuration. Distinguish the monitoring query's own transaction from transactions under investigation; do not look at age alone and conclude it is definitely the lock source. Activity fields are described in [pg_stat_activity documentation](https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW).

Other databases have corresponding tools. Use the right DBMS tool and correlate its output with MyBatis business/statement names to locate time spent outside SQL.

Do not automatically kill every long transaction without an operational policy. Identify whether it is a valid job, an abandoned transaction, or a request waiting on another resource, along with its rollback impact.

## 13. Verifying effectiveness when shortening scope

A meaningful test should measure both performance and correctness:

| Scenario | What to verify |
|---|---|
| Slow external API in old version | Where connections/locks are held across the wait |
| Move preparation outside | Resource hold time drops; write decisions still rely on valid data |
| Concurrent requests on same SKU | Queue length and final inventory remain accurate |
| Order creation fails after reserve | Rollback still cancels related writes |
| Multi-row batch | Flush and commit timings/scopes understood distinctly |
| Chunked job | Checkpoints and retries do not duplicate data |
| Timeout triggers | Resources close properly and business state is clear |
| Slow Cursor processing | Session/connection lifecycle does not slip out of control |
| High load | Pool wait, transaction p99, and contention errors observed together |

Do not compare only single-Mapper timing before and after. The SQL may be identical while connection hold time drops drastically simply by removing off-database waits from the transaction. Conversely, a speed improvement fails requirements if it causes two changes requiring atomicity to commit separately by accident.

Transactions should hold database resources only for the duration needed to protect the proper unit of work. With MyBatis, that requires controlling session/transaction scope, conditional SQL, flush/commit timing, and off-database work, rather than trying only to make individual statements run faster.