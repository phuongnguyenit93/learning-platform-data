# Pessimistic Locking Using DBMS-Supported Syntax

Pessimistic locking holds the required access on data while a transaction reads, checks, and updates it. With MyBatis, locking is typically expressed using DBMS-specific SQL such as `SELECT ... FOR UPDATE`, rather than through an automatic locking mode applied to all mappers.

For a lock to be meaningful, the SQL statement must actually be sent to the database and the transaction must remain alive until the protected work finishes. A SELECT served from a cache or a transaction ending right after the read step does not provide the protection window the service may be expecting.

## 1. Locks protect a time window, not just a SELECT statement

Example of two transactions both trying to reserve inventory:

```text
A reads stock = 5
B reads stock = 5
A computes new value = 2
B computes new value = 1
A writes 2
B writes 1
```

If both write absolute values computed from the same stale state, one change can be lost.

With appropriate pessimistic locking:

```text
A starts transaction
A SELECT ... FOR UPDATE -> locks stock row
B wants to lock/update the same row -> waits or receives result per policy
A checks and updates
A commits/rolls back -> releases lock
B proceeds per B's transaction state and isolation
```

Because the lock is managed by the database, it can coordinate multiple threads, processes, and application instances accessing that resource. The scope and compatibility between lock modes still depend on the database engine.

## 2. MyBatis executes SQL; it does not translate a generic LockMode

Mappers can declare locking SQL using XML or annotations. MyBatis does not automatically translate a generic locking syntax across all dialects.

| DBMS or mechanism | Pattern to consider |
|---|---|
| PostgreSQL | `SELECT ... FOR UPDATE` and supported variants |
| MySQL with an appropriate transactional engine | `SELECT ... FOR UPDATE`, with behavior depending on engine/isolation/indexes |
| Oracle | `SELECT ... FOR UPDATE`, with wait options per supported syntax |
| SQL Server | Lock hints such as `UPDLOCK`, combined with appropriate isolation/hint policies |

These patterns do not mean they are identical in row locks, range locks, or behavior when no row exists yet. Check the syntax of the exact DB version and driver in use, then write the statement as required.

If supporting multiple DBs, you can separate statements via `databaseId` or organize mappers/dialects intentionally. Do not append `FOR UPDATE` to every SQL statement and treat it as a cross-database MyBatis feature.

## 3. PostgreSQL example: locking an inventory row

Illustrative schema:

```sql
CREATE TABLE stock (
    product_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL,
    CONSTRAINT ck_stock_non_negative CHECK (available_quantity >= 0)
);
```

DTO:

```java
public class StockRow {
    private Long productId;
    private Integer availableQuantity;

    public Long getProductId() { return productId; }
    public void setProductId(Long productId) {
        this.productId = productId;
    }
    public Integer getAvailableQuantity() { return availableQuantity; }
    public void setAvailableQuantity(Integer availableQuantity) {
        this.availableQuantity = availableQuantity;
    }
}
```

Mapper:

```java
public interface StockMapper {
    StockRow lockByProductId(
        @org.apache.ibatis.annotations.Param("productId") long productId
    );

    int decrease(
        @org.apache.ibatis.annotations.Param("productId") long productId,
        @org.apache.ibatis.annotations.Param("quantity") int quantity
    );
}
```

XML:

```xml
<mapper namespace="com.example.stock.StockMapper">
    <resultMap id="stockMap" type="com.example.stock.StockRow">
        <id property="productId" column="product_id"/>
        <result property="availableQuantity" column="available_quantity"/>
    </resultMap>

    <select id="lockByProductId"
            resultMap="stockMap"
            useCache="false"
            flushCache="true">
        SELECT product_id, available_quantity
        FROM stock
        WHERE product_id = #{productId}
        FOR UPDATE
    </select>

    <update id="decrease">
        UPDATE stock
        SET available_quantity = available_quantity - #{quantity}
        WHERE product_id = #{productId}
          AND available_quantity &gt;= #{quantity}
    </update>
</mapper>
```

Package and resource locations must match project configuration. The non-negative condition in the UPDATE and the constraint act as an additional safeguard, not a reason to skip concurrency design in other write paths.

## 4. The service must keep the transaction across both read and write

```java
@org.springframework.stereotype.Service
public class StockReservationService {
    private final StockMapper mapper;

    public StockReservationService(StockMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional
    public void reserve(long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be greater than 0");
        }

        StockRow stock = mapper.lockByProductId(productId);
        if (stock == null) {
            throw new IllegalStateException("No stock record found");
        }
        if (stock.getAvailableQuantity() < quantity) {
            throw new IllegalStateException("Insufficient stock");
        }

        int changed = mapper.decrease(productId, quantity);
        if (changed != 1) {
            throw new IllegalStateException("Failed to update stock");
        }
    }
}
```

The example uses a standard DML executor, such as SIMPLE, so the affected row count is meaningful immediately at the call site. With BATCH, you must not apply this `int` check verbatim before the batch executes.

The service call must go through the Spring bean proxy, and the transaction manager must manage the mapper's exact datasource. If there are multiple managers, specify the appropriate manager name.

Do not place this method inside a read-only transaction. A locking read such as `FOR UPDATE` has different requirements than an ordinary read-only query, and some DBs will reject it in a read-only transaction.

## 5. Why must a locking SELECT avoid the cache?

A lock is only established by the database when the locking SQL statement executes. If MyBatis returns a cached object without sending the SELECT, application code cannot assume it has acquired a lock.

The two settings in the example serve distinct roles:

| Attribute | Role in a standard top-level SELECT call |
|---|---|
| `useCache="false"` | Disables second-level cache for the locking statement |
| `flushCache="true"` | Clears the local cache before the query and requests related cache invalidation per MyBatis mechanics |

`useCache=false` alone is not enough because it does not disable the session's local cache. Flush configuration should be weighed against namespace cache scope, yet a locking statement must not rely on a cache hit substituting for DB access.

If using annotations:

```java
@org.apache.ibatis.annotations.Select("""
    SELECT product_id, available_quantity
    FROM stock
    WHERE product_id = #{productId}
    FOR UPDATE
    """)
@org.apache.ibatis.annotations.Options(
    useCache = false,
    flushCache = org.apache.ibatis.annotations.Options.FlushCachePolicy.TRUE
)
StockRow lockByProductId(long productId);
```

Add appropriate result mapping for column/property names, or a verified auto-mapping configuration. Text blocks require a Java version that supports them.

## 6. The lock loses effect if the transaction ends too early

Pattern that fails to protect the whole unit of work:

```java
public void reserveWithoutTransaction(long productId, int quantity) {
    StockRow stock = mapper.lockByProductId(productId);
    // The mapper call may have already ended its own session/transaction.
    check(stock, quantity);
    mapper.decrease(productId, quantity);
}
```

Outside a shared Spring transaction, a SELECT session through the template typically completes right after the call. The lock is not held to protect the subsequent check and UPDATE as the author expects.

Similarly, do not return a locked object from a service transaction and then perform updates in the caller after that transaction has ended.

Inside a Spring transaction, application code must not call `commit()`, `rollback()`, or `close()` on `SqlSessionTemplate`. Those operations are managed by the transaction manager and MyBatis-Spring. Interfering with the connection manually can end the lock scope unintentionally.

## 7. Locking one row does not protect every related rule

An inventory lock protects the row locked by the DB according to the corresponding lock mode. It does not automatically protect:

- A record that does not exist yet.
- Aggregates across multiple rows not locked under the protocol.
- A quota computed on another table.
- Another actor overwriting a pre-computed value without appropriate control.
- HTTP, file, or email side effects.

Competing DML on the same row interacts with DB locks, but if one party pre-computed an absolute value from stale data and writes after the lock is released, lost updates can still occur. Every path modifying the data must follow a proper protocol: locking read, optimistic version, conditional update, or an appropriate mechanism.

If the invariant is "each tenant has only one SKU," a unique constraint remains the necessary safeguard. SELECT FOR UPDATE does not by default create a lock for a non-existent row; range/gap/predicate locking depends on DB, indexes, and isolation.

## 8. NOWAIT and waiting policies

Where supported by the DB, you can request not to wait when a lock is unavailable:

```sql
SELECT product_id, available_quantity
FROM stock
WHERE product_id = #{productId}
FOR UPDATE NOWAIT;
```

This is illustrative PostgreSQL syntax. When the lock cannot be acquired, the operation can fail rather than wait until the other transaction finishes.

Application code needs to decide how to handle this:

- Report that the request is in conflict and may be retried.
- Enqueue the task.
- Reject the operation per business policy.

Do not treat every data access exception as "busy." Identify the cause appropriately via exception translation and driver/DB metadata.

A lock error may render the transaction unusable per DB mechanics or mark it rollback-only. Catching the exception and running further SELECT/UPDATE statements in the same transaction is not a portable, safe pattern.

## 9. SKIP LOCKED changes the result set

For workers pulling jobs from a database queue, some DBs support skipping rows currently locked by others. PostgreSQL example:

```sql
SELECT id, payload
FROM work_item
WHERE state = 'PENDING'
ORDER BY created_at ASC, id ASC
LIMIT #{batchSize}
FOR UPDATE SKIP LOCKED;
```

Rows currently locked by other workers may not appear. Therefore, an empty result does not necessarily mean no work remains; work may currently be in progress or locked.

Record the claimed status within the same transaction and commit quickly before long-running processing, with an appropriate recovery policy if a worker fails. Simply running SELECT and releasing the lock without changing state can allow another worker to pick up the same item later.

`SKIP LOCKED` is generally unsuitable for a business operation requiring a specific product: skipping a busy row and reporting "does not exist" violates the contract.

It also does not automatically guarantee fairness or prevent starvation. Queue behavior must be verified against system requirements.

## 10. Locking with SQL Server syntax requires understanding lock hints

A pattern to consider on SQL Server:

```sql
SELECT product_id, available_quantity
FROM stock WITH (UPDLOCK, ROWLOCK)
WHERE product_id = #{productId};
```

`UPDLOCK` and `ROWLOCK` are SQL Server hints with specific semantics, not a simple textual replacement for every `FOR UPDATE` use case.

Do not treat `ROWLOCK` as an absolute guarantee that all related resources are only locked at the single-row level across every plan or system state. Indexes, lock escalation, isolation, and other hints can influence actual behavior.

If you need range protection or protection when no record exists yet, design according to the corresponding DB semantics. Do not add stronger hints just to make a race test pass without evaluating lock scope and throughput.

## 11. Reducing deadlocks with consistent lock ordering

A classic deadlock:

```text
A locks product 10, then wants to lock 20
B locks product 20, then wants to lock 10
```

When a use case requires multiple rows, all processing paths can be standardized to acquire locks in primary-key order:

```java
List<Long> ids = requestedIds.stream().distinct().sorted().toList();
for (Long id : ids) {
    mapper.lockByProductId(id);
}
```

Once all required data is locked and protected, run checks and updates in the same transaction. The example requires a Java version supporting `Stream.toList()`.

Consistent ordering eliminates one source of deadlocks, but does not guarantee zero deadlocks because the system may still lock additional tables, indexes, or other resources.

Do not assume `ORDER BY` in a multi-row SELECT always dictates the exact acquisition order of every lock across all DB execution plans. For critical locking rules, verify the actual queries and access paths.

## 12. Keep lock scopes short and queries well-bounded

A method holding a lock should not wait on user input, call a slow external service, or run a long computation loop that does not require the protected data.

Clarify before acquiring locks:

- Are inputs valid?
- Which preparation steps do not need a transaction?
- Which exact rows need to be locked?
- Do indexes allow locating them efficiently?
- Which side effects should run after commit or via a separate workflow?

A broad filter or missing index can slow down the query and touch a larger lock range than intended depending on the DB. Pessimistic locking does not fix an inefficient row-lookup SQL query.

Do not open `REQUIRES_NEW` to update the very resource the outer transaction has locked and then wait for it to finish. The inner transaction can block waiting on the outer transaction while the outer waits for the inner call to return.

## 13. Lock timeout differs from query timeout and connection wait

| Limit | Primary target |
|---|---|
| Waiting for a connection from the pool | No connection acquired yet to begin access |
| Lock wait timeout | Waiting on a DB lock |
| Statement timeout | SQL execution time per DB/JDBC mechanism |
| Transaction timeout | Transaction duration per manager and resource mechanism |

Setting `timeout` on `<select>` requests a JDBC statement timeout, not a promise that it has the exact same semantics as every DB's dedicated lock timeout.

Choose wait policies suited to the request type and test failure paths. When a timeout or deadlock occurs, you must usually end the failed transaction before retrying the appropriate unit of work.

Do not retry indefinitely, and do not replay external side effects outside JDBC without a deduplication mechanism.

## 14. Pessimistic locking or conditional update?

For an operation that only deducts a stock quantity, a conditional UPDATE may suffice:

```sql
UPDATE stock
SET available_quantity = available_quantity - #{quantity}
WHERE product_id = #{productId}
  AND available_quantity >= #{quantity};
```

The affected row count indicates whether the condition was satisfied at update time, per the DB contract and standard executing executor.

Pessimistic locking can be suitable when you need to read data and then apply multiple decisions or coordinate several changes that are hard to express in a single UPDATE. It also carries waiting costs, deadlock risks, and resource hold duration.

Do not pick locking merely to "feel safer" without first defining the invariant. Atomic conditional updates, optimistic locking, unique constraints, and pessimistic locking solve different forms of contention.

## 15. Testing with two independent transactions

An integration test should coordinate explicitly:

```text
A starts, acquires lock on row X
B starts, attempts to lock/update X
Verify B waits or fails per chosen NOWAIT/timeout
A commits or rolls back
B proceeds per policy
Read final state using a new transaction
```

Use a latch/barrier or test synchronization mechanism with a finite timeout. Do not share a manual `SqlSession` across two threads. Calls through mapper beans/templates must have genuinely separate transactions per thread.

Additional cases to verify:

| Case | What to verify |
|---|---|
| Two lock calls in the same session | SQL still reaches the DB per chosen cache settings |
| No row to lock | Not mistaken for protecting a non-existent business key |
| Transaction rollback | Changes are not saved and locks are released |
| NOWAIT/timeout | Errors are classified and execution does not wrongly continue in a failed transaction |
| Multiple rows locked in opposite orders | Controlled deadlock/retry handling path exists |
| SKIP LOCKED | Busy rows are not mistaken for non-existent rows |
| Multiple dialects | Each syntax's behavior is verified on the target DB |

Mocking mappers cannot prove DB locking. Embedded databases may also fail to reproduce the exact semantics of production database engines.

Pessimistic locking in MyBatis is a combination of dialect-accurate SQL, a live transaction, and an explicit update protocol. Keep locking queries hitting the DB, bound lock scope and hold duration, and design waiting or failure handling before introducing it into business flows.
