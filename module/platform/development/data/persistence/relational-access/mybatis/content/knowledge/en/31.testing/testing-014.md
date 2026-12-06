# Checking Differences Between Test Rollbacks and Real Commit Behavior

An integration test wrapped in a transaction that rolls back isolates data and keeps suites easy to re-run. However, that test does not automatically prove the application commits successfully in real environments.

With MyBatis, a statement might only be queued in a batch, a constraint might be checked only at commit, caches follow transaction lifecycles, and `AFTER_COMMIT` callbacks never fire in rollback tests. A framework-managed test transaction can also conceal that a service lacks a proper transaction boundary of its own.

Distinguish SQL running inside a test transaction from a use case completing its own transaction and publishing data cleanly.

## 1. There are several distinct boundaries

```text
Mapper method call
    → SQL prepared or queued in batch
    → SQL executed/flushed
    → service logic returns
    → transaction manager commits
    → post-commit work runs
    → other transactions/connections observe data.
```

Not every application has every step separated, yet you should never assume all of them happen the moment a mapper method returns.

| Observation | What it proves | What it does not prove on its own |
|---|---|---|
| Mapper returns normally | Call raised no error at that point | SQL ran if using batch; transaction committed |
| Query in same transaction sees data | Transaction sees its own changes per config | Other transactions can see the data |
| Rollback test passes without error | Steps ran cleanly within rollback scenario | Commit and deferred constraints succeed |
| Service returns under outer test transaction | Method logic completed inside outer transaction | Service opens/completes its own transaction properly in production |
| Independent connection reads after use case | Data published in database per scenario | All callbacks or external integrations completed |

A good test chooses the boundary matching what it claims to verify.

## 2. Test transactions can mask missing service boundaries

Consider:

```java
@SpringBootTest
@Transactional
class OrderServiceTest {
    @Autowired
    private OrderService service;

    @Test
    void createsOrder() {
        service.create(...);
        // Read and assert inside the same test transaction.
    }
}
```

If the service uses standard propagation, it can join the transaction opened by the test. When the test ends, the framework rolls that transaction back.

Even if the service is missing transaction configuration required in production, operations inside the test still share the outer transaction. The test fails to catch that production could commit partially.

This is not a reason to abandon transactional tests. It simply shows those tests verify behavior inside an existing transaction, which differs from proving the service owns the use case's transaction boundary.

To verify the real boundary, use a scenario with no outer test transaction performing that job on the service's behalf.

## 3. Example of a constraint checked at commit

The following example uses PostgreSQL and a foreign key declared deferrable:

```sql
CREATE TABLE commit_test_customer (
    id BIGINT PRIMARY KEY
);

CREATE TABLE commit_test_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_commit_test_order_customer
        FOREIGN KEY (customer_id)
        REFERENCES commit_test_customer(id)
        DEFERRABLE INITIALLY DEFERRED
);
```

Not all constraints behave this way. This example intentionally uses a constraint checked at the transaction boundary to highlight what rollback tests miss.

Mapper:

```java
package com.example.commitcheck;

import org.apache.ibatis.annotations.Param;

public interface CommitOrderMapper {
    int insert(
        @Param("id") long id,
        @Param("customerId") long customerId
    );
}
```

XML:

```xml
<mapper namespace="com.example.commitcheck.CommitOrderMapper">
  <insert id="insert">
    INSERT INTO commit_test_order (id, customer_id)
    VALUES (#{id}, #{customerId})
  </insert>
</mapper>
```

Spring service:

```java
@Service
public class CommitOrderService {
    private final CommitOrderMapper mapper;

    public CommitOrderService(CommitOrderMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public void create(long id, long customerId) {
        mapper.insert(id, customerId);
    }
}
```

Suppose customer 404 does not exist. The INSERT may not fail immediately because the constraint is deferred. If the transaction rolls back before commit, the commit-time failure condition is never tested like a real commit.

## 4. A passing rollback test can still give insufficient proof

The snippet below intentionally illustrates a weak test relative to commit requirements:

```java
@SpringBootTest
@Transactional
class DeferredConstraintRollbackTest {
    @Autowired
    private CommitOrderService service;

    @Test
    void onlyChecksTheCallInsideTheTestTransaction() {
        assertDoesNotThrow(() -> service.create(900L, 404L));
    }
}
```

With the fixture described and proper deferral setup, the method can complete inside the test transaction, which then rolls back. That does not mean order 900 can commit with a non-existent customer.

If you switch database engines, change the constraint, or alter flush timing, the error may surface earlier. Therefore, verify this behavior on the database and configuration the application relies on rather than assuming deferred checks behave identically across all SQL engines.

## 5. Test commits by running the use case without an outer test transaction

A real test must invoke the Spring-managed bean so the service's transaction advice applies. In the example below, the test class has no outer `@Transactional`.

```java
@SpringBootTest
class CommitOrderServiceIntegrationTest {
    @Autowired
    private CommitOrderService service;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void reportsTheDeferredConstraintFailureAtTheUseCaseBoundary() {
        RuntimeException error = assertThrows(
            RuntimeException.class,
            () -> service.create(900L, 404L)
        );

        assertEquals("23503", sqlStateOf(error));
        assertEquals(
            Long.valueOf(0L),
            jdbc.queryForObject(
                "SELECT COUNT(*) FROM commit_test_order WHERE id = ?",
                Long.class,
                900L
            )
        );
    }

    private static String sqlStateOf(Throwable error) {
        Throwable current = error;
        for (int depth = 0; current != null && depth < 12; depth++) {
            if (current instanceof java.sql.SQLException sqlError) {
                return sqlError.getSQLState();
            }
            current = current.getCause();
        }
        return null;
    }
}
```

SQLSTATE `23503` is the expected PostgreSQL foreign-key violation in this scenario. The outer exception wrapper can depend on transaction manager and integration layers, so the test verifies both failure at the use-case call and the underlying database cause rather than accepting any arbitrary error.

Fixtures must ensure customer 404 and order 900 do not already exist. Tests must run against an isolated test database with dedicated cleanup, since automatic full-test rollback is no longer active.

In a separate success test, insert a valid customer and invoke the service:

```java
jdbc.update("INSERT INTO commit_test_customer (id) VALUES (?)", 1L);

service.create(901L, 1L);

assertEquals(
    Long.valueOf(1L),
    jdbc.queryForObject(
        "SELECT COUNT(*) FROM commit_test_order WHERE id = ?",
        Long.class,
        901L
    )
);
```

Reading via JDBC outside the completed transaction avoids MyBatis local caching and observes published data. The pool may physically reuse connections; what matters is that the read no longer sits inside the transaction that created the data.

## 6. Commit happens outside the transactional method body

In standard Spring proxy setups:

```text
Caller
    → Transaction advice starts or joins transaction
        → Service body executes
        → Service body returns
    → Transaction advice commits if this is the completion boundary
    → Caller receives return value or commit error.
```

A log inside the service body like "created successfully" can execute before commit. With deferred constraints or commit failures, the use case can still fail after that log line.

Similarly, a `try/catch` wrapping only the mapper call inside the method will not catch errors thrown when transaction advice commits after the method returns. Error classification must account for the real boundary rather than assuming every database failure surfaces at the INSERT statement.

If you instantiate the service with `new`, self-invoke a method on `this`, or bypass the required proxy, annotations may not produce the behavior the test assumes it checks. Boundary tests must follow the application's real call path.

## 7. Use TestTransaction, Commit, and Rollback according to your goal

Spring Test provides mechanisms for managing test transactions. They are useful, yet offer different scopes of proof.

### TestTransaction

Inside an active test-managed transaction, you can explicitly end it with a commit:

```java
TestTransaction.flagForCommit();
TestTransaction.end();
```

After ending it, the test can observe data from another transaction/connection. To assert on errors raised when the test transaction commits, place assertions around the ending step itself.

However, the service may still have joined an outer test transaction. That scenario proves the statements and commit effects of that transaction, not yet that the service establishes its own boundary cleanly with no caller transaction.

### @Commit or @Rollback(false)

These annotations instruct the framework to commit the test transaction on completion. Because commit can occur after the test method body returns, assertions around `service.create(...)` inside the test method will not catch commit-time errors.

You can use `@AfterTransaction` or another post-transaction observation hook, provided you know exactly when commit runs and when data is inspected.

### Clean up committed data

Once committing, data is no longer automatically rolled back under the original model. You need cleanup, isolated schemas/databases, or another reproducible fixture strategy.

Never commit test data into a database used by humans or unrelated test suites. Test environment isolation is part of test design.

## 8. Batches: flush and commit are two separate steps

With `ExecutorType.BATCH`, mappers queue statements into batches. SQL and some errors may surface only when the batch flushes.

```text
Mapper call
    → enqueue statement
    → flushStatements / pre-commit flush
    → driver executeBatch
    → database commit
```

A rollback can discard un-flushed statements, meaning the test never even executed the SQL it thought it tested.

To prove batch SQL is valid, execute the batch flush per configuration. To prove the transaction completes, still run a real commit afterward. Flushing does not make changes committed.

MyBatis does not use dirty checking like entity-managing ORMs. Understand MyBatis's actual batch APIs and lifecycles instead of calling "flush" out of habit from other frameworks.

With MyBatis-Spring, the transaction manager and integration synchronization orchestrate steps appropriately. Never call commit manually on `SqlSessionTemplate` as if it were an unmanaged JDBC session.

## 9. Rollback-only can surface only at the end of the use case

An inner transactional method can mark a shared transaction rollback-only upon failure. An outer method catching the exception and continuing does not restore the transaction to a committable state.

At the outer completion boundary, the system may raise an error such as `UnexpectedRollbackException` depending on configuration and execution flow. A test that always rolls back externally may miss that commit-time failure path.

Scenarios should identify:

- Where the error occurs and which methods are transactional via proxies.
- Whether methods share a transaction or open a new one.
- Which exceptions are caught.
- Whether the caller ultimately sees success or failure when the transaction ends.
- Which data actually committed.

Never treat the absence of an exception inside a service method body as proof that all updates persisted.

## 10. AFTER_COMMIT, caches, and outboxes are not proved by rollback tests

### Transactional events

A listener configured for `AFTER_COMMIT` is meant to run only after a successful commit. Standard rollback tests never exercise that success path.

Dedicated tests should confirm:

- The event is published inside the right transaction.
- The listener runs only per the commit contract.
- Rollbacks never trigger forbidden side effects.
- Post-commit errors or retries are handled as designed.

If the listener writes new data, it needs an appropriate transaction boundary of its own; never assume post-commit callbacks still share an active writable transaction like before.

### Cache

Pending cache entries or invalidations finalize on commit/rollback. A test reading only inside the same session does not check whether other sessions receive fresh cache entries or stale data.

Observe from a fresh session and, where needed, count real SQL queries to distinguish database hits from cache hits. If database commit fails, also verify caching does not produce results violating the application contract.

### Outbox

If a use case writes an outbox record alongside business data, rollback tests can prove both records cancel together. A commit test must prove both become visible to the event-relay process.

Sending emails, HTTP calls, or other non-database effects do not automatically roll back with a JDBC transaction. Tests should use observable hooks or appropriate doubles for external effects, verifying execution timing per design.

## 11. Sequences and IDs do not necessarily revert on rollback

Do not assume rollback returns every part of the database to its prior arithmetic state. ID generators or sequences can stay advanced after an aborted transaction depending on database mechanics.

Therefore:

- Never require gap-free sequential IDs unless the product explicitly enforces that contract.
- Never hardcode "the next ID must be 1" just because an earlier test rolled back.
- Verify generated keys are assigned accurately and linked to the right objects rather than relying on incidental sequential numbers.

Business counters requiring strict continuity or legal sequencing cannot be derived merely from auto-increment/sequence choices. They need dedicated design and verification per system requirements.

## 12. Test transactions do not propagate automatically to separate threads or HTTP servers

### Real HTTP

In tests booting a server on a port and sending HTTP requests, requests typically run on server threads. A transaction bound to the test thread does not wrap the request's transaction.

Requests can commit data even when the test method later rolls back its own thread's transaction. Verify published state and clean up in an end-to-end style instead of relying on test annotations to undo server-side writes.

### Async and executors

Tasks running on other threads do not join the current thread's transaction by default. Verify context propagation and the task's own transaction boundaries.

### Timeouts running on another thread

Preemptive timeout mechanisms can execute test code on a separate thread. If tests rely on thread-bound transactions, understand that interaction rather than assuming assertions still run inside the initial transaction.

These differences can leave orphaned data behind—or conversely make a test observe a different transaction without realizing it.

## 13. Observe commits from outside the transaction under test

A clear verification flow:

```mermaid
sequenceDiagram
    participant T as Test without outer transaction
    participant S as Proxied service
    participant DB as Database
    participant O as Independent observer
    T->>S: Invoke use case
    S->>DB: Start transaction and execute SQL
    S->>DB: Commit or roll back
    S-->>T: Return final result or error
    T->>O: Read post-use-case state
    O->>DB: Query in separate transaction unit
    DB-->>O: Published data
    O-->>T: Result for assertions
```

The observer can be direct JDBC, a fresh transaction, or an appropriate read API. When using Mappers, check whether local cache and second-level cache could influence observations.

Concurrency tests need explicit synchronization points so the reader knows the writer committed before inspecting. Never replace clear completion signals with arbitrary sleeps.

When the system uses replicas or eventual consistency, configure readers and expectations per contract. Reading from an un-updated replica tests replication lag, not whether the write transaction committed.

## 14. Pick a meaningful set of commit tests

You do not need to turn every test into a commit test. Keep rollback tests for most mapping, basic SQL, and fixture cases, while adding commit tests in high-risk areas:

| Risk | Commit scenarios to include |
|---|---|
| Deferred constraints | Error surfaces at use-case boundary and no data publishes |
| Service transactions | Multiple writes commit together; mid-way error rolls back per contract |
| Batching | SQL flushes and commit/rollback outcomes are right |
| Rollback-only | Caller receives final failure rather than false success |
| AFTER_COMMIT | Effects fire on commit and stay silent on rollback |
| Cross-session cache | Fresh readers see updated values after committed writes |
| Outbox | Business data and outbox rows publish atomically |
| HTTP/async | Real task transactions are verified, with explicit data cleanup |

Tests must use a database and driver matching the feature under test. An engine lacking the same deferred constraints or transaction semantics cannot prove target-engine behavior.

## 15. How to state test results accurately

Distinguish:

```text
Executed statements and verified data inside a rolled-back transaction.

Invoked use case across real transaction boundary and observed post-commit data.

Verified post-commit side effects or state after commit failure.
```

These three claims carry different weight as evidence. A rollback test can be very valuable, yet must never be cited as proof for steps it never executed.

With MyBatis, pin down when mappers run, batches flush, the transaction manager completes, and separate sessions observe data. Only when tests cross those exact boundaries do passing results reflect the commit behavior the application depends on in production.