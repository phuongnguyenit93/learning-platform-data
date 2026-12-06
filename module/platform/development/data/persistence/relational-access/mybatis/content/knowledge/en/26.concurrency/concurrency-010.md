# Retrying the Entire Transaction on Recoverable Conflicts

Some concurrency conflicts can be resolved by re-running the work: deadlocks, serialization failures, or a version check indicating data changed before updating. However, what usually needs retrying is the **entire transaction**—including reading data, evaluating conditions, and writing changes—not merely the final SQL statement that failed.

The retry loop must sit outside each attempt's transaction boundary. When an attempt fails, that transaction must be closed and its resources released before a new attempt starts. Catching an error and looping inside the same session/transaction risks reusing corrupted state or stale data.

## 1. Distinguishing retryable errors from business failures

| Failure type | Typical appropriate handling |
|---|---|
| Deadlock where the DB aborts one transaction | Can retry the whole transaction with a limit |
| Serialization failure | Can retry the whole transaction per DB semantics |
| Optimistic conflict on a recomputable operation | Can re-read and retry if business rules permit |
| Insufficient stock per latest state | Return a business error; do not blindly retry |
| Invalid input, bad SQL, missing permissions | Fix input/configuration/code; retrying will not help |
| Unique key already belongs to another request | Handle conflict/idempotency per contract |
| Connection lost around commit, outcome unknown | Reconcile or rely on idempotency; do not assume rollback |

Do not catch every `RuntimeException`, `DataAccessException`, or exception with "transient" in its name and retry unconditionally. Classify based on DB/driver mechanics and business semantics.

An optimistic conflict when a user submits an old form version may need to return a conflict for review rather than overwriting after reading the new version. Retryability is a business decision, not purely a technical trait of an exception.

## 2. Why must data be re-read?

Example of a transaction wanting to reserve 3 items:

```text
Attempt 1:
  Reads stock = 5, version = 10
  Another transaction changes stock
  UPDATE ... WHERE version = 10 -> no update
```

Simply repeating the same UPDATE with version 10 keeps the stale condition. Updating the version while keeping all pre-computed decisions can ignore a valid business change.

A fresh attempt needs:

```text
New transaction
  -> read latest stock/version
  -> verify 3 are still available
  -> compute appropriate decision
  -> perform controlled update
  -> commit
```

If latest stock is now only 1, the right result is a business failure, not retrying until negative deduction becomes possible.

## 3. Wrong pattern: retry loop inside @Transactional

```java
@Transactional
public void reserve(Command command) {
    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            executeBusinessSteps(command);
            return;
        } catch (RuntimeException ex) {
            if (!isRetryable(ex)) {
                throw ex;
            }
        }
    }
}
```

Loop iterations inside this method body usually remain inside the same transaction created by the outer proxy. After an error:

- The DB may require a rollback before allowing further work.
- The transaction may already be marked rollback-only.
- Local cache or executor state may be unsuitable for reuse.
- Changes made prior to the failing statement may still belong to the old transaction.

Even if a specific DB permits continuing after a particular error type, this is not a sound general-purpose transaction retry structure.

## 4. Proper structure: outer coordinator, inner worker transaction

```mermaid
flowchart TD
    C[Non-transactional coordinator] --> A[Start attempt via worker bean]
    A --> T[New transaction]
    T --> R[Read, check, write]
    R --> Q{Completed successfully?}
    Q -->|Yes| S[Commit and return success]
    Q -->|No| B[Rollback and release resources]
    B --> E{Retryable error and budget remaining?}
    E -->|No| F[Return failure]
    E -->|Yes| W[Wait backoff outside transaction]
    W --> A
```

The worker must be invoked through the Spring bean proxy. Calling `this.executeOnce()` inside the same bean does not create a new transaction boundary in the standard proxy model.

The coordinator's catch block must cover the proxy call itself, because errors can surface at commit time after the worker method body has returned.

## 5. An optimistic mapper suited for the retry example

Schema assumed to have:

```text
stock(
  product_id: primary key,
  available_quantity: non-negative quantity,
  version: non-null version number
)
```

Mapper:

```java
public interface StockMapper {
    StockRow findForAttempt(
        @org.apache.ibatis.annotations.Param("productId") long productId
    );

    int decreaseWithVersion(
        @org.apache.ibatis.annotations.Param("productId") long productId,
        @org.apache.ibatis.annotations.Param("quantity") int quantity,
        @org.apache.ibatis.annotations.Param("expectedVersion") long version
    );
}
```

XML:

```xml
<mapper namespace="com.example.stock.StockMapper">
    <resultMap id="stockMap" type="com.example.stock.StockRow">
        <id property="productId" column="product_id"/>
        <result property="availableQuantity" column="available_quantity"/>
        <result property="version" column="version"/>
    </resultMap>

    <select id="findForAttempt" resultMap="stockMap" useCache="false">
        SELECT product_id, available_quantity, version
        FROM stock
        WHERE product_id = #{productId}
    </select>

    <update id="decreaseWithVersion">
        UPDATE stock
        SET available_quantity = available_quantity - #{quantity},
            version = version + 1
        WHERE product_id = #{productId}
          AND version = #{expectedVersion}
          AND available_quantity &gt;= #{quantity}
    </update>
</mapper>
```

`StockRow` has matching accessors for the properties above. The read statement disables second-level cache so a fresh attempt reads data in its own transaction. A new session also prevents carrying over local cache from the previous attempt.

The example assumes an executor that executes DML immediately, such as SIMPLE. With BATCH, the return value from an update method is not necessarily the final affected row count; flush points and error detection must be designed differently.

## 6. Worker executes exactly one attempt

The command can use an immutable record on Java versions that support records:

```java
public record ReserveCommand(long productId, int quantity) {
}
```

Exception classifying technical conflicts in this example:

```java
public class RetryableStockConflict extends RuntimeException {
    public RetryableStockConflict(long productId) {
        super("Stock changed while processing product " + productId);
    }
}
```

Worker:

```java
@org.springframework.stereotype.Service
public class StockAttemptService {
    private final StockMapper mapper;

    public StockAttemptService(StockMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional(
        transactionManager = "appTransactionManager"
    )
    public void reserveOnce(ReserveCommand command) {
        if (command.quantity() <= 0) {
            throw new IllegalArgumentException("quantity must be greater than 0");
        }

        StockRow current = mapper.findForAttempt(command.productId());
        if (current == null) {
            throw new IllegalStateException("No stock record found");
        }
        if (current.getAvailableQuantity() < command.quantity()) {
            throw new IllegalStateException("Insufficient stock");
        }

        int changed = mapper.decreaseWithVersion(
            command.productId(), command.quantity(), current.getVersion()
        );
        if (changed != 1) {
            throw new RetryableStockConflict(command.productId());
        }
    }
}
```

In this example, a conflict after the read step can be retried to evaluate conditions from scratch. If a later attempt observes insufficient stock, it throws a business error that does not belong to the retryable set.

The worker contains no loop and never calls `commit()`/`rollback()` on `SqlSessionTemplate`. Exceptions propagate out so Spring completes the transaction before the coordinator decides on the next attempt.

## 7. Classifying errors per a specific policy

There is no single universal SQLState list sufficient for all DBs and business domains. The example below illustrates only one policy for PostgreSQL along with the application-defined conflict:

```java
@org.springframework.stereotype.Component
public class RetryClassifier {
    public boolean isRetryable(Throwable failure) {
        var pending = new java.util.ArrayDeque<Throwable>();
        java.util.Set<Throwable> seen = java.util.Collections.newSetFromMap(
            new java.util.IdentityHashMap<Throwable, Boolean>()
        );
        pending.add(failure);

        while (!pending.isEmpty()) {
            Throwable current = pending.removeFirst();
            if (!seen.add(current)) {
                continue;
            }
            if (current instanceof RetryableStockConflict) {
                return true;
            }
            if (current instanceof java.sql.SQLException sql) {
                String state = sql.getSQLState();
                if ("40001".equals(state) || "40P01".equals(state)) {
                    return true;
                }
                if (sql.getNextException() != null) {
                    pending.add(sql.getNextException());
                }
            }
            if (current.getCause() != null) {
                pending.add(current.getCause());
            }
        }
        return false;
    }
}
```

For PostgreSQL, the codes in the example represent serialization failure and deadlock. Inspecting the cause chain / JDBC exceptions avoids relying entirely on the outermost exception class name after MyBatis-Spring exception translation.

This is a narrow policy; it does not automatically retry all network errors, timeouts, or integrity violations. Projects using other DBs need an appropriate classifier tested against real errors from the target driver.

## 8. Coordinator places the loop outside the transaction

```java
@org.springframework.stereotype.Service
public class StockRetryService {
    private static final int MAX_ATTEMPTS = 3;

    private final StockAttemptService worker;
    private final RetryClassifier classifier;

    public StockRetryService(StockAttemptService worker,
                             RetryClassifier classifier) {
        this.worker = worker;
        this.classifier = classifier;
    }

    public void reserve(ReserveCommand command) {
        if (org.springframework.transaction.support
                .TransactionSynchronizationManager
                .isActualTransactionActive()) {
            throw new IllegalStateException(
                "Retry coordinator must be called outside an active transaction"
            );
        }

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try {
                worker.reserveOnce(command);
                return;
            } catch (RuntimeException ex) {
                if (!classifier.isRetryable(ex) || attempt == MAX_ATTEMPTS) {
                    throw ex;
                }
                backoff(attempt);
            }
        }
    }

    private void backoff(int failedAttempt) {
        long upperBoundMillis = Math.min(
            500L, 50L * (1L << (failedAttempt - 1))
        );
        long delayMillis = java.util.concurrent.ThreadLocalRandom.current()
            .nextLong(upperBoundMillis + 1);
        try {
            Thread.sleep(delayMillis);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Retry task was interrupted", ex);
        }
    }
}
```

Three attempts means one initial try and up to two retries. The constants and backoff are small illustrative bounds; choose values matching the system's latency and load requirements.

The coordinator has no enclosing transaction and verifies this contract right at the start of the method. Each call to the worker through its proxy with `REQUIRED` creates a fresh transaction when none is active, and completes it before returning or throwing.

The backoff wait occurs after the attempt has failed through the proxy, not inside an open transaction holding locks.

## 9. Why not just put REQUIRES_NEW everywhere?

`REQUIRES_NEW` can force each worker call into an independent transaction, yet if the coordinator is called in the middle of a larger business transaction, inner commits will not roll back with the outer transaction.

That can violate the contract that "the whole use case succeeds or fails together." The outer transaction may also still be holding connections/locks while the inner transaction needs resources.

The example above rejects ambient transactions so the structure remains easy to reason about. If an architecture needs to retry a larger use case, put **that entire use case** inside the worker transaction and place the coordinator outside it, rather than splitting one statement out to commit independently.

`TransactionTemplate` is another way to express individual attempts. Still, if the template joins an existing transaction, an outer loop around the callback does not necessarily create new transactions. Both propagation and external invocation paths must be controlled.

## 10. If using retry annotations, check interceptor ordering

A retry library can condense the loop, yet the structural requirement stays the same:

```text
Retry advice
    -> Transaction advice
        -> Body of one attempt
```

Each retry must pass through the mechanism that creates and completes a new transaction. If transaction advice wraps outside retry advice, attempts can end up trapped inside one shared transaction.

Do not deduce ordering solely from annotation placement in source code. Inspect advice configuration, proxies, and test actual failures. Separating coordinator and worker into two beans generally keeps boundaries clearer and less reliant on guesswork.

Self-invocation can also prevent retry or transaction annotations from being applied as expected in a proxy model.

## 11. Do not carry failed state into the next attempt

Each attempt must use fresh state:

- Re-read data needed for decisions.
- Use a fresh session/transaction.
- Do not retain an old version inside a mutated entity.
- Do not reuse an unfinished BATCH queue.
- Do not accumulate changes into a mutable command across iterations.

A command can hold immutable intent, such as "reserve 3 items," while the DB data used to fulfill that intent must be read within the current attempt.

If there is a request ID or idempotency key, it usually must remain stable across retry attempts of the same request. Generating a new key per attempt can destroy the ability to recognize the same work if an error happens around commit.

## 12. Retries do not undo side effects outside the transaction

Inside the worker:

```java
mapper.update(...);
externalClient.send(...);
// Then the transaction hits a serialization failure or deadlock.
```

JDBC rollback does not retract the external call. Retrying the entire worker may resend the message or duplicate the side effect.

Strategies to consider based on requirements:

- Keep only replayable transactional operations inside the worker.
- Write an outbox record in the same transaction for later processing.
- Use idempotency keys that the recipient genuinely supports.
- Publish results only after the required commit boundary has completed.

Do not promise exactly-once behavior merely because each attempt has a transaction. JDBC boundaries do not span external systems.

## 13. Ambiguous commit outcomes require a different policy

Deadlocks and serialization failures where the transaction is known not to have completed may be suitable for retry. However, a connection drop after the DB already accepted a commit can leave the caller uncertain whether data was saved.

Automatically re-running a non-idempotent operation can produce duplicate effects. Use request keys, constraints, state reconciliation, or business mechanisms to determine the outcome.

Therefore, do not lump every `SQLException` or every connection error into the example's retry group. The classification policy should state clearly what evidence permits treating the previous attempt as aborted or safely replayable.

## 14. Bound total time budget and avoid load amplification

Beyond attempt counts, a system may need a total time limit covering:

```text
Connection wait time
+ transaction execution time
+ lock wait time
+ backoff between attempts
```

If each attempt has a long timeout, three attempts can far exceed the deadline acceptable to the caller. Once the budget expires or the task is cancelled, do not start a new attempt.

Jittered backoff prevents contending requests from retrying in lockstep, yet does not add processing capacity to the DB. Under sustained overload, retries can worsen load.

Avoid uncoordinated multi-layer retries. Three retries in the client combined with three retries in the service can generate far more transactions than operators expect.

## 15. Testing both transaction structure and error policy

Tests should distinguish:

| Case | Expectation |
|---|---|
| First attempt conflicts, second succeeds | Re-reads data and completes in a new transaction |
| Insufficient stock | Does not retry since it is a business outcome |
| Error outside classifier | Propagates error immediately |
| Persistent conflicts | Stops at exact attempt/budget limit |
| Interrupted during backoff | Preserves interrupt status and cancels task |
| Error during commit via proxy | Coordinator observes it and applies the right policy |
| Coordinator called inside an outer transaction | Rejects or handles per chosen architectural contract |
| Replayed side effects | Does not create duplicates outside policy |

Unit tests can verify the classifier, worker invocation counts, and stop decisions without real sleeping; waits can be abstracted when deeper testing is needed. Integration tests should trigger real conflicts on the target DB to verify exceptions, rollbacks, and fresh sessions.

Do not merely assert that the worker was called multiple times. Prove that changes from failed attempts are gone, data was re-read, and the final state satisfies invariants.

Transaction retry is a conditional recovery tool. It works effectively when each attempt is an isolated completed unit, errors are narrowly classified, business intent can be re-evaluated, and all side effects have an explicit replay contract.
