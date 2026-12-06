# Reading newly written data in the same transaction

A standard transaction can read changes that it has executed itself even before committing. With MyBatis, this requires write and read statements to actually participate in the same transaction/connection, while ensuring the read path does not let caching or routing mechanisms return a value different from the data on that connection.

There is no need to commit early just to re-read newly updated data. Committing early ends the atomicity boundary and can prevent later work from rolling back together with earlier work.

## 1. Separate self-visibility from visibility by other transactions

Suppose a product's initial price is 100000:

```text
Transaction A:
    UPDATE price to 120000
    SELECT product again
    -> Can read price 120000 before commit

Independent Transaction B:
    SELECT product while A has not committed
    -> Depends on isolation, locks, snapshot, and read timing
```

At levels disallowing dirty reads, B typically reads a committed version matching its snapshot or waits, depending on the DBMS and statement type. Do not infer that because A can read the new price, every other transaction can already read it too.

After A commits, an already-started transaction B with an older snapshot may still continue observing the older version depending on isolation. Caches or replicas can also affect the read path. "Committed" and "every caller will immediately receive the new object" are two different contracts.

## 2. Conditions for a standard read-after-write flow

| Condition | Meaning |
| --- | --- |
| Write and read in the same transaction | The read statement is permitted to observe that transaction's own changes |
| Same connection under normal JDBC management | Does not accidentally route the read to another transaction |
| Write statement already executed | Statements still sitting in a batch not yet sent to JDBC are not changes applied by the database |
| Reading the right record/projection | Keys, aliases, and result mappings must match |
| Cache does not serve stale data unintentionally | Must distinguish a cached read path from an actual SELECT query |

A direct `SqlSession` is usually an easy-to-control scope for a sequence of operations. However, if you open additional sessions, use raw JDBC separately, or route SELECTs to another data source, you must re-evaluate these conditions.

## 3. Example mapper for reading and updating price

Using Java 17 with a small record:

```java
package example.model;

import java.math.BigDecimal;

public record ProductPrice(Long id, BigDecimal unitPrice) {
}
```

Mapper:

```java
package example.persistence;

import example.model.ProductPrice;
import java.math.BigDecimal;
import org.apache.ibatis.annotations.Arg;
import org.apache.ibatis.annotations.ConstructorArgs;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface ProductMapper {

    @Select("SELECT id, unit_price FROM product WHERE id = #{id}")
    @ConstructorArgs({
        @Arg(id = true, column = "id", javaType = Long.class),
        @Arg(column = "unit_price", javaType = BigDecimal.class)
    })
    ProductPrice findPriceById(@Param("id") long id);

    @Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
    int updatePrice(
            @Param("id") long id,
            @Param("price") BigDecimal price);
}
```

The example does not declare a separate second-level cache for the mapper. The query uses an identity key so at most one product is expected.

The record is a value read at a point in time. A variable holding the old `ProductPrice` does not automatically mutate to the new price just because the table was updated.

## 4. Re-reading before commit with direct MyBatis

The example assumes `JdbcTransactionFactory`, a registered mapper, and standard execution:

```java
package example.service;

import example.model.ProductPrice;
import example.persistence.ProductMapper;
import java.math.BigDecimal;
import java.util.Objects;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class PriceService {
    private final SqlSessionFactory factory;

    public PriceService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public ProductPrice changePrice(long id, BigDecimal newPrice) {
        Objects.requireNonNull(newPrice, "newPrice is required");
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("newPrice must not be negative");
        }

        try (SqlSession session = factory.openSession(false)) {
            try {
                ProductMapper mapper = session.getMapper(ProductMapper.class);

                ProductPrice before = mapper.findPriceById(id);
                if (before == null) {
                    throw new IllegalStateException("Product does not exist");
                }

                if (mapper.updatePrice(id, newPrice) != 1) {
                    throw new IllegalStateException("Product was not updated");
                }

                ProductPrice after = mapper.findPriceById(id);
                if (after == null) {
                    throw new IllegalStateException("Updated product was not found");
                }

                session.commit();
                return after;
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }
}
```

Order matters:

```text
Read before
    -> Update
    -> Read after
    -> Commit
```

The read-after step does not need an intermediate commit. If subsequent work before commit fails, the transaction can still roll back the update as well.

If the column has database rounding rules, triggers, or transformations, the re-read value may reflect those rules. Do not equate "reading your own change" with "every returned representation must be verbatim identical to the input object."

The example treats updating by key affecting one row as the contract and uses normal execution mode. Row-count reporting when assigning the exact existing value may depend on the driver; the application needs to test against its deployment environment.

## 5. Local cache when reading, then writing, then reading again

The session's local cache may hold the result of the first `findPriceById(id)`. So will the subsequent call receive stale data?

In the standard write flow through MyBatis's executor, insert/update/delete statements cause the local cache to be cleared. After the update in the example, the next read does not merely pull the stale local cache entry from before the update.

```text
SELECT before -> May store old result in local cache
UPDATE        -> Clears local cache in normal write path
SELECT after  -> Reads per current transaction state and active caching
```

The `before` object already returned to Java code remains the old snapshot. Clearing the local cache does not mutate objects the application is already holding. You must use the `after` variable when you want the newly re-read value.

If the application mutates a JavaBean in memory, that also does not automatically generate SQL statements. Caching and object references are not a dirty-checking mechanism that automatically writes changes back to the database.

## 6. When writing via direct JDBC or a mechanism outside MyBatis

If you grab the connection and run SQL via direct JDBC, MyBatis's local cache may not know the data changed. A read with the same statement and parameters could return the previously cached result.

Distinguish between:

```text
UPDATE goes through MyBatis mapper
    -> MyBatis execution path tracks the write operation

UPDATE runs via a mechanism outside the mapper flow
    -> Does not automatically trigger the same cache-clear/dirty tracking
```

You may need to clear the local cache using:

```java
session.clearCache();
```

However, this command only handles local cache; it does not automatically invalidate all second-level caches, does not commit, and does not change isolation. If actually mixing JDBC with MyBatis, you also need to understand commit/rollback based on session-tracked dirty state, including cases requiring overloads with `force`.

A more manageable approach when there are no special requirements is to route related operations through the same mapper mechanism and a unified transaction boundary.

## 7. Second-level cache can be a separate read path

Second-level cache, if configured, is tied to MyBatis namespaces/result caching, not a watcher over every table in the database.

In typical setups, write statements default to flushing cache and queries sharing the cache are handled per MyBatis's transactional cache mechanism. However, check if:

- The write statement is configured not to flush the related cache.
- Reads and writes sit in two namespaces with separate caches despite accessing the same `product` table.
- Data is modified by direct JDBC or another application.
- A custom cache has its own policy.

For instance, `ProductWriteMapper` updating a table does not mean every cache of `ProductReadMapper` is automatically invalidated by table name. If two mappers need to share the same cache mechanism, design the appropriate configuration—such as a properly referenced shared cache—or disable result caching on paths requiring immediate fresh reads.

Do not fix a caching issue by committing early. Committing changes the atomicity boundary without creating a global invalidation mechanism across all namespaces and systems.

## 8. Cache options have different scopes

| Mechanism | Primary effect | Does not solve by itself |
| --- | --- | --- |
| `session.clearCache()` | Clears the session's local cache | Second-level cache, DB snapshot, replication lag |
| `useCache = false` on select | Skips second-level cache for that query per MyBatis rules | Session local cache remains a separate mechanism |
| `localCacheScope = STATEMENT` | Narrows local cache retention across statements | Second-level cache and transaction consistency |
| Disabling `cacheEnabled` | Disables the corresponding second-level cache config | Does not mean local cache is gone |
| Commit | Ends current transaction per management mechanism | Not a substitute for a proper caching policy |

When checking whether a SELECT actually hits the database, inspect both local cache and second-level cache. Clearing one layer and still reading from the other can misdirect diagnosis.

Avoid disabling all caches system-wide before knowing which read path is serving stale data. Identify the scope and apply changes matching the query's consistency contract.

## 9. Batch: calling a mapper does not mean SQL has run

With `ExecutorType.BATCH`, an update statement may still sit in the batch waiting to execute:

```java
try (SqlSession session = factory.openSession(
        org.apache.ibatis.session.ExecutorType.BATCH, false)) {
    try {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        mapper.updatePrice(42L, new BigDecimal("120000"));

        session.flushStatements();
        ProductPrice after = mapper.findPriceById(42L);

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

`flushStatements()` sends pending statements to JDBC, not commit. After flushing, a read in the same transaction can see its own uncommitted changes.

A query actually reaching `BatchExecutor` also flushes the batch prior to querying. Still, if the goal is to control the exact timing of batch submission and observe errors, use explicit flush rather than relying on an unrelated SELECT just to force execution.

Do not use the `int` returned immediately by `updatePrice` in batch mode as the final executed row count. Read batch results per the appropriate contract. If generated keys are needed to re-read an inserted record, verify key-assignment timing alongside flush behavior and the driver.

## 10. Reading via a new session is not "refreshing the same transaction"

The following pattern does not guarantee reading uncommitted changes of the writing session:

```text
Session A: UPDATE, uncommitted
Session B: SELECT same ID again
```

A and B may have independent connections/transactions. B does not automatically have visibility into A's uncommitted data at levels disallowing dirty reads; it may read stale data or block on locks.

Similarly, a read method using `REQUIRES_NEW` in Spring creates a transaction boundary distinct from the outer writing transaction. It is not a "refresh" button to see uncommitted writes of the outer transaction, and reading may wait on the very lock held by the outer transaction.

To re-read changes and continue the same business operation, stay within the same transaction scope instead of opening a new transaction just to read.

## 11. Read replicas and read/write routing

Some applications route writes to a primary and reads to a replica. The replica may not yet have received new changes or does not participate in the writing transaction's connection.

If a SELECT is routed to a replica in a flow needing to read what it just wrote, "same service method" does not guarantee read-your-writes. The read path must follow the system's consistency and transaction-binding policy, typically staying on the data source executing that transaction.

When inspecting, cross-check the actual data source and connection used by each mapper call. Naming a method "read" or adding a custom annotation does not automatically make new data present on another read source.

## 12. Spring: re-reading inside the same service transaction

```java
@org.springframework.transaction.annotation.Transactional
public ProductPrice changePrice(long id, BigDecimal newPrice) {
    if (newPrice == null || newPrice.signum() < 0) {
        throw new IllegalArgumentException("newPrice must be non-negative");
    }
    if (productMapper.updatePrice(id, newPrice) != 1) {
        throw new IllegalStateException("Product was not updated");
    }
    return productMapper.findPriceById(id);
}
```

This method assumes the mapper is injected, the transaction manager and `SqlSessionFactory` use the appropriate data source, and the call passes through an active transaction proxy.

The read inside the method body occurs before the transaction is completed by the integration layer. Do not manually call `openSession(true)` or open another JDBC connection to perform that read.

If called asynchronously, the current thread's transaction does not automatically transfer to the worker. If the method is invoked internally without passing through the required proxy mechanism, the annotation may not create the expected boundary. Diagnosis must rely on the actual transaction, not merely the presence of an annotation.

## 13. Re-read values can differ from input because of the database

Re-reading is useful when you need database-determined values, such as:

| Scenario | What to observe |
| --- | --- |
| Insert with auto-generated key | Key is properly assigned before querying by key |
| Column with default | Default is applied depending on omitting the column vs passing null |
| Price with fixed scale | Saved value may be normalized or rounded |
| Trigger updating related data | Result depends on the trigger and database execution timing |
| Computed column | Result must be selected in an appropriate projection |

Not seeing an expected value is not always an isolation issue. The insert might have passed null instead of omitting the column to use default, the query might miss a column, have a wrong alias, or the model might not map that property.

A record re-read before commit still does not mean the transaction is guaranteed to commit successfully. If the business operation subsequently fails, the value observed in memory may describe a final state that was rolled back.

## 14. Testing self-reads and external observation

An integration test suite should use clearly prepared baseline data and properly scoped sessions:

1. A reads old price, A updates, A re-reads before commit: verify new price within the same transaction.
2. A rolls back, a new session reads: verify stored price is still the old price.
3. A updates then commits, a new transaction reads with controlled cache/data-source paths: verify committed price.
4. Write via mapper after local cache is populated: verify no stale pre-update snapshot is returned.
5. If multiple namespaces/caches exist, verify the write path invalidates the required read path.
6. If using batch, verify flush timing and read results after flush before commit.
7. If routing or replicas exist, verify actual read-your-writes policy.

When observing database behavior, ensure queries are not served solely by MyBatis cache. Likewise, when comparing two independent sessions, control isolation and transaction start timing so an old snapshot is not mistaken for a failure to read one's own writes.

## 15. Diagnosing when re-reading still returns old values

| Question | Direction to check |
| --- | --- |
| Has the write statement executed? | Pending batch, affected row count, or swallowed errors |
| Did it write the right record? | Keys, tenant conditions, version conditions |
| Are read and write in the same transaction/connection? | New session, `REQUIRES_NEW`, async, or different data source |
| Did SELECT hit the database? | Local cache, second-level cache, split namespaces |
| Was it routed to a replica? | Actual connection and routing policy |
| Which object is being inspected? | Old snapshot held in a variable vs newly re-read result |
| Was data transformed on save? | Scale, default, trigger, projection, and TypeHandler |

Keep writes and reads within the required boundary, control execution timing, and distinguish each cache layer. Then reading newly written data before commit is a normal transactional operation, not a reason to end a transaction early.