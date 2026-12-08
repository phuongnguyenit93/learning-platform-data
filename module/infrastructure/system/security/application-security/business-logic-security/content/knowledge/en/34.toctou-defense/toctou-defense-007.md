# TOCTOU regression test

## 1. Lesson objectives

In the **TOCTOU Defense** chapter of the business logic security module, a fix has lasting value only when tests catch regressions of the bug. This lesson shows how to turn a “two requests both pass the check” scenario into a regression test with a controllable execution schedule and pass/fail criteria grounded in committed data.

After this lesson, you will be able to:

- Clearly state the business invariant that a race condition can break.
- Place synchronization points accurately between the check step and data-use step.
- Verify per-request outcomes, final data state, and side effects.
- Distinguish resource contention tests from idempotency tests.
- Extend scenarios to permission revocation, price changes, and approval invalidation.
- Integrate tests into CI with timeouts, isolated data, and useful diagnostics.

The walkthrough uses Java, JDBC, JUnit 5, and PostgreSQL. The testing approach applies to other stacks, though locking and isolation behavior must be verified against the actual database engine.

## 2. What must a regression test catch?

TOCTOU is a situation where a program checks a resource's state, then uses the resource after that state has changed, rendering the check result invalid. This weakness pattern is described in [MITRE CWE-367](https://cwe.mitre.org/data/definitions/367.html).

In business logic, the “resource” may be promo code uses, account balance, refund quota, order status, object permissions, or an approved content version.

Consider a promo code with exactly one remaining use:

~~~java
// Illustrates the buggy implementation; do not use as a fix.
int remaining = repository.readRemaining(couponId);

if (remaining <= 0) {
    return SOLD_OUT;
}

repository.setRemaining(couponId, remaining - 1);
repository.insertRedemption(couponId, actorId);
return GRANTED;
~~~

If two transactions both read 1, both can write 0 and both insert redemption records. The remaining count stays non-negative, yet the system granted two benefits from one use.

Bug-triggering schedule:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: Read remaining
    DB-->>A: 1
    B->>DB: Read remaining
    DB-->>B: 1
    Note over A,B: Both passed the check
    A->>DB: Write remaining = 0, insert redemption A
    A->>DB: COMMIT
    B->>DB: Write remaining = 0, insert redemption B
    B->>DB: COMMIT
    Note over DB: remaining = 0 yet 2 redemptions exist
~~~

A good regression test must reproduce this schedule on the buggy version and detect that granted benefits exceed initial uses. Checking only “no exception thrown” or “remaining is non-negative” will miss the bug.

## 3. Write the contract before writing concurrent threads

### 3.1. Invariants and allowed outcomes

Suppose data is isolated for a fresh promo code:

- Initially has one use.
- Each valid request consumes exactly one use and creates exactly one redemption.
- No top-ups, refunds, or redemption deletions happen during the test.
- Two valid users send two independent business requests.
- No infrastructure faults are intentionally injected in this scenario.

Let R be remaining uses and N be committed redemptions for that promo code. The invariants are:

~~~text
R >= 0
N <= 1
R + N = 1
~~~

After both requests terminate normally, the exact expectation is:

~~~text
GRANTED count  = 1
SOLD_OUT count = 1
R              = 0
N              = 1
~~~

Both sides of the contract must be checked. If all requests are rejected, data may look safe while valid functionality is broken. If a request returns an error after still creating a redemption, counting return values alone will also miss the discrepancy.

### 3.2. Distinguish independent requests from retries

| Scenario | Relationship between requests | Key expectation |
|---|---|---|
| Contending for last use | Two independent operations, possibly using different idempotency keys | Only one operation is granted the use |
| Resending same operation | Same principal, same key scope, same canonical payload | Creates no extra business effect |
| Reusing key with different payload | Same key scope but different content | Conflict detected per API contract |
| Two different users using same key string | Depends on system-defined key scoping | Never leaks data or results across principals |

For an API supporting idempotent replay, two success responses for the same operation may be completely valid. What must hold is the same business outcome and a single committed effect.

Conversely, key-based deduplication alone does not protect the last use when two requests use two different keys.

## 4. Control execution schedule instead of hoping for a race

### 4.1. Why sleep and concurrent firing are insufficient

Two threads starting close together does not mean they cross the TOCTOU window together. One thread can read, update, and commit before the other even gets a connection.

The following practices give a false sense of concurrency testing with weak proof:

- Calling twice sequentially on the same thread.
- Adding a sleep hoping the other request reaches the right spot.
- Sending many requests through a connection pool with only one available connection.
- Running two tasks inside a single fixture-managed transaction.
- Using only a mock repository without executing database contention behavior.

You need a **synchronization point after the vulnerable read**, not just a shared starting line.

### 4.2. Controlled test schedule

When protecting via conditional update, the desired schedule is:

1. A reads `remaining = 1` and pauses at the test hook.
2. B reads `remaining = 1` and also pauses at the hook.
3. The coordinator thread confirms both reached the exact point.
4. The coordinator opens the gate so both proceed.
5. The database arbitrates the two update operations.
6. Wait for both transactions to finish, then read state via a fresh connection.

In Java, `CountDownLatch` can act as the “two workers ready” counter and the “allow proceeding” gate. It is single-use; each test run must create fresh latches. See [Java SE 21 CountDownLatch documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CountDownLatch.html).

Test hooks only coordinate execution schedules. They must never replace protective SQL, swallow errors, or force all outcomes to succeed.

In applications containing test hooks, normal runtime uses a no-op implementation. Never expose a public endpoint allowing callers to hold transactions waiting arbitrarily.

### 4.3. Hooks must match the fix mechanism

If the fix uses `SELECT FOR UPDATE` before reading, worker A may hold the lock so B cannot finish reading yet. A barrier requiring both A and B to pass the read will deadlock the test itself.

With pessimistic locking, coordinate a different schedule:

~~~text
A acquires lock and reads state.
Coordinator lets B start the contending operation.
A is allowed to proceed and commit.
B proceeds once able to acquire the lock, then re-evaluates conditions.
Verify outcomes and invariants.
~~~

If you need to confirm B truly waited on a lock, observe database wait states or use appropriate instrumentation. B not returning after a short interval is insufficient to prove it waited on the exact lock type.

The test aims to reproduce risk and verify the contract. Tests should not force every valid fix to place locks in the exact same location.

## 5. Data preparation and transaction boundaries

Use a dedicated PostgreSQL test database with the same isolation level and relevant constraints as production.

Minimal schema for the example:

~~~sql
CREATE TABLE coupon (
    id UUID PRIMARY KEY,
    remaining INTEGER NOT NULL CHECK (remaining >= 0)
);

CREATE TABLE coupon_redemption (
    id UUID PRIMARY KEY,
    coupon_id UUID NOT NULL REFERENCES coupon(id),
    actor_id UUID NOT NULL
);
~~~

Do not add a unique constraint on `coupon_id` alone: a multi-use promo code can certainly be used by multiple users. The two users in the test also have distinct `actor_id` values so we do not accidentally test a “once per user” rule.

Execution conditions must be explicit:

- Fixture is committed before spawning the two tasks.
- Each task opens its own connection and transaction.
- Pool allows at least two concurrent connections.
- Coordinator thread holds no locks on fixture data.
- Data is re-read from the database after both tasks complete.
- Bounded timeouts exist at coordination, statement, and network layers.
- Each test uses a unique `coupon_id` and cleans up only data belonging to that `coupon_id`.

With Spring, a transaction bound to the coordinator thread does not become the workers' transactions. Configure service call paths so each worker genuinely crosses the expected transaction boundary. Avoid self-invocation that bypasses transaction proxies.

Never use uncommitted fixture data expecting workers to “see” it. Workers may fail to read it or block on the test's own transaction.

## 6. Protection mechanism tested in the example

The use-granting decision step uses this statement:

~~~sql
UPDATE coupon
SET remaining = remaining - 1
WHERE id = ?
  AND remaining > 0;
~~~

Only when updated row count equals 1 may the transaction insert the redemption. If 0, the request is not granted a use. Updating the count and inserting the redemption must share the same transaction.

In PostgreSQL under Read Committed, when an `UPDATE` encounters a row being updated, it waits for the other transaction; once that transaction commits, the `WHERE` condition is re-evaluated against the new row version. See [PostgreSQL transaction isolation documentation](https://www.postgresql.org/docs/current/transaction-iso.html).

The `SELECT` before `UPDATE` in the example is kept to create the coordination point and illustrate stale check results. Authoritative arbitration remains the row count of the conditional `UPDATE`. In a simpler implementation, that `SELECT` can be omitted if the data is not needed elsewhere.

Mechanism limits must also be clear: `remaining > 0` on the coupon row protects only that row's count. It does not automatically protect permissions in another table, newly changed prices, or cross-row aggregate invariants.

## 7. Integration test example in Java and JDBC

### 7.1. Scope of the sample code

The following code is a JUnit 5 test class using real JDBC. It requires the PostgreSQL JDBC driver, JUnit 5, and the schema above.

Configure three environment variables for the test database:

~~~text
TOCTOU_TEST_JDBC_URL
TOCTOU_TEST_DB_USER
TOCTOU_TEST_DB_PASSWORD
~~~

Configure connection establishment timeouts and socket timeouts appropriate for your driver. A `Future` timeout does not automatically abort a query stuck on the network.

The example tests the use-granting invariant at the database boundary; it does not replace HTTP, principal authentication, or coupon access authorization tests. `actorId` values here represent two identities already valid within the fixture scope.

~~~java
import org.junit.jupiter.api.Test;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Collections;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

final class CouponToctouTest {
    enum Outcome {
        GRANTED, SOLD_OUT
    }

    record DbState(int remaining, long redemptions) {}

    static final class RaceGate {
        final CountDownLatch checked = new CountDownLatch(2);
        final CountDownLatch release = new CountDownLatch(1);

        void afterEligibleRead() {
            checked.countDown();

            try {
                if (!release.await(10, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Gate was not opened after read step"
                    );
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                    "Worker interrupted at synchronization point", e
                );
            }
        }
    }

    @Test
    void lastUseAllowsExactlyOneCommittedRedemption() throws Exception {
        UUID couponId = UUID.randomUUID();
        UUID actorA = UUID.randomUUID();
        UUID actorB = UUID.randomUUID();

        createCoupon(couponId, 1);

        RaceGate gate = new RaceGate();
        ExecutorService workers = Executors.newFixedThreadPool(2);
        Future<Outcome> first = null;
        Future<Outcome> second = null;

        try {
            first = workers.submit(
                () -> redeem(couponId, actorA, gate)
            );
            second = workers.submit(
                () -> redeem(couponId, actorB, gate)
            );

            assertTrue(
                gate.checked.await(5, TimeUnit.SECONDS),
                "Both workers did not reach valid state read: "
                    + couponId
            );

            gate.release.countDown();

            List<Outcome> outcomes = List.of(
                first.get(10, TimeUnit.SECONDS),
                second.get(10, TimeUnit.SECONDS)
            );

            DbState state = readCommittedState(couponId);

            assertAll(
                () -> assertEquals(
                    1, Collections.frequency(outcomes, Outcome.GRANTED),
                    "Exactly one request must be granted"
                ),
                () -> assertEquals(
                    1, Collections.frequency(outcomes, Outcome.SOLD_OUT),
                    "The other request must receive sold-out outcome"
                ),
                () -> assertEquals(0, state.remaining()),
                () -> assertEquals(1L, state.redemptions()),
                () -> assertEquals(
                    1L, state.remaining() + state.redemptions(),
                    "Initial use count must be conserved"
                )
            );
        } finally {
            // Open the gate even if assertions or Futures fail.
            gate.release.countDown();

            if (first != null) {
                first.cancel(true);
            }
            if (second != null) {
                second.cancel(true);
            }

            workers.shutdownNow();

            if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Workers did not stop; keeping fixture for diagnostics: "
                        + couponId
                );
            }

            deleteFixture(couponId);
        }
    }

    static Outcome redeem(
        UUID couponId,
        UUID actorId,
        RaceGate gate
    ) throws SQLException {
        try (Connection c = open()) {
            c.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
            c.setAutoCommit(false);

            try {
                int seen;

                try (PreparedStatement s = statement(
                    c, "SELECT remaining FROM coupon WHERE id = ?"
                )) {
                    s.setObject(1, couponId);

                    try (ResultSet rows = s.executeQuery()) {
                        if (!rows.next()) {
                            throw new IllegalStateException(
                                "Missing coupon fixture"
                            );
                        }
                        seen = rows.getInt(1);
                    }
                }

                if (seen <= 0) {
                    c.rollback();
                    return Outcome.SOLD_OUT;
                }

                gate.afterEligibleRead();

                int changed;
                try (PreparedStatement s = statement(
                    c,
                    "UPDATE coupon SET remaining = remaining - 1 "
                        + "WHERE id = ? AND remaining > 0"
                )) {
                    s.setObject(1, couponId);
                    changed = s.executeUpdate();
                }

                if (changed == 0) {
                    c.rollback();
                    return Outcome.SOLD_OUT;
                }

                try (PreparedStatement s = statement(
                    c,
                    "INSERT INTO coupon_redemption "
                        + "(id, coupon_id, actor_id) VALUES (?, ?, ?)"
                )) {
                    s.setObject(1, UUID.randomUUID());
                    s.setObject(2, couponId);
                    s.setObject(3, actorId);
                    s.executeUpdate();
                }

                c.commit();
                return Outcome.GRANTED;
            } catch (SQLException | RuntimeException e) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    e.addSuppressed(rollbackFailure);
                }
                throw e;
            }
        }
    }

    static Connection open() throws SQLException {
        Connection c = DriverManager.getConnection(
            requiredEnv("TOCTOU_TEST_JDBC_URL"),
            requiredEnv("TOCTOU_TEST_DB_USER"),
            requiredEnv("TOCTOU_TEST_DB_PASSWORD")
        );

        try (Statement s = c.createStatement()) {
            s.setQueryTimeout(5);
            s.execute("SET statement_timeout = '5s'");
            s.execute("SET lock_timeout = '3s'");
        } catch (SQLException e) {
            try {
                c.close();
            } catch (SQLException closeFailure) {
                e.addSuppressed(closeFailure);
            }
            throw e;
        }

        return c;
    }

    static PreparedStatement statement(
        Connection c,
        String sql
    ) throws SQLException {
        PreparedStatement s = c.prepareStatement(sql);
        s.setQueryTimeout(5);
        return s;
    }

    static void createCoupon(UUID couponId, int remaining)
        throws SQLException {
        try (
            Connection c = open();
            PreparedStatement s = statement(
                c, "INSERT INTO coupon (id, remaining) VALUES (?, ?)"
            )
        ) {
            s.setObject(1, couponId);
            s.setInt(2, remaining);
            s.executeUpdate();
            // New connection is in auto-commit mode.
        }
    }

    static DbState readCommittedState(UUID couponId)
        throws SQLException {
        try (
            Connection c = open();
            PreparedStatement s = statement(
                c,
                "SELECT c.remaining, "
                    + "(SELECT count(*) FROM coupon_redemption r "
                    + "WHERE r.coupon_id = c.id) "
                    + "FROM coupon c WHERE c.id = ?"
            )
        ) {
            s.setObject(1, couponId);

            try (ResultSet rows = s.executeQuery()) {
                if (!rows.next()) {
                    throw new IllegalStateException(
                        "Coupon disappeared before verification"
                    );
                }
                return new DbState(rows.getInt(1), rows.getLong(2));
            }
        }
    }

    static void deleteFixture(UUID couponId) throws SQLException {
        try (Connection c = open()) {
            c.setAutoCommit(false);

            try {
                try (PreparedStatement s = statement(
                    c, "DELETE FROM coupon_redemption WHERE coupon_id = ?"
                )) {
                    s.setObject(1, couponId);
                    s.executeUpdate();
                }

                try (PreparedStatement s = statement(
                    c, "DELETE FROM coupon WHERE id = ?"
                )) {
                    s.setObject(1, couponId);
                    s.executeUpdate();
                }

                c.commit();
            } catch (SQLException e) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    e.addSuppressed(rollbackFailure);
                }
                throw e;
            }
        }
    }

    static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Missing test configuration: " + name
            );
        }
        return value;
    }
}
~~~

### 7.2. Why these details matter

**Two independent transactions.** Each `redeem` opens its own connection. The two workers do not share a `Connection` object and do not rely on the test thread's transaction.

**Rendezvous point after the read.** `checked` counts down only after the worker reads a valid state. When the counter hits 0, the schedule confirms both saw an available use.

**Do not decide based on stale values.** The `seen` variable helps construct the scenario. The `UPDATE` row count determines who gets the use.

**Return GRANTED only after commit.** An error during `INSERT` or commit must not turn into a success outcome.

**Read via a fresh connection.** Verification data does not come from an entity cache or an object read before contention.

**Never swallow worker errors.** `Future.get` propagates SQL and runtime exceptions to the test thread. Lock timeouts or dropped connections fail the test; they must not be treated as valid `SOLD_OUT` results.

**Clean up after workers stop.** If an assertion fails, the gate is still opened and workers are told to stop. If workers fail to stop within bounds, the test throws rather than deleting fixtures while operations are still running.

The 3-, 5-, and 10-second timeouts are illustrative settings. Adjust them for CI environments so valid work has enough time; never raise them to mask a deadlocked schedule.

In a real project, call the application's actual service or repository rather than maintaining a duplicate algorithm inside the test class. Separate coordination and fixtures from business implementation, then insert hooks at the exact points needing observation.

## 8. Proving the test actually catches the old bug

A test that is always green may never have reproduced the risk. During test suite validation, use a controlled buggy variant to prove assertions fail.

For the example above, replace only the conditional `UPDATE` block with:

~~~java
// Intentionally buggy variant, used solely to verify detection capability.
try (PreparedStatement s = statement(
    c, "UPDATE coupon SET remaining = ? WHERE id = ?"
)) {
    s.setInt(1, seen - 1);
    s.setObject(2, couponId);
    changed = s.executeUpdate();
}
~~~

Because both workers read `seen = 1`, both write `remaining = 0`. Under the schema and isolation above, both can commit redemptions, and assertions on `GRANTED` count, redemption count, and use conservation must fail.

Notably, the `remaining >= 0` constraint is still not violated. Tests must check benefit-granting history rather than checking only a single column's value.

After confirming the test catches the bug, restore the safe implementation and keep the test in the regression suite. Never relax assertions to accept two grants, never add sleep to make the bug rarer, and never retry tests until a green run happens.

If the test fails immediately because it cannot reach the rendezvous point, that is a coordination or environment setup error—not proof it caught a business violation.

## 9. Additional schedules for business logic security

The last-use test is only one template. Every change between check and use must become a concrete schedule with explicit commit ordering and contract.

### 9.1. Permission revocation between check and action

For example, user A has permission to approve dossier D. The chosen contract is: **permission must remain valid at the protected approval transition point**.

Schedule to test:

~~~text
A reads permission to approve D.
A pauses before the authoritative state transition step.
B revokes A's permission on D and commits.
A resumes the approval operation.
~~~

If revocation committed before the state transition point per contract, A must be rejected and create no successful approval record.

If the locking design prevents B from committing before A finishes, that is another valid order: A may be allowed to finish before B. The test must observe that order rather than assuming every started operation is already effective.

Verify:

- Status and version of the exact dossier D.
- Principal, tenant, and permission on object D.
- No “approval succeeded” audit record or corresponding outbox event when rejected.
- An “access denied” audit record may exist if system policy requires it.

A permission condition in another table is not implicitly protected by locking the dossier row. Coordination between permission data and state transitions is needed; the regression test must mutate that exact permission source.

### 9.2. Price or content mutation after approval

Suppose an order is approved at version 7 with a server-computed total. Afterward, order content or pricing changes to version 8.

Test schedule:

~~~text
A reads order version 7 and version 7 approval evidence.
A pauses before order finalization.
B modifies data affecting the amount, bumps version to 8, and commits.
A resumes with version 7 data.
~~~

If the contract requires approving the exact current version, A must receive a conflict or request re-approval. Version 7 approval must not be used to arbitrarily finalize version 8 content.

Beyond final status, check the amount actually recorded on the transaction, the approved version, and that no payment is initiated for an unapproved version.

If the business intentionally locks an immutable quote until a deadline, expectations differ. The test must then verify the transaction binds to the exact unexpired quote, rather than assuming all current price changes invalidate prior operations.

### 9.3. Two competing state machine branches

An order in `APPROVED` may concurrently receive `CAPTURE` and `CANCEL` operations.

Do not merely assert that the final state belongs to `{CAPTURED, CANCELLED}`. Check history:

- Only one transition wins per contract.
- The rejected branch creates no side effects of that branch.
- Both a successful capture and a pre-capture cancellation do not coexist if the model forbids it.
- If a compensating refund follows capture, that must be a separate valid state sequence.

An apparently valid final status value can still hide two conflicting side effects.

### 9.4. Resending after lost response

This schedule checks the combination of transactions and idempotency:

~~~text
A is granted a use, creates a redemption, and commits.
Response to client is lost or intentionally dropped.
Client resends the same operation with the same idempotency key.
~~~

The expectation is not “only one HTTP 2xx”. The expectation is replaying the same business outcome or processing state per contract, with no new redemption or payment.

Add another test using two different keys to ensure deduplication does not mask races on resource invariants.

### 9.5. Rollback after claiming a resource

Place fault injection right after the successful `UPDATE` and before `INSERT` redemption, then intentionally throw an error.

After transaction failure:

~~~text
remaining = 1
redemption_count = 0
outbox_success_count = 0, if outbox exists
~~~

A subsequent valid request must still be able to claim that use. This scenario catches split-transaction bugs or deducting uses while losing the business record.

If automatic transaction retries exist, fault injection must scope across attempts. Do not let automatic retries turn a “rollback must be observed” scenario into a successful execution unnoticed by the test.

## 10. Verifying side effects and asynchronous processing

In real flows, a successful operation may produce a business record, audit log, outbox event, and payment system request.

Separate verification milestones:

| Milestone | How to observe | What to uphold |
|---|---|---|
| Business transaction completes | Read committed data | Never over-allocate resources; related data consistent |
| Outbox created | Count by business operation ID and event type | One successful business intent per contract |
| Consumer completes | Wait with bounded timeout by processing state or correlation ID | Business effect not applied twice |
| External reconciliation | Query by operation ID or provider key | No extra charges or independent benefits created |

An outbox event may be delivered multiple times. Never use consumer message-receipt count as a proxy for how many times business logic was applied.

For asynchronous tasks, use bounded polling with explicit completion conditions. After an arbitrary sleep, not seeing a second event yet does not prove it will not appear.

To verify “no extra effects”, ensure relevant workers and consumers have finished processing the test window, or have a mechanism confirming all scenario messages were reconciled.

Never infer that a database rollback cancels an already-successful call to an external system. Failure schedules between external service calls, data writes, and retries must be tested under the specific integration protocol.

## 11. Minimal regression matrix

| Test case | Forced schedule | Primary assertion |
|---|---|---|
| Single valid request | No contention | Functionality succeeds, consumes exactly one use |
| Two requests for last use | Both read valid state before UPDATE | One GRANTED, one SOLD_OUT, one redemption |
| Two remaining uses, two requests | Both read before UPDATE | Both succeed if other conditions hold |
| Two requests with same key | Contend on idempotency record | One business effect, responses match contract |
| Same key, different payload | Interleave two contents | Conflict detected, wrong content not written |
| Permission revocation | Revoke commits before action point per contract | No state transition or unauthorized effects |
| Price edit after approval | New version commits before finalization | Old approval not used out of scope |
| Error between two writes | UPDATE succeeds then error before INSERT | Full rollback, use becomes available again |
| Lost response after commit | Commit before retry with same key | No extra business effect created |
| Two application instances | Each instance handles one contending request | Invariants hold across process boundaries |
| Two independent objects | Two operations on different IDs | Not rejected due to shared test coordinator or overly broad lock |

In multi-instance systems, a two-thread test inside one JVM does not prove cross-process operation. In particular, a `synchronized` lock in the JVM can pass local tests yet fail to coordinate two instances.

When sending more requests than available uses, assert “exactly K succeeded” only if all were valid, processed to completion, and the contract forbids giving up on timeouts. Without those guarantees, separate the safety assertion “never exceeds K” from liveness assertions.

## 12. Mistakes that cause regression tests to mislead

### 12.1. Test passes green without creating contention

Symptom: both workers start together with no proof they both read stale data.

Fix: place hooks at observable locations, track how many workers reached that point, and separate coordination timeouts from business failures.

### 12.2. Checking only HTTP responses

Two responses can be one success and one error while both transactions granted benefits.

Fix: additionally assert committed data and side effects traceable by business operation ID.

### 12.3. Turning every exception into a valid business rejection

Buggy approach:

~~~java
try {
    return service.redeem(request);
} catch (Exception e) {
    return SOLD_OUT; // Hides SQL errors, timeouts, and programming bugs.
}
~~~

Only contract-defined error branches may map to corresponding business outcomes. Dropped connections, timeouts, and fixture failures must surface as test failures.

If the system uses `Serializable` with retries, tests must exercise the actual retry policy. Never treat every serialization failure as a valid business rejection, nor claim one pair of error codes applies across all isolation levels.

### 12.4. Fixture accidentally serializes all requests

A single-connection pool, single-thread executor, open fixture transaction, or globally locked mock can make the bug-triggering schedule vanish.

Fix: verify session independence and that both workers truly reach the rendezvous point.

### 12.5. Pessimistic locking paired with a post-lock barrier for both workers

This can be a test schedule design bug, not proof the system has a business deadlock.

Fix: identify which worker must hold the lock, which must wait, and when the gate should open.

### 12.6. Reusing data or latches across tests

An old redemption, mutated fixture, or already-opened latch can make outcomes depend on execution order.

Fix: create fresh IDs and coordinators per test case; clean up only that case's data.

### 12.7. Relying only on high-volume stress tests

Sending 10,000 requests does not guarantee a critical schedule occurred. Stress tests remain useful for load, resource, and schedule coverage, but should complement explicitly coordinated cases.

## 13. Integrating tests into CI and investigating failures

Controlled-schedule cases should run in the regular integration test suite. Multi-instance or complex fault-injection scenarios can live in a dedicated suite with properly provisioned environments.

On failure, gather enough information to distinguish three categories:

1. **Schedule failed to form:** workers never reached hook, insufficient connections, uncommitted fixture.
2. **Schedule formed but contract violated:** two uses granted, wrong version written, or duplicate side effects.
3. **Operation failed to complete:** SQL timeout, deadlock, serialization failures exceeding retry policy, or connection drop.

Diagnostic data should include:

- Test name, coupon/order ID, and correlation ID of each request.
- Principal or tenant identifiers per system logging policy.
- Timestamps for entering hooks, opening gates, starting updates, committing, or rolling back.
- Isolation level, retry counts, SQLState, and timeout types if any.
- Each `Future` outcome, final data state, and side-effect operation IDs.

Never log passwords, tokens, or sensitive payloads merely to diagnose races.

If running randomized schedules, record seeds and inputs sufficient for reproduction. Never auto-rerun until green and ignore an observed invariant violation.

A deadlock failure must be inspected alongside lock graphs and execution order. Determine whether the bug lies in business logic, retry policy, or the test hook itself before changing timeouts.

## 14. Extended practice

### Exercise 1: Catching stale-value overwrites

Use the schedule where two workers both read `remaining = 1`. Compare two update approaches:

~~~sql
-- Approach A: writes value computed from prior read.
UPDATE coupon SET remaining = ? WHERE id = ?;

-- Approach B: decides via condition at the update step.
UPDATE coupon
SET remaining = remaining - 1
WHERE id = ? AND remaining > 0;
~~~

Explain why a non-negative constraint may miss the bug in Approach A, whereas an assertion counting redemptions catches it.

### Exercise 2: Testing version-bound approval

Design a test where A approves or finalizes dossier version 7 while B edits it to version 8. Specify clearly which point makes the operation effective, then choose hook placement so commit order matches the condition under test.

Results must verify state, approved version, and number of payment tasks created.

### Exercise 3: Swapping the protection mechanism

Suppose the fix switches from conditional `UPDATE` to locking the row before reading.

Redesign the schedule so A holds the lock, B contends, and A is gated at the right moment. Keep output invariants identical; adjust coordination to match the new lock placement.

### Exercise 4: Scaling to two instances

Send two requests through two separate application instances sharing the test database. Choose a test coordination mechanism capable of coordinating across processes, and verify the test does not rely on an in-JVM lock.

## 15. Key takeaways

A TOCTOU regression test with strong detection power requires four linked elements: **explicit invariants, an evidenced execution schedule, post-commit outcomes, and side-effect verification**.

In the last-use example, `remaining` equaling 0 is insufficient. You must verify that only one request actually received the benefit and only one redemption was stored. When moving to permissions, approvals, pricing, or state machines, keep the same method: identify which facts can change between check and use, enforce the exact change ordering, and verify the business contract at the point where the operation takes effect.
