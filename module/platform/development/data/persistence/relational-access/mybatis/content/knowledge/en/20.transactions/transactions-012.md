# Designing controlled transaction retries and idempotent operations

Transaction retries are useful when failures are transient, such as a transaction rejected due to a serialization conflict or deadlock. However, retries can also duplicate data changes if the previous attempt committed while the application lost the response, or if an off-database side effect is re-executed.

Proper design requires two complementary contracts: **controlled retry** decides when to rerun and at what scope; **idempotency** ensures multiple executions of the same logical request create no unintended extra effects. MyBatis executes SQL and manages sessions per configuration; it does not infer these two contracts from Mapper names.

## 1. Distinguish three situations before retrying

| Situation | Example | Handling direction |
|---|---|---|
| Transaction definitely aborted by recognized transient error | Serialization failure | Can retry the full business operation in a new transaction |
| Error that cannot resolve itself via retry | Invalid input, insufficient stock, missing permissions | Return business/config error; do not loop pointlessly |
| Ambiguous commit outcome | Connection lost waiting for commit confirmation | Reconcile or replay using an idempotency key per designed protocol |

Do not treat every `SQLException`, `PersistenceException`, or `DataAccessException` as retryable. Those exception families cover many distinct causes.

In PostgreSQL, SQLSTATE `40001` indicates serialization failure; `40P01` is deadlock detected. Those are candidates requiring an appropriate retry policy. A unique violation is not inherently transient; it may represent already-existing business data. See [PostgreSQL retry guidance](https://www.postgresql.org/docs/current/mvcc-serialization-failure-handling.html).

Other DBMSs have their own codes and semantics. Do not copy a PostgreSQL allowlist verbatim to MySQL or SQL Server and assume the policy is right.

## 2. Retry the entire business decision in a fresh transaction

A read-then-write flow:

```text
Read current data
    -> Check conditions
    -> Compute values to write
    -> Write data
    -> Commit
```

If the transaction is rejected due to contention, rerunning only the final statement can keep using decisions computed from stale data. A new attempt must re-execute logic depending on current state.

```text
Attempt 1: open session -> read/check/write -> error -> rollback -> close
Wait outside transaction
Attempt 2: open new session -> read/check/write again -> commit -> close
```

Do not run a retry loop inside a transaction that has already failed or been marked rollback-only. Do not retain the same raw Mapper, executor, or snapshot across attempts.

Identifiers for the **logical request** must stay stable, whereas decisions depending on database state must be recomputed. These are two different categories of data.

## 3. Idempotency does not mean calling only once

Suppose a stock reservation request has key `REQ-123`:

```text
First call: reserve 2 items -> creates reservation 900.
Replay of same request: returns reservation 900, does not reserve another 2 items.
```

The system may still receive multiple calls. What is protected is the business effect and outcome of the same request, not the number of network or Java method calls.

A fixed assignment can be idempotent at the data level:

```sql
UPDATE profile SET display_name = ? WHERE id = ?;
```

Yet the accompanying business workflow may not be idempotent if each call also writes an audit log, increments a version, sends a notification, or creates a new object. Define the exact effect boundary the contract intends to protect.

A relative stock decrement is not idempotent if re-executed without request identification:

```sql
UPDATE inventory SET available = available - 2 WHERE ...;
```

Therefore, retries must coordinate with a duplicate-prevention mechanism whenever the same request can be replayed.

## 4. PostgreSQL example: using a unique key for reservation requests

Illustrative schema:

```sql
CREATE TABLE inventory (
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservation (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    request_key VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL,
    UNIQUE (tenant_id, request_key)
);
```

`request_key` is generated for a logical request and preserved across retries or replays. It is scoped within a tenant so outcomes across data partitions are not mixed.

Algorithm within a transaction:

1. Attempt to insert the reservation with the request key.
2. If the key already exists, read the stored result, verify matching payload, and return it.
3. If newly inserted, deduct inventory via conditional SQL.
4. Commit both the reservation and the inventory change together.
5. If stock is insufficient or an error occurs, roll back that new transaction.

The reservation record is inserted first, yet is not considered durably successful until commit. If the stock deduction fails, rollback cancels the newly inserted record too.

The example stores **committed successful** outcomes. It does not persist every business failure such as "insufficient stock" to replay the same failure forever. If a product needs to persist failure outcomes as well, extend the state model and response contract separately.

## 5. Mapper clearly expressing execution and replay rights

Input using Java 17:

```java
package com.example.reservations;

public record ReserveRequest(
        long reservationId,
        long tenantId,
        String requestKey,
        String sku,
        int quantity) {
    public ReserveRequest {
        if (reservationId <= 0 || tenantId <= 0 || quantity <= 0
                || requestKey == null || requestKey.isBlank()
                || requestKey.length() > 80 || sku == null || sku.isBlank()
                || sku.length() > 100) {
            throw new IllegalArgumentException("Invalid reservation request");
        }
    }
}
```

Re-read result:

```java
package com.example.reservations;

public record ReservationRow(Long id, String sku, Integer quantity) {
}
```

PostgreSQL mapper:

```java
package com.example.reservations;

import org.apache.ibatis.annotations.Arg;
import org.apache.ibatis.annotations.ConstructorArgs;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface ReservationMapper {
    @Insert({
        "INSERT INTO reservation (id, tenant_id, request_key, sku, quantity)",
        "VALUES (#{request.reservationId}, #{request.tenantId},",
        "        #{request.requestKey}, #{request.sku}, #{request.quantity})",
        "ON CONFLICT (tenant_id, request_key) DO NOTHING"
    })
    int insertIfAbsent(@Param("request") ReserveRequest request);

    @Select({
        "SELECT id, sku, quantity FROM reservation",
        "WHERE tenant_id = #{tenantId} AND request_key = #{requestKey}"
    })
    @Options(useCache = false)
    @ConstructorArgs({
        @Arg(column = "id", javaType = Long.class, id = true),
        @Arg(column = "sku", javaType = String.class),
        @Arg(column = "quantity", javaType = Integer.class)
    })
    ReservationRow findByRequestKey(@Param("tenantId") long tenantId,
                                    @Param("requestKey") String requestKey);

    @Update({
        "UPDATE inventory SET available = available - #{quantity}",
        "WHERE tenant_id = #{tenantId} AND sku = #{sku}",
        "  AND available >= #{quantity}"
    })
    int decrease(@Param("tenantId") long tenantId,
                 @Param("sku") String sku,
                 @Param("quantity") int quantity);
}
```

`ON CONFLICT` handles conflict only on the specified request key. Another primary key or constraint violation is not blindly treated as the same request. This syntax is PostgreSQL-specific; see [INSERT/ON CONFLICT documentation](https://www.postgresql.org/docs/current/sql-insert.html).

Do not replace the unique constraint with a `SELECT` before insert. Two transactions can both see "not present"; the database must enforce uniqueness when they contend.

## 6. An attempt must finish its transaction before returning a result

```java
package com.example.reservations;

import java.util.Objects;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.TransactionIsolationLevel;

public class ReservationAttempt {
    private final SqlSessionFactory sqlSessionFactory;

    public ReservationAttempt(SqlSessionFactory sqlSessionFactory) {
        this.sqlSessionFactory = sqlSessionFactory;
    }

    public long execute(ReserveRequest request) {
        Objects.requireNonNull(request);

        try (SqlSession session = sqlSessionFactory.openSession(
                ExecutorType.SIMPLE, TransactionIsolationLevel.READ_COMMITTED)) {
            try {
                ReservationMapper mapper = session.getMapper(ReservationMapper.class);
                int inserted = mapper.insertIfAbsent(request);
                long resultId;

                if (inserted == 0) {
                    ReservationRow existing = mapper.findByRequestKey(
                            request.tenantId(), request.requestKey());
                    if (existing == null) {
                        throw new IllegalStateException("Unable to read existing request outcome");
                    }
                    if (!existing.sku().equals(request.sku())
                            || existing.quantity() != request.quantity()) {
                        throw new IllegalArgumentException(
                                "Request key already used for different payload");
                    }
                    resultId = existing.id();
                } else if (inserted == 1) {
                    if (mapper.decrease(request.tenantId(), request.sku(),
                            request.quantity()) != 1) {
                        throw new IllegalStateException("Insufficient stock or SKU missing");
                    }
                    resultId = request.reservationId();
                } else {
                    throw new IllegalStateException("Unexpected insert row count");
                }

                session.commit();
                return resultId;
            } catch (RuntimeException | Error failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

The example assumes plain MyBatis using JDBC transactions, with properly configured schema and Mapper. `SIMPLE` enables immediate row-count checks under normal execution.

READ COMMITTED is part of this PostgreSQL pattern's contract: when `ON CONFLICT DO NOTHING` encounters a request key created by another transaction, the statement may wait for that transaction's outcome; the subsequent SELECT reads the committed record if the conflict branch is taken. With a different isolation level, snapshot visibility and retry mechanics must be verified.

Within the allowed replay window, the result record must remain stable per application policy; do not delete/mutate reservations arbitrarily and expect the request key to always return the same outcome. Complex systems often need a dedicated idempotency record storing outcomes independently of the business entity's lifecycle.

`reservationId` is a candidate allocated by the application before the attempt runs. If the same request key already succeeded with another ID, the replay branch returns the **persisted ID**, not the new candidate ID. Payload comparison must cover all business-significant fields; this small example only has SKU and quantity.

## 7. Retry loop with allowlist, limits, and backoff outside the transaction

An illustrative retry wrapper for recognized PostgreSQL failures:

```java
package com.example.reservations;

import java.sql.SQLException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class PgTransactionRetry {
    private PgTransactionRetry() {}

    public static <T> T run(Supplier<T> freshTransactionAttempt) {
        int maxAttempts = 3; // Includes the initial attempt.
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);

        for (int attempt = 1; ; attempt++) {
            try {
                return freshTransactionAttempt.get();
            } catch (RuntimeException failure) {
                if (!isRetryablePgFailure(failure) || attempt >= maxAttempts) {
                    throw failure;
                }

                long remaining = deadline - System.nanoTime();
                long capMillis = Math.min(500L, 50L << (attempt - 1));
                long delayMillis = ThreadLocalRandom.current().nextLong(capMillis + 1);
                if (remaining <= 0
                        || TimeUnit.MILLISECONDS.toNanos(delayMillis) >= remaining) {
                    throw failure;
                }

                try {
                    Thread.sleep(delayMillis);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    IllegalStateException cancelled = new IllegalStateException(
                            "Stopped waiting to retry transaction", interrupted);
                    cancelled.addSuppressed(failure);
                    throw cancelled;
                }
                if (System.nanoTime() >= deadline) {
                    throw failure;
                }
            }
        }
    }

    private static boolean isRetryablePgFailure(Throwable failure) {
        for (Throwable cause = failure; cause != null; cause = cause.getCause()) {
            if (cause instanceof SQLException sqlException) {
                for (SQLException sql = sqlException; sql != null;
                        sql = sql.getNextException()) {
                    String state = sql.getSQLState();
                    if ("40001".equals(state) || "40P01".equals(state)) {
                        return true;
                    }
                }
            }
        }
        return false;
    }
}
```

How to combine them:

```java
ReserveRequest request = new ReserveRequest(
        900L, 10L, "REQ-123", "SKU-A", 2);

long reservationId = PgTransactionRetry.run(() -> attemptService.execute(request));
```

Each `execute` opens and terminates its own session. When the retry loop enters the wait step, the prior transaction has already been rolled back/closed per the attempt's contract.

This wrapper is a minimal policy for the stated database. It does not retry all connection errors, does not retry business errors, and does not treat all unique violations as transient. The two-second budget governs starting and waiting for the next attempt; it does not interrupt a running statement. Statement/transaction timeouts and upper-layer time limits must be configured to form a proper execution budget.

Jittered backoff helps tasks that just collided avoid retrying simultaneously at the exact same moment. An attempt cap prevents an infinite loop when the root cause remains unresolved.

## 8. With Spring, place retry outside each attempt's transaction boundary

Pattern prone to failure:

```java
@Transactional
public void process() {
    for (...) {
        // Hits transaction error and retries inside this same scope.
    }
}
```

A transaction that has failed or is marked rollback-only does not become clean merely because a loop continues. Retries must wrap an attempt having an appropriate transaction boundary, not sit inside the very transaction being retried.

You can use a separate bean with a transactional method called via proxy, or `TransactionTemplate` so each callback execution runs a transaction under the chosen configuration. If an outer transaction already exists, default propagation may cause attempts to join that scope; control the contract so each attempt truly gets a fresh transaction.

Do not add `REQUIRES_NEW` arbitrarily while ignoring that it commits independently from the outer business operation. If the intent is to retry an independent unit of work, design and verify that boundary alongside pool resources. Callback-based transaction management is described in [TransactionTemplate documentation](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html).

Exceptions from MyBatis-Spring may be translated/wrapped. Error classifiers should rely on preserved cause codes and the actual integration path, rather than matching translated message strings.

## 9. Ambiguous commit outcomes need request keys and reconciliation

Suppose the database committed reservation `900`, yet the connection dropped before the application received confirmation. If the application creates a new logical request and deducts stock again, the effect is duplicated.

Replaying with the same `(tenant_id, request_key)` enables recognizing the prior result. If the prior attempt committed, the conflict branch reads the outcome; if it rolled back, the new attempt can execute the work. This is why the identifier must be persisted in the same transaction as the business changes.

Even so, do not assume every network error can safely auto-retry immediately. Consider request state, deadlines, ambiguous-response policies, and how clients/workers reconcile. The retry wrapper above permits only the two stated SQLSTATE groups; it does not automatically classify all ambiguous commit errors.

A response saying "undetermined, check again using request key" can be more accurate than reporting definitive failure and prompting users to create an unrelated new request.

## 10. Idempotency key limits must be explicitly declared

A complete idempotency contract needs to specify:

| Aspect | Decision needed |
|---|---|
| Key scope | Per tenant, caller, operation type, or global? |
| Payload | How is same key with different payload rejected? |
| Stored result | Store ID, status code, or full response payload? |
| Retention window | How long is the key kept, and after expiration can a new effect occur? |
| In-flight state | Do concurrent calls wait, return status, or continue reconciling? |
| Failure outcomes | Are business errors stored to replay the same error? |
| Later mutations | Does canceling the entity or editing data erase request history? |

Do not use an in-memory cache on a single instance instead of a unique constraint or durable store when multiple instances can handle the same request. Caching can aid speed, but does not protect across process restarts or concurrent requests elsewhere.

Nor should a request key accidentally be regenerated on every attempt. A fresh key causes the system to treat a caller's retry as a brand-new request.

## 11. Off-database side effects must not be re-executed arbitrarily

Inside a retry callback, avoid sending notifications, writing files, or calling side-effecting APIs without dedicated duplicate protection. Database rollback does not retract side effects that already occurred.

You can write an outbox event in the same business transaction and have a worker publish it after commit. Both the worker and receiver still need event/request identification to tolerate duplicate delivery. "After commit" does not mean the receiver is guaranteed to see the event only once.

If an external API supports an idempotency key, preserve the key and payload strictly per that API's contract. Do not assume a local database unique key automatically protects external systems.

## 12. Avoid multiplying retry counts across layers

A system where the gateway retries three times, the service retries three times, and a background job retries three times can trigger far more executions than a single-layer designer anticipated.

Pick one owner for retrying a given error, share time budgets, and preserve the request key across replays. Metrics should capture relevant request keys/correlation IDs, attempt counts, error categories, backoff durations, transaction durations, and final outcomes.

Do not count only "successful retries." A high retry rate can signal hot resources, long transactions, poor lock ordering, or a missing constraint/write protocol. Retry is part of contention handling, not a replacement for fixing root causes.

## 13. Verifying with intentional errors and contention

| Scenario | Result to verify |
|---|---|
| Same key, same payload called twice | Same outcome, stock deducted only once |
| Two concurrent calls with same key | Unique constraint plus transaction prevent double effect |
| Same key, different payload | Rejected; prior outcome is not reused for different payload |
| Error after inserting reservation but before commit | No committed reservation or standalone stock deduction |
| Serialization failure/deadlock reproduced on target DB | Old attempt ends; new attempt re-reads and re-writes full logic |
| Insufficient stock | Not looped pointlessly by technical retry logic |
| Commit succeeded but response lost | Replay with same key retrieves persisted result |
| Attempt cap or deadline exhausted | Stops retrying and reports appropriate status |
| Thread interrupted during backoff | Stops waiting and preserves interrupt flag |
| Worker publishes outbox twice | Consumer/receiver does not create out-of-contract effects |

Cases involving deadlocks, SQLSTATEs, snapshots, and commits need an appropriate database/driver environment. Mocking Mappers can test part of the control flow, yet does not prove unique keys and two real transactions coordinate properly.

When checking final state, use an independent session/connection after the transaction boundary finishes. Inspect both business data and request markers to catch cases that returned the right result while still creating duplicate side effects.

A good retry design has clear scope, error allowlists, and budgets; a good idempotency design keeps request identity and outcome in a durable contract. Combining both with a fresh session per attempt lets a MyBatis application handle contention and replays while keeping SQL and business effects under control.