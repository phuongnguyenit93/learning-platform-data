# Atomic Increment/Decrement Updates Instead of Read-Then-Write

For counters, inventory, or remaining quotas, reading a value into Java, adding or subtracting, and writing the new number back can lose updates when multiple transactions run concurrently. A generally better approach is to let the database execute the arithmetic directly in the statement: `SET value = value + delta` or `SET value = value - quantity`.

If the operation carries business conditions such as remaining non-negative or not exceeding capacity, place those conditions inside the same `UPDATE` statement. In MyBatis, the SQL and the affected row count are two halves of the contract: code must not ignore a 0-row result and proceed to report success.

## 1. The read-then-write race

Suppose a counter is currently 100. Two transactions both increment by one:

```java
long current = mapper.findCount(id);
long next = current + 1;
mapper.setCount(id, next);
```

Timeline:

| Step | Transaction A | Transaction B |
|---|---|---|
| 1 | Reads 100 | |
| 2 | | Reads 100 |
| 3 | Computes 101 | Computes 101 |
| 4 | Writes 101, commits | |
| 5 | | Writes 101, commits |

The result is 101, whereas two successful increments should have produced 102.

Two transactions with separate sessions can still hit this bug. `@Transactional` keeps each transaction's group of operations atomic, but it does not automatically re-run Java addition when another transaction modifies the data.

Write locks may make B wait on A, yet B is still poised to write the pre-computed number 101.

## 2. Moving the arithmetic into UPDATE

Instead of passing the new value, pass the delta:

```sql
UPDATE article_counter
SET view_count = view_count + #{delta}
WHERE article_id = #{articleId};
```

In a database with proper transactional update mechanics, two statements incrementing the same row are coordinated at the database layer. The second statement applies its addition to the row state permitted by the write mechanism, rather than overwriting with a stale number computed in the application.

```text
Initial value: 100
A applies +1:  101
B applies +1:  102
```

This is an atomic update within the scope of that statement and the affected row. It does not automatically make any operations before or after that statement atomic.

## 3. Atomicity and business conditions must be designed together

A direct subtraction:

```sql
UPDATE inventory
SET available_quantity = available_quantity - #{quantity}
WHERE sku_id = #{skuId};
```

avoids overwriting with stale reads, yet still drives stock negative if multiple requests take more than the total available.

You must include the condition in the same statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - #{quantity}
WHERE sku_id = #{skuId}
  AND available_quantity >= #{quantity};
```

The two parts play distinct roles:

- The `SET` expression uses the row's current state to perform the subtraction.
- The `WHERE` condition permits the subtraction only when enough quantity exists.

If initial stock is 10 and two transactions both request 6, an expected outcome is one succeeding and the other failing the condition, leaving a final quantity of 4. Depending on the DBMS and isolation level, contention can also surface as a transaction error requiring handling, not solely as 0 rows.

## 4. Schema with explicit data domains

Example of inventory with capacity:

```sql
CREATE TABLE inventory (
    sku_id BIGINT PRIMARY KEY,
    capacity BIGINT NOT NULL,
    available_quantity BIGINT NOT NULL,
    CHECK (capacity >= 0),
    CHECK (available_quantity >= 0),
    CHECK (available_quantity <= capacity)
);
```

Non-null columns keep arithmetic from unexpectedly returning null. Constraints guard the data domain across multiple writers.

However, constraints do not replace the entire algorithm. If you read 10 and both write back 4, the number 4 still lies within the valid domain, while reservation records may already reflect an inconsistent total.

You must protect both the mutation operation and the business relationship across related records.

## 5. MyBatis Mapper for reserving and releasing stock

Interface:

```java
package example.inventory;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    int reserve(@Param("skuId") long skuId,
                @Param("quantity") long quantity);

    int release(@Param("skuId") long skuId,
                @Param("quantity") long quantity);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.inventory.InventoryMapper">
    <update id="reserve">
        UPDATE inventory
        SET available_quantity = available_quantity - #{quantity}
        WHERE sku_id = #{skuId}
          AND available_quantity &gt;= #{quantity}
    </update>

    <update id="release">
        UPDATE inventory
        SET available_quantity = available_quantity + #{quantity}
        WHERE sku_id = #{skuId}
          AND available_quantity &lt;= capacity - #{quantity}
    </update>
</mapper>
```

The predicate `available_quantity <= capacity - quantity` keeps the incremented result from exceeding capacity within the example's non-negative domain. It also avoids checking via an addition that could overflow before the predicate is evaluated.

`quantity` must be positive before reaching the mapper. If negative values are allowed, a "reserve" statement can turn into a stock increase while inverting the meaning of the condition.

`#{...}` creates JDBC parameters. Never concatenate change amounts into SQL using `${...}`.

### 5.1. Separating increment and decrement clarifies intent

You can build a single statement accepting positive/negative `delta`, but you must thoroughly validate lower bounds, upper bounds, and arithmetic edge cases. Two separate methods, `reserve` and `release`, usually make validation and authorization easier to follow.

Do not expose an endpoint accepting an arbitrary `delta` and treat every numeric change as a valid business operation. Who may reserve or release, for which request, and how many times must still be designed.

## 6. Checking row counts in the service

```java
package example.inventory;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    private final InventoryMapper inventoryMapper;

    public InventoryService(InventoryMapper inventoryMapper) {
        this.inventoryMapper = inventoryMapper;
    }

    @Transactional
    public void reserve(long skuId, long quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }

        int affectedRows = inventoryMapper.reserve(skuId, quantity);
        if (affectedRows == 0) {
            throw new IllegalStateException("SKU does not exist or insufficient stock");
        }
        if (affectedRows != 1) {
            throw new IllegalStateException("Did not update exactly one SKU");
        }
    }
}
```

The example uses a standard executor such as `SIMPLE` so row counts are checked immediately. It illustrates a single-row operation, not a complete reservation workflow with request IDs and history.

A result of 1 means the statement applied in the current transaction, not that an outer transaction has committed. A result of 0 can mean the SKU was not found or stock was insufficient; it must never be treated as a successful reservation.

Validating positive quantities also avoids zero-delta operations, which in other queries can easily make the distinction between "matched" rows and "actually changed" rows depend on driver/DBMS behavior.

## 7. Do not clamp to 0 to hide insufficient stock

Misleading example:

```sql
UPDATE inventory
SET available_quantity = GREATEST(0, available_quantity - #{quantity})
WHERE sku_id = #{skuId};
```

If only 4 remain and 6 are requested, the statement can still affect one row and set stock to 0. If the application interprets row count 1 as "successfully reserved all 6," the business has allocated more than was actually deducted.

If business rules permit partial fulfillment, explicitly return the actually allocated amount and reconcile corresponding records. If the requirement is all-or-nothing, put the sufficiency check in `WHERE` rather than discarding information by clamping.

## 8. When additional business records must be written

Reserving stock typically requires both:

1. Deducting available quantity.
2. Inserting a reservation record with a unique request ID.

Both steps should share a transaction if they must succeed together:

```text
Conditional UPDATE succeeds
        |
        v
INSERT reservation record
        |
        +-- Succeeds -> commit both
        |
        +-- Fails    -> roll back deduction
```

An atomic deduction statement does not automatically protect the existence of the reservation record in another table. `@Transactional` or equivalent transaction management is still required to bind the unit of work.

When releasing stock, capping `available <= capacity` alone does not prove a specific request has not been released twice. If other requests are holding stock, a duplicate release might stay under capacity while corrupting state.

Check and transition the reservation record's state conditionally and take the quantity from managed data, updating stock within the same transaction. Do not trust quantities and request IDs sent by callers blindly.

## 9. Retrieving the new value after increment/decrement

If you only need to know whether the operation succeeded, the row count is usually sufficient. If you need to return the exact updated value from the operation, pick an appropriate retrieval strategy.

### 9.1. UPDATE then SELECT in the same transaction

You can update and then re-read the same row within a properly scoped transaction. However, if the two operations sit in different transactions, another transaction can update in between and the SELECT value is no longer the value immediately following that request's mutation.

Do not derive `newValue = oldValue + delta` from an earlier read in Java and treat it as the result of a concurrent update. The statement may have added onto a newer value than that snapshot.

### 9.2. DML returning data in PostgreSQL

PostgreSQL supports `RETURNING`. With MyBatis versions supporting the `affectData` attribute, a data-modifying statement that returns results can be mapped in an appropriate form:

```xml
<select id="incrementAndGet"
        resultType="java.lang.Long"
        affectData="true"
        flushCache="true"
        useCache="false">
    UPDATE article_counter
    SET view_count = view_count + #{delta}
    WHERE article_id = #{articleId}
    RETURNING view_count
</select>
```

The interface should allow an empty result if the query contract permits that situation:

```java
Long incrementAndGet(@Param("articleId") long articleId,
                     @Param("delta") long delta);
```

This is data-returning DML, not a read-only query. `affectData` accurately describes the data impact for supporting infrastructure; `flushCache` and `useCache` must also be configured properly. Do not place this operation in a read-only transaction and assume every database will execute it.

Verify this syntax and mapping against the PostgreSQL/MyBatis versions in use. Do not copy `RETURNING` to another DBMS if its syntax or result-returning behavior differs.

## 10. Create if absent and increment if present

A counter might not exist yet. Checking existence and then inserting/incrementing also races if two transactions both see no row.

In PostgreSQL, you can use an upsert with a unique key:

```sql
CREATE TABLE daily_counter (
    counter_key VARCHAR(100) PRIMARY KEY,
    counter_value BIGINT NOT NULL
);
```

```sql
INSERT INTO daily_counter(counter_key, counter_value)
VALUES (#{counterKey}, #{delta})
ON CONFLICT (counter_key)
DO UPDATE
SET counter_value = daily_counter.counter_value + EXCLUDED.counter_value;
```

The unique key forms the foundation for handling creation contention. The addition in the update branch still executes inside SQL.

This is PostgreSQL syntax and does not yet include all boundary checks for a specific business counter. Delta validation, numeric limits, and error handling still need to be added per requirements.

An atomic upsert also does not make repeated requests idempotent: sending the same delta twice will still add it twice.

## 11. Atomic addition does not prevent duplicate processing

Suppose a request to add 5 commits, but the response is lost. The client retries the same request. If the server only executes:

```sql
SET counter_value = counter_value + 5
```

the second call adds another 5. There is no lost update, yet it is still wrong if business rules require each request to apply only once.

Preventing replay requires a separate contract, such as a unique operation key and stored outcome data. Recording the operation key and updating the counter must be coordinated within the same appropriate boundary.

Do not merely check in Java that "the key does not exist yet" and then proceed, because two requests with the same key can both pass that check. You need a unique constraint or conditional write mechanism plus proper contention handling.

If using unique errors to detect duplicates, watch the DBMS transaction state after an error. Catching an error and continuing SQL statements in an aborted transaction is not a reliable portable pattern.

## 12. Choosing numeric types and handling boundaries

For exact counts, choose integer or exact numeric types matching the business domain. Do not use floating-point numbers when unit-accurate addition/subtraction is required.

Questions to settle:

- Can inputs be negative, zero, or exceed limits?
- Can the column be null, and what would null mean?
- Can the result overflow the type?
- Is there a business upper bound beyond the numeric type's technical limit?
- Do all write paths preserve those bounds?

In the capacity example, capacity and quantity are non-negative/positive per contract, while the write predicate guards the result bound. With other expressions, do not blindly assume a check like `value + delta <= max` cannot overflow while evaluating the condition.

If the database reports numeric overflow or a constraint violation, treat it as a failed operation requiring appropriate rollback rather than substituting a truncated/cast number without a business rule.

## 13. Atomicity scope does not span arbitrary rows or external systems

Two increment/decrement statements on two rows do not form an atomic transfer without a shared transaction. When operating on multiple SKUs, you need proper commit/rollback boundaries and lock ordering.

A per-SKU sufficiency check also does not automatically protect a total limit across multiple rows, such as ensuring total resources allocated to a group never exceed a cap. Multi-row invariants require an appropriate mechanism like a coordinating row, locking, or an alternate check design.

Similarly, a database update does not roll back an external API that was already called. Coordinate business workflows and out-of-database side effects separately.

## 14. Performance and hot rows

Atomic updates usually eliminate a SELECT round trip and avoid transferring intermediate values to Java. However, all transactions updating the same row still contend on that row.

An extremely hot counter can be bottlenecked by:

- Lock hold duration.
- Concurrent transactions queuing on the same row.
- Transaction log writes and commit throughput.
- Extra operations inside the same transaction.

Keep transactions short, update by indexed keys, and avoid waiting on external systems while holding locks. If you need to batch deltas or shard counters, re-evaluate freshness, aggregation, and idempotency requirements.

Do not split inventory into independent counters solely to boost throughput if doing so breaks a total limit the business must enforce.

## 15. Cache, versions, and batching

### 15.1. Caches do not replace predicates in UPDATE

Reading stock from a cache can help for display, yet allocation decisions must still rely on conditional statements. A stale displayed value may cause a request to be rejected; it must never be used to bypass protective predicates.

Other mappers/instances still need an invalidation strategy if they cache related results. Updating accurately does not mean every screen immediately sees the new number.

### 15.2. When to add a version?

Direct addition/subtraction fits when the intent is applying a delta to the current value. Optimistic locking with a version fits when an operation must be rejected if any relevant change occurred since an earlier read.

They can be combined when business logic requires both conditions, but do not automatically make version mandatory on every counter. First define the command's semantics.

### 15.3. BATCH changes how results are verified

With the `BATCH` executor, update calls may only queue statements into the batch. The immediate return value is not the final row count as in a standard executor.

If business conditions require knowing whether each individual decrement succeeded, you must inspect flush results according to driver capabilities or choose an execution mode supporting reliable verification. A batch item not throwing an error does not implicitly prove it affected exactly one row.

## 16. Testing with multiple transactions

For a counter:

1. Initialize value to 0.
2. Run multiple tasks, each incrementing by a known amount in its own transaction.
3. Wait for tasks and commits/rollbacks to finish.
4. Re-read in an independent context.
5. Compare the final value against the sum of deltas from transactions that actually committed.

With initial stock of 20 and multiple requests taking 3, verify:

- No negative stock.
- Number of successes and final stock match.
- Total recorded reservations do not exceed available stock.
- Failed requests leave no dangling reservation records or partial stock changes.

Use test coordination so tasks genuinely contend; do not rely solely on sequential runs or a random `sleep`. Each task uses its own session/transaction, never sharing a plain session that introduces an unrelated infrastructure bug.

When using Spring Test, fixtures in the main thread's transaction may not be visible to workers. Prepare/commit test data and call services through the appropriate proxy inside each worker.

## 17. Edge cases to verify

| Scenario | Expectation |
|---|---|
| Two transactions increment concurrently | No delta from committed operations is lost |
| Two transactions jointly exceed available stock | Does not allocate beyond limit per contract |
| quantity is 0 or negative | Rejected at the appropriate input layer |
| SKU does not exist | Does not report a successful update |
| Release exceeds capacity | Condition blocks applying full increment |
| SQL step after update fails | Increment/decrement rolls back within the same operation |
| Repeated request | Outcome follows idempotency policy, not atomic update alone |
| Numeric type bounds | No unpermitted overflow or truncation |
| Competing upserts | Single unique key row with accurate total delta |
| Batch | Per-operation row counts verified at the proper time |
| Value returned after update | Reflects result-retrieval contract, not computed from stale snapshot |

When encountering concurrency errors like deadlocks or serialization failures, retries must be bounded and run in a fresh valid transaction context. Do not retry a non-idempotent increment after an ambiguous commit result without a way to recognize the prior operation.

## 18. Rules to apply

Pass increment/decrement intent into SQL instead of a new value computed from a potentially stale read. Put business bounds in the same statement, check row counts, and use transactions for records that must succeed together.

Then handle idempotency, returned values, numeric types, and contention load separately. When these pieces are clear, MyBatis can execute numeric changes with concise SQL while preserving business correctness across concurrent transactions.
